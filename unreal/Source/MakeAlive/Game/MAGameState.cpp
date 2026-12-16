#include "Game/MAGameState.h"

#include "Components/StaticMeshComponent.h"
#include "Survivor/Creation/Dice.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "EngineUtils.h"
#include "HAL/PlatformFileManager.h"
#include "Items/Loot.h"
#include "Survivor/Character/MASurvivorAttributes.h"
#include "Survivor/Character/MASurvivorCharacter.h"
#include "Misc/Paths.h"
#include "Net/UnrealNetwork.h"
#include "Physics/MARagdollComponent.h"
#include "Survivor/Condition/MAPlagueReanimationSubsystem.h"
#include "Zombies/Body/MAZombieCharacter.h"

namespace
{
	/** P110: seconds between the server's permadeath scans (the P104 vitals step's pace). */
	constexpr float ScanIntervalSeconds = 0.25f;
	/** P110: the dropped pack's marker sits this far over the corpse's spot (cm). */
	constexpr float BackpackMarkerHeightCm = 30.f;
}

AMAGameState::AMAGameState()
{
	bReplicates = true;
	PrimaryActorTick.bCanEverTick = true; // P110: the death scan runs from Tick
}

void AMAGameState::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(AMAGameState, Community);
	DOREPLIFETIME(AMAGameState, Fallen);
	DOREPLIFETIME(AMAGameState, DeathBackpacks);
	DOREPLIFETIME(AMAGameState, bCommunityWiped);
	DOREPLIFETIME(AMAGameState, ZombiesKilled);
	DOREPLIFETIME(AMAGameState, ContainersSearched);
	DOREPLIFETIME(AMAGameState, RunStartTimeSeconds);
	DOREPLIFETIME(AMAGameState, WipeTimeSurvivedSeconds);
}

void AMAGameState::BeginPlay()
{
	Super::BeginPlay();
	BindPlagueIfNeeded();
}

void AMAGameState::EndPlay(const EEndPlayReason::Type Reason)
{
	if (UMAPlagueReanimationSubsystem* Plague = BoundPlague.Get())
	{
		Plague->OnReanimationScheduled.RemoveAll(this);
	}
	BoundPlague.Reset();
	Super::EndPlay(Reason);
}

void AMAGameState::Tick(float DeltaSeconds)
{
	Super::Tick(DeltaSeconds);
	if (!HasAuthority())
	{
		return; // clients only read the replicated records
	}
	UntilScan -= DeltaSeconds;
	if (UntilScan > 0.f)
	{
		return;
	}
	UntilScan = ScanIntervalSeconds;
	ScanWorld();
}

void AMAGameState::RegisterSurvivor(ASurvivorCharacter* Survivor)
{
	if (!HasAuthority() || !Survivor || Community.Contains(Survivor))
	{
		return;
	}
	Community.Add(Survivor);
	if (RunStartTimeSeconds < 0.f && GetWorld())
	{
		RunStartTimeSeconds = static_cast<float>(GetWorld()->GetTimeSeconds());
	}
	OnCommunityUpdated.Broadcast();
}

void AMAGameState::OnRep_Community()
{
	OnCommunityUpdated.Broadcast();
}

UDiceWardrobe* AMAGameState::GetOrLoadWardrobe()
{
	if (!bWardrobeAttempted)
	{
		bWardrobeAttempted = true;
		SharedWardrobe = NewObject<UDiceWardrobe>(this);
		bWardrobeLoaded = SharedWardrobe->Load();
		if (!bWardrobeLoaded)
		{
			SharedWardrobe = nullptr;
		}
	}
	return bWardrobeLoaded ? SharedWardrobe.Get() : nullptr;
}

// ---------------------------------------------------------------------------------------------------------------------
// P110: permadeath. The pawn's death paths (DieFromVitals, lethal falls) already ragdoll the dead; the scan here
// only watches Health and that ragdoll from the server, so AI companions and the possessed alike are marked for
// good (SPECS 2.1), and clients learn of it through the replicated Fallen list.

void AMAGameState::ScanWorld()
{
	BindPlagueIfNeeded();

	// Deaths: Health at 0, or the death ragdoll running, after having been seen alive.
	for (const TObjectPtr<ASurvivorCharacter>& Member : Community)
	{
		ASurvivorCharacter* Survivor = Member.Get();
		if (!Survivor || FindFallen(Survivor))
		{
			continue;
		}
		const UMARagdollComponent* Ragdoll = Survivor->GetRagdoll();
		const UMASurvivorAttributeSet* Vitals = Survivor->GetAttributes();
		const bool bDeadNow = (Ragdoll && Ragdoll->IsRagdolling()) || (Vitals && Vitals->GetHealth() <= 0.f);
		if (!bDeadNow)
		{
			SeenAlive.Add(TWeakObjectPtr<ASurvivorCharacter>(Survivor));
			continue;
		}
		if (!SeenAlive.Contains(TWeakObjectPtr<ASurvivorCharacter>(Survivor)))
		{
			continue; // never seen alive (a spawn's unseeded attributes): not a death yet
		}
		FString CauseText;
		const EMASurvivorDeathCause Cause = InferDeathCause(Survivor, CauseText);
		NotifySurvivorDied(Survivor, Cause, CauseText);
	}

	// Zombies killed: bind every actor zombie's death once (AddUniqueDynamic keeps it to one).
	if (UWorld* World = GetWorld())
	{
		for (TActorIterator<AMAZombieCharacter> It(World); It; ++It)
		{
			if (AMAZombieCharacter* Zombie = *It)
			{
				Zombie->OnDied.AddUniqueDynamic(this, &AMAGameState::HandleZombieDied);
			}
		}

		// Containers searched: looted containers never un-loot, so the count only grows.
		int32 Searched = 0;
		for (TActorIterator<ALootContainer> It(World); It; ++It)
		{
			if (ALootContainer* Container = *It; Container && Container->IsLooted())
			{
				++Searched;
			}
		}
		ContainersSearched = FMath::Max(ContainersSearched, Searched);
	}
}

void AMAGameState::NotifySurvivorDied(ASurvivorCharacter* Survivor, EMASurvivorDeathCause Cause, const FString& CauseText)
{
	if (!HasAuthority() || !Survivor || IsSurvivorDead(Survivor))
	{
		return;
	}
	// P107 took this body (fever or bite): it rises with its gear, so nothing drops here. The
	// subsystem snapshots the pack itself; dropping it again would duplicate it.
	const bool bReanimated = ReanimationTaken.Contains(TWeakObjectPtr<ASurvivorCharacter>(Survivor));

	FMAFallenSurvivor Record;
	Record.Survivor = Survivor;
	Record.Cause = Cause;
	Record.CauseText = CauseText;
	Record.DeathTimeSeconds = GetWorld() ? static_cast<float>(GetWorld()->GetTimeSeconds()) : 0.f;
	Record.Location = Survivor->GetActorLocation();
	Record.bReanimated = bReanimated;
	Fallen.Add(Record);

	if (!bReanimated)
	{
		FMADeathBackpack Pack;
		Pack.Owner = Survivor;
		Pack.Location = Record.Location + FVector(0.f, 0.f, BackpackMarkerHeightCm);
		if (const UMAInventoryComponent* Inventory = Survivor->GetInventory())
		{
			Pack.Items = Inventory->GetItems();
		}
		DeathBackpacks.Add(Pack);
		if (Pack.Items.Num() > 0)
		{
			SpawnBackpackMarker(Pack.Location);
		}
	}

	OnSurvivorFallen.Broadcast(Survivor, Cause);
	OnCommunityUpdated.Broadcast();
	CheckCommunityWipe();
}

EMASurvivorDeathCause AMAGameState::InferDeathCause(const ASurvivorCharacter* Survivor, FString& OutCauseText) const
{
	const UMASurvivorAttributeSet* Vitals = Survivor ? Survivor->GetAttributes() : nullptr;
	if (UMAPlagueReanimationSubsystem* Plague = UMAPlagueReanimationSubsystem::Get(GetWorld()))
	{
		if (Plague->HasPlagueFever(Survivor))
		{
			OutCauseText = TEXT("the plague fever took them");
			return EMASurvivorDeathCause::Fever;
		}
	}
	if (Vitals && Vitals->GetInfection() >= 100.f)
	{
		// The fever ran out (its record is gone with it) or never started: infection 100 is the cause either way.
		OutCauseText = TEXT("the plague fever took them");
		return EMASurvivorDeathCause::Fever;
	}
	if (Vitals && Vitals->IsBleeding())
	{
		OutCauseText = TEXT("bled out");
		return EMASurvivorDeathCause::BledOut;
	}
	if (Survivor && ReanimationTaken.Contains(TWeakObjectPtr<ASurvivorCharacter>(const_cast<ASurvivorCharacter*>(Survivor))))
	{
		OutCauseText = TEXT("a bite turned them");
		return EMASurvivorDeathCause::Bite;
	}
	OutCauseText = TEXT("killed");
	return EMASurvivorDeathCause::Killed;
}

void AMAGameState::CheckCommunityWipe()
{
	if (bCommunityWiped || Community.Num() == 0 || LivingCount() > 0)
	{
		return;
	}
	WipeTimeSurvivedSeconds = GetTimeSurvivedSeconds(); // read before the flag: the getter freezes on it
	bCommunityWiped = true;
	OnCommunityWiped.Broadcast();
	OnCommunityUpdated.Broadcast();
}

bool AMAGameState::IsSurvivorDead(const ASurvivorCharacter* Survivor) const
{
	return FindFallen(Survivor) != nullptr;
}

bool AMAGameState::IsLiving(const ASurvivorCharacter* Survivor) const
{
	return Survivor && Community.ContainsByPredicate([Survivor](const TObjectPtr<ASurvivorCharacter>& Member)
		{
			return Member.Get() == Survivor;
		}) && !IsSurvivorDead(Survivor);
}

int32 AMAGameState::LivingCount() const
{
	int32 Count = 0;
	for (const TObjectPtr<ASurvivorCharacter>& Member : Community)
	{
		if (Member.Get() && !IsSurvivorDead(Member.Get()))
		{
			++Count;
		}
	}
	return Count;
}

ASurvivorCharacter* AMAGameState::FindNextLiving(const ASurvivorCharacter* From) const
{
	const int32 Count = Community.Num();
	if (Count == 0)
	{
		return nullptr;
	}
	int32 Start = INDEX_NONE;
	for (int32 I = 0; I < Count; ++I)
	{
		if (Community[I].Get() == From)
		{
			Start = I;
			break;
		}
	}
	for (int32 Step = 1; Step <= Count; ++Step)
	{
		const int32 I = Start == INDEX_NONE ? Step - 1 : (Start + Step) % Count;
		ASurvivorCharacter* Candidate = Community[I].Get();
		if (Candidate && Candidate != From && IsLiving(Candidate) && !Candidate->GetPlayerState())
		{
			return Candidate;
		}
	}
	return nullptr;
}

const FMAFallenSurvivor* AMAGameState::FindFallen(const ASurvivorCharacter* Survivor) const
{
	if (!Survivor)
	{
		return nullptr;
	}
	for (const FMAFallenSurvivor& Record : Fallen)
	{
		if (Record.Survivor.Get() == Survivor)
		{
			return &Record;
		}
	}
	return nullptr;
}

float AMAGameState::GetTimeSurvivedSeconds() const
{
	if (bCommunityWiped)
	{
		return WipeTimeSurvivedSeconds;
	}
	if (RunStartTimeSeconds < 0.f || !GetWorld())
	{
		return 0.f;
	}
	return FMath::Max(0.f, static_cast<float>(GetWorld()->GetTimeSeconds()) - RunStartTimeSeconds);
}

bool AMAGameState::ClearActiveSaveSlot()
{
	const FString File = FPaths::ProjectSavedDir() / TEXT("SaveGames") / (ActiveSaveSlot.ToString() + TEXT(".sav"));
	IPlatformFile& PlatformFile = FPlatformFileManager::Get().GetPlatformFile();
	return PlatformFile.FileExists(*File) && PlatformFile.DeleteFile(*File);
}

void AMAGameState::SpawnBackpackMarker(const FVector& Location)
{
	UWorld* World = GetWorld();
	UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"));
	if (!World || !Cube)
	{
		return;
	}
	// A plain crate where the pack fell: the visible place-holder until P112's pickup actor (which
	// will read DeathBackpacks) gives the pack a real mesh and a take prompt. No collision: a marker
	// must never block the corpse it marks.
	AStaticMeshActor* Marker = World->SpawnActor<AStaticMeshActor>(AStaticMeshActor::StaticClass(), FTransform(Location));
	if (!Marker)
	{
		return;
	}
	Marker->SetActorScale3D(FVector(0.45f));
	UStaticMeshComponent* MarkerMesh = Marker->GetStaticMeshComponent();
	MarkerMesh->SetStaticMesh(Cube);
	MarkerMesh->SetCollisionEnabled(ECollisionEnabled::NoCollision);
	Marker->Tags.AddUnique(TEXT("MADeathBackpack"));
	Marker->SetReplicates(true);
}

void AMAGameState::BindPlagueIfNeeded()
{
	if (!HasAuthority() || BoundPlague.IsValid())
	{
		return;
	}
	UMAPlagueReanimationSubsystem* Plague = UMAPlagueReanimationSubsystem::Get(GetWorld());
	if (!Plague)
	{
		return;
	}
	BoundPlague = Plague;
	Plague->OnReanimationScheduled.AddUObject(this, &AMAGameState::HandleReanimationScheduled);
}

void AMAGameState::HandleReanimationScheduled(ASurvivorCharacter* Survivor)
{
	if (Survivor)
	{
		ReanimationTaken.Add(TWeakObjectPtr<ASurvivorCharacter>(Survivor));
	}
}

void AMAGameState::HandleZombieDied(AMAZombieCharacter* /*Zombie*/)
{
	if (HasAuthority())
	{
		++ZombiesKilled;
	}
}

void AMAGameState::OnRep_Fallen()
{
	OnCommunityUpdated.Broadcast();
	// Announce each new record once on this machine (the sting hook rides this delegate).
	while (SeenFallenOnRep < Fallen.Num())
	{
		const FMAFallenSurvivor& Record = Fallen[SeenFallenOnRep++];
		OnSurvivorFallen.Broadcast(Record.Survivor.Get(), Record.Cause);
	}
}

void AMAGameState::OnRep_Backpacks()
{
	OnCommunityUpdated.Broadcast();
}

void AMAGameState::OnRep_Wiped()
{
	OnCommunityWiped.Broadcast();
	OnCommunityUpdated.Broadcast();
}
