// Silencers and ammo (S081 joined, F007): the pieces lie on the street near the start; walk onto one to take it.
// A silencer taken is fitted or taken off with X; fitted, a shot is the quiet one, with no flash.
#include "NightGunsComponent.h"

#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Components/StaticMeshComponent.h"
#include "Components/PointLightComponent.h"
#include "Engine/PointLight.h"
#include "GameFramework/Pawn.h"
#include "GunRules.h"
#include "NightGunsSubsystem.h"

using namespace NightGuns;

namespace
{
	// Which calibre each gun takes is Defs[].Ammo; the S081 models by calibre, in the order of Ammo[].
	const TCHAR* BoxOf[8] = { TEXT("9x19"), TEXT("57x28"), TEXT("58x42"), TEXT("762x39"), TEXT("9x39"), TEXT("12ga"), TEXT("338"), TEXT("762x54r") };
	constexpr float TakeWithin = 40.f; // cm: the pieces lie 60 cm apart
}

TArray<FNightGunsLootPiece>& UNightGunsComponent::ActiveLoot()
{
	if (UNightGunsSubsystem* Sub = GetWorld() ? GetWorld()->GetSubsystem<UNightGunsSubsystem>() : nullptr)
	{
		return Sub->SharedLoot;
	}
	return Loot;
}

const TArray<FNightGunsLootPiece>& UNightGunsComponent::ActiveLoot() const
{
	if (const UNightGunsSubsystem* Sub = GetWorld() ? GetWorld()->GetSubsystem<UNightGunsSubsystem>() : nullptr)
	{
		return Sub->SharedLoot;
	}
	return Loot;
}

/** Where the supply lies: two rows of silencers, then the eight boxes of ammo, a few metres ahead of the start. */
void UNightGunsComponent::SpawnLoot()
{
	if (!GetWorld() || !GetWorld()->GetName().Contains(TEXT("Street")))
	{
		return;
	}
	if (UNightGunsSubsystem* Sub = GetWorld()->GetSubsystem<UNightGunsSubsystem>())
	{
		if (Sub->bLootSpawned)
		{
			return;
		}
		Sub->bLootSpawned = true;
	}
	const FVector Origin(0.f, 80.f, 0.f);
	constexpr float LootScale = 1.8f;
	// The supply's own light: black metal and small boxes vanish on a night street (F007: "small and dark"). It lights the
	// pieces only (lighting channel 1), not the street.
	if (APointLight* Lamp = GetWorld()->SpawnActor<APointLight>(Origin + FVector(-30.f, -60.f, 130.f), FRotator::ZeroRotator))
	{
		UPointLightComponent* L = Lamp->PointLightComponent;
		L->SetMobility(EComponentMobility::Movable);
		L->SetIntensityUnits(ELightUnits::Candelas);
		L->SetIntensity(2.5f);
		L->SetLightColor(FLinearColor(1.f, 0.9f, 0.75f));
		L->SetAttenuationRadius(380.f);
		L->SetSourceRadius(8.f);
		L->SetCastShadows(false);
		L->SetLightingChannels(false, true, false);
	}
	auto Lay = [&](UStaticMesh* Mesh, const FVector& At, float Yaw, bool bSilencer, int32 Index)
	{
		if (!Mesh) { return; }
		FHitResult Ground;
		FVector Spot = At;
		if (GetWorld()->LineTraceSingleByChannel(Ground, At + FVector(0, 0, 400), At - FVector(0, 0, 400), ECC_Visibility))
		{
			Spot.Z = Ground.ImpactPoint.Z;
		}
		AStaticMeshActor* Piece = GetWorld()->SpawnActor<AStaticMeshActor>(Spot, FRotator(0.f, Yaw, 0.f));
		UStaticMeshComponent* Draw = Piece->GetStaticMeshComponent();
		Draw->SetMobility(EComponentMobility::Movable);
		Draw->SetStaticMesh(Mesh);
		Draw->SetCollisionEnabled(ECollisionEnabled::NoCollision);
		Draw->SetCastShadow(true);
		Draw->SetWorldScale3D(FVector(LootScale));              // pick-ups are drawn larger than life, so they read from a few metres
		Draw->SetLightingChannels(true, true, false);           // the street's lights and the supply's own light
		ActiveLoot().Add({ Piece, bSilencer, Index });
	};
	// The silencers lie on their sides, the boxes flat. Mesh bottoms rest on the ground, so a silencer is lifted by its radius.
	int32 Column = 0;
	for (int32 Gun = 0; Gun < NumGuns; ++Gun)
	{
		if (!SilencerMeshes.IsValidIndex(Gun) || !SilencerMeshes[Gun]) { continue; }
		const FVector At = Origin + FVector(-90.f + 60.f * (Column % 4), -60.f * (Column / 4), 0.f);
		Lay(SilencerMeshes[Gun], At + FVector(0, 0, 2.f), 90.f, true, Gun);
		++Column;
	}
	for (int32 Calibre = 0; Calibre < 8; ++Calibre)
	{
		Lay(AmmoBoxes.IsValidIndex(Calibre) ? AmmoBoxes[Calibre].Get() : nullptr, Origin + FVector(-90.f + 60.f * (Calibre % 4), -60.f * (2 + Calibre / 4), 0.f), 90.f, false, Calibre);
	}
}

void UNightGunsComponent::TickLoot(float Dt)
{
	if ((NoticeLeft -= Dt) < 0.f) { NoticeLeft = 0.f; }
	const AActor* Who = GetOwner();
	TArray<FNightGunsLootPiece>& Supply = ActiveLoot();
	for (int32 i = Supply.Num() - 1; i >= 0; --i)
	{
		AActor* Piece = Supply[i].Piece.Get();
		if (!Piece) { Supply.RemoveAtSwap(i); continue; }
		const FVector D = Piece->GetActorLocation() - Who->GetActorLocation();
		if (FVector(D.X, D.Y, 0.f).Size() > TakeWithin || FMath::Abs(D.Z) > 160.f)
		{
			continue;
		}
		if (Supply[i].bSilencer)
		{
			GiveSilencer(Supply[i].Index);
		}
		else
		{
			const FAmmoDef& A = Ammo[Supply[i].Index];
			AddAmmo(Supply[i].Index, FMath::Max(1, A.Start / 3));
		}
		Piece->Destroy();
		Supply.RemoveAtSwap(i);
	}
}

bool UNightGunsComponent::LootInfo(int32 Which, FVector& At, bool& bSilencer, int32& Index) const
{
	const TArray<FNightGunsLootPiece>& Supply = ActiveLoot();
	if (!Supply.IsValidIndex(Which) || !Supply[Which].Piece.IsValid()) { return false; }
	At = Supply[Which].Piece->GetActorLocation();
	bSilencer = Supply[Which].bSilencer;
	Index = Supply[Which].Index;
	return true;
}

void UNightGunsComponent::AddAmmo(int32 Calibre, int32 Rounds)
{
	if (Calibre < 0 || Calibre >= 8) { return; }
	const int32 Before = State->Reserve[Calibre];
	State->Reserve[Calibre] = FMath::Min(Ammo[Calibre].Max, Before + Rounds);
	Notice(FString::Printf(TEXT("+%d  %s"), State->Reserve[Calibre] - Before, Ammo[Calibre].Name));
	Send(ENightGunEvent::Handling, Pivot->GetComponentTransform(), TEXT("mag_slap"));
}

void UNightGunsComponent::GiveSilencer(int32 Gun)
{
	if (Gun < 0 || Gun >= NumGuns || Defs[Gun].Flash == EFlash::None) { return; } // the AS Val is built with one
	bOwnSilencer[Gun] = true;
	Notice(FString::Printf(TEXT("%s silencer: X fits it"), Defs[Gun].Name));
	Send(ENightGunEvent::Handling, Pivot->GetComponentTransform(), TEXT("draw"));
}

void UNightGunsComponent::ToggleSilencer()
{
	if (bHolstered) { return; } // W002: put away for a melee weapon in hand
	const int32 Id = State->Current;
	if (!bOwnSilencer[Id] || State->IsReloading() || State->DrawLeft > 0.f) { return; }
	bFitted[Id] = !bFitted[Id];
	ShowSilencer();
	Send(ENightGunEvent::Handling, Pivot->GetComponentTransform(), TEXT("draw"));
	Notice(bFitted[Id] ? TEXT("silencer fitted") : TEXT("silencer off"));
}

void UNightGunsComponent::ShowSilencer()
{
	const bool bOn = bFitted[Shown < 0 ? State->Current : Shown] && SilencerMeshes.IsValidIndex(Shown) && SilencerMeshes[Shown];
	if (!SilenceMesh) { return; }
	SilenceMesh->SetStaticMesh(bOn ? SilencerMeshes[Shown].Get() : nullptr);
	SilenceMesh->SetVisibility(bOn && !bHolstered); // W002: nothing of the gun shows while holstered
	if (bOn)
	{
		SilenceMesh->SetRelativeLocation(GunAnchors[Shown].Muzzle);
		SilencerLength = SilencerMeshes[Shown]->GetBounds().BoxExtent.GetMax() * 2.f;
	}
	else
	{
		SilencerLength = 0.f;
	}
}

bool UNightGunsComponent::HasSilencer(int32 Gun) const { return Gun >= 0 && Gun < NumGuns && bOwnSilencer[Gun]; }
bool UNightGunsComponent::IsSilenced() const { return State->Current >= 0 && bFitted[State->Current] && SilencerLength > 0.f; }

void UNightGunsComponent::Notice(const FString& Text)
{
	NoticeText = Text;
	NoticeLeft = 3.f;
}
