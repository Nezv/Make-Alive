#include "GunSoundSubsystem.h"

#include "Components/AudioComponent.h"
#include "Components/PrimitiveComponent.h"
#include "Engine/World.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Kismet/GameplayStatics.h"
#include "Materials/MaterialInterface.h"
#include "PhysicalMaterials/PhysicalMaterial.h"
#include "Sound/SoundAttenuation.h"
#include "Sound/SoundConcurrency.h"
#include "Sound/SoundWave.h"
#include "TimerManager.h"

DEFINE_LOG_CATEGORY_STATIC(LogGunSounds, Log, All);

namespace
{
	enum class ECycle : uint8 { Self, Pump, Bolt };

	// Gain staging (F007): the files are each brought to nearly full scale, so a reload click was as loud as the
	// shot beside it. The measured loudness of the rendered sounds is in library/gated/F007/listen/loudness.md.
	constexpr float HandlingGain = 0.4f;  // a magazine, a slide, a pump: about 8 dB under a shot
	constexpr float CasingGain = 0.55f;   // a case or a magazine landing
	constexpr float ImpactGain = 0.8f;

	// Mirrors game/guns/weapons.gd: seconds between shots, seconds a reload takes (per shell on the SPAS-12),
	// what the action does after a shot, what case it throws.
	struct FGun
	{
		const TCHAR* Id;
		float Interval;
		float ReloadTime;
		ECycle Cycle;
		bool bShells;
		const TCHAR* Case;
	};

	const FGun Guns[] = {
		{ TEXT("p19"), 0.14f, 1.4f, ECycle::Self, false, TEXT("pistol") },
		{ TEXT("p90"), 0.067f, 2.2f, ECycle::Self, false, TEXT("pistol") },
		{ TEXT("type95"), 0.092f, 2.4f, ECycle::Self, false, TEXT("rifle") },
		{ TEXT("ak47"), 0.1f, 2.5f, ECycle::Self, false, TEXT("rifle") },
		{ TEXT("asval"), 0.067f, 2.2f, ECycle::Self, false, TEXT("rifle") },
		{ TEXT("usas12"), 0.24f, 3.0f, ECycle::Self, false, TEXT("shell") },
		{ TEXT("spas12"), 0.75f, 0.5f, ECycle::Pump, true, TEXT("shell") },
		{ TEXT("t5000"), 1.3f, 3.2f, ECycle::Bolt, false, TEXT("heavy") },
		{ TEXT("dragunov"), 0.38f, 2.8f, ECycle::Self, false, TEXT("heavy") },
	};

	const FGun* GunOf(FName Id)
	{
		for (const FGun& Gun : Guns)
		{
			if (Id == FName(Gun.Id))
			{
				return &Gun;
			}
		}
		UE_LOG(LogGunSounds, Warning, TEXT("No gun called %s"), *Id.ToString());
		return nullptr;
	}

	const TCHAR* PartName(EGunPart Part)
	{
		static const TCHAR* Names[] = {
			TEXT("dry"), TEXT("mag_release"), TEXT("mag_out"), TEXT("mag_in"), TEXT("mag_slap"), TEXT("bolt_rack"),
			TEXT("shell_in"), TEXT("pump_back"), TEXT("pump_fwd"), TEXT("bolt_up"), TEXT("bolt_back"),
			TEXT("bolt_fwd"), TEXT("bolt_down"), TEXT("draw"), TEXT("holster"), TEXT("aim_in"), TEXT("aim_out"),
			TEXT("selector") };
		return Names[static_cast<int32>(Part)];
	}

	/** The parts a gun has: what the sound build makes for it. */
	TArray<EGunPart> PartsOf(const FGun& Gun)
	{
		TArray<EGunPart> Out = { EGunPart::DryClick, EGunPart::Draw, EGunPart::Holster, EGunPart::AimIn, EGunPart::AimOut };
		if (Gun.bShells)
		{
			Out.Append({ EGunPart::ShellIn, EGunPart::PumpBack, EGunPart::PumpFwd });
		}
		else
		{
			Out.Append({ EGunPart::MagRelease, EGunPart::MagOut, EGunPart::MagIn, EGunPart::MagSlap, EGunPart::BoltRack });
			if (Gun.Cycle == ECycle::Bolt)
			{
				Out.Append({ EGunPart::BoltUp, EGunPart::BoltBack, EGunPart::BoltFwd, EGunPart::BoltDown });
			}
		}
		const FString Id(Gun.Id);
		if (Id != TEXT("p19") && Id != TEXT("spas12") && Id != TEXT("t5000") && Id != TEXT("dragunov"))
		{
			Out.Add(EGunPart::Selector);
		}
		return Out;
	}

	const TCHAR* Surfaces[] = { TEXT("concrete"), TEXT("metal"), TEXT("wood"), TEXT("glass"), TEXT("dirt"), TEXT("water") };
	const TCHAR* Cases[] = { TEXT("pistol"), TEXT("rifle"), TEXT("heavy"), TEXT("shell") };
	const TCHAR* Grounds[] = { TEXT("concrete"), TEXT("metal"), TEXT("wood"), TEXT("dirt") };

	/** Cases and magazines land on four kinds of ground; glass rings like concrete, water swallows like dirt. */
	FString GroundOf(FName Surface)
	{
		const FString S = Surface.ToString().ToLower();
		if (S == TEXT("metal") || S == TEXT("wood") || S == TEXT("dirt"))
		{
			return S;
		}
		return S == TEXT("water") ? TEXT("dirt") : TEXT("concrete");
	}
}

bool UGunSoundSubsystem::DoesSupportWorldType(const EWorldType::Type WorldType) const
{
	return WorldType == EWorldType::Game || WorldType == EWorldType::PIE;
}

void UGunSoundSubsystem::Initialize(FSubsystemCollectionBase& Collection)
{
	Super::Initialize(Collection);

	// Distances in cm. Full volume inside the inner radius, then falling to -60 dB over the falloff;
	// the highs go with distance (air absorption).
	auto Attenuation = [this](float Inner, float Falloff, float MuffledHz)
	{
		USoundAttenuation* A = NewObject<USoundAttenuation>(this);
		FSoundAttenuationSettings& S = A->Attenuation;
		S.bAttenuate = true;
		S.bSpatialize = true;
		S.AttenuationShape = EAttenuationShape::Sphere;
		S.AttenuationShapeExtents = FVector(Inner, 0.f, 0.f);
		S.FalloffDistance = Falloff;
		S.DistanceAlgorithm = EAttenuationDistanceModel::NaturalSound;
		S.dBAttenuationAtMax = -60.f;
		S.bAttenuateWithLPF = true;
		S.LPFRadiusMin = Inner;
		S.LPFRadiusMax = Inner + Falloff;
		S.LPFFrequencyAtMin = 20000.f;
		S.LPFFrequencyAtMax = MuffledHz;
		return A;
	};
	NearShotAttenuation = Attenuation(500.f, 12000.f, 2500.f);
	FarShotAttenuation = Attenuation(4000.f, 60000.f, 700.f);
	HandlingAttenuation = Attenuation(100.f, 1500.f, 6000.f);
	CasingAttenuation = Attenuation(100.f, 1800.f, 6000.f);
	ImpactAttenuation = Attenuation(200.f, 5000.f, 3000.f);

	auto Concurrency = [this](int32 Max)
	{
		USoundConcurrency* C = NewObject<USoundConcurrency>(this);
		C->Concurrency.MaxCount = Max;
		C->Concurrency.ResolutionRule = EMaxConcurrentResolutionRule::StopOldest;
		return C;
	};
	ShotConcurrency = Concurrency(16);
	HandlingConcurrency = Concurrency(8);
	CasingConcurrency = Concurrency(8);
	ImpactConcurrency = Concurrency(10);
}

const UGunSoundSubsystem::FVariants& UGunSoundSubsystem::Find(const FString& Folder, const FString& Name)
{
	const FString Key = Folder / Name;
	if (const FVariants* Found = Cache.Find(Key))
	{
		return *Found;
	}
	FVariants Variants;
	for (int32 N = 1; N <= 8; ++N)
	{
		const FString Asset = FString::Printf(TEXT("SW_%s_%d"), *Name, N);
		const FString Path = FString::Printf(TEXT("/GunSounds/Audio/%s/%s.%s"), *Folder, *Asset, *Asset);
		USoundWave* Wave = LoadObject<USoundWave>(nullptr, *Path, nullptr, LOAD_NoWarn | LOAD_Quiet);
		if (!Wave)
		{
			break;
		}
		Variants.Waves.Add(Wave);
		Held.Add(Wave);
	}
	return Cache.Add(Key, MoveTemp(Variants));
}

USoundWave* UGunSoundSubsystem::Pick(const FString& Folder, const FString& Name)
{
	Find(Folder, Name);
	FVariants& V = Cache.FindChecked(Folder / Name);
	const int32 Count = V.Waves.Num();
	if (Count == 0)
	{
		UE_LOG(LogGunSounds, Warning, TEXT("No sound %s/%s"), *Folder, *Name);
		return nullptr;
	}
	// Never the same recording twice running.
	int32 Index = FMath::RandRange(0, Count - 1);
	if (Count > 1 && Index == V.Last)
	{
		Index = (Index + 1) % Count;
	}
	V.Last = Index;
	return V.Waves[Index];
}

bool UGunSoundSubsystem::IsOwn(const AActor* Shooter) const
{
	const APawn* Pawn = Cast<APawn>(Shooter);
	return Pawn && Pawn->IsLocallyControlled() && Pawn->IsPlayerControlled();
}

float UGunSoundSubsystem::MetresToListener(const FVector& At) const
{
	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	if (!Player)
	{
		return 0.f;
	}
	FVector Ear, Front, Right;
	Player->GetAudioListenerPosition(Ear, Front, Right);
	return static_cast<float>(FVector::Dist(Ear, At)) / 100.f;
}

void UGunSoundSubsystem::PlayAt(USoundWave* Wave, const FVector& At, USoundAttenuation* Attenuation,
	USoundConcurrency* Concurrency, float Volume, float Pitch, bool bFlat)
{
	if (!Wave || Volume <= 0.001f)
	{
		return;
	}
	UAudioComponent* Component = bFlat
		? UGameplayStatics::SpawnSound2D(this, Wave, Volume, Pitch, 0.f, Concurrency)
		: UGameplayStatics::SpawnSoundAtLocation(this, Wave, At, FRotator::ZeroRotator, Volume, Pitch, 0.f, Attenuation, Concurrency);
	UE_LOG(LogGunSounds, Verbose, TEXT("%s %s vol %.2f at %s%s"), *Wave->GetName(), bFlat ? TEXT("2D") : TEXT("3D"),
		Volume, *At.ToCompactString(), Component ? TEXT("") : TEXT(" (no audio device)"));
	OnGunSound.Broadcast(Component, Wave->GetFName(), At);
}

void UGunSoundSubsystem::Later(float Seconds, AActor* Shooter, TFunction<void()> What, bool bCancellable)
{
	if (Seconds <= 0.f)
	{
		What();
		return;
	}
	FTimerHandle Handle;
	GetWorld()->GetTimerManager().SetTimer(Handle, FTimerDelegate::CreateWeakLambda(this, MoveTemp(What)), Seconds, false);
	if (!bCancellable)
	{
		return; // a case, a magazine or a far report already on its way arrives whatever the shooter does
	}
	for (auto It = Pending.CreateIterator(); It; ++It)
	{
		if (!GetWorld()->GetTimerManager().TimerExists(It.Value()))
		{
			It.RemoveCurrent();
		}
	}
	Pending.Add(Shooter, Handle);
}

void UGunSoundSubsystem::Cancel(AActor* Shooter)
{
	TArray<FTimerHandle> Handles;
	Pending.MultiFind(Shooter, Handles);
	for (FTimerHandle& Handle : Handles)
	{
		GetWorld()->GetTimerManager().ClearTimer(Handle);
	}
	Pending.Remove(Shooter);
}

void UGunSoundSubsystem::ShotLayers(float Metres, float& Near, float& Far)
{
	// The crack carries about 60 m; the dull report takes over from 15 m.
	Near = 1.f - FMath::SmoothStep(20.f, 60.f, Metres);
	Far = FMath::SmoothStep(15.f, 50.f, Metres);
}

void UGunSoundSubsystem::Shot(FName GunId, const FTransform& Muzzle, AActor* Shooter, bool bCycle, bool bSilencer)
{
	const FGun* Gun = GunOf(GunId);
	if (!Gun)
	{
		return;
	}
	const FString Id = GunId.ToString();
	const FVector At = Muzzle.GetLocation();
	const bool bOwn = IsOwn(Shooter);
	const float Metres = bOwn ? 0.f : MetresToListener(At);
	float Near = 1.f, Far = 0.f;
	ShotLayers(Metres, Near, Far);
	// A silencer, and the AS Val which is built with one, is not heard far off: no far layer.
	const bool bSilenced = bSilencer && Id != TEXT("asval");
	if (bSilencer || Id == TEXT("asval"))
	{
		Near = 1.f - FMath::SmoothStep(8.f, 30.f, Metres);
		Far = 0.f;
	}
	const float Pitch = FMath::FRandRange(0.97f, 1.03f);
	PlayAt(Pick(Id, Id + (bSilenced ? TEXT("_sup") : TEXT("_shot"))), At, NearShotAttenuation, ShotConcurrency, Near, Pitch, bOwn);
	if (Far > 0.f)
	{
		// The far report arrives at the speed of sound.
		Later(Metres / 343.f, nullptr, [this, Id, At, Far, Pitch]()
		{
			PlayAt(Pick(Id, Id + TEXT("_far")), At, FarShotAttenuation, ShotConcurrency, Far, Pitch, false);
		}, false);
	}

	if (!bCycle || Gun->Cycle == ECycle::Self)
	{
		return;
	}
	// game/guns/viewmodel.gd cycle_events: the moves start 0.18 s after the shot and end 0.12 s before the next.
	const float A = 0.18f;
	const float B = Gun->Interval - 0.12f;
	TArray<TPair<float, EGunPart>> Moves;
	if (Gun->Cycle == ECycle::Bolt)
	{
		Moves = { { A, EGunPart::BoltUp }, { A + 0.3f * (B - A), EGunPart::BoltBack },
			{ A + 0.6f * (B - A), EGunPart::BoltFwd }, { B - 0.05f, EGunPart::BoltDown } };
	}
	else
	{
		Moves = { { A + 0.25f * (B - A), EGunPart::PumpBack }, { A + 0.65f * (B - A), EGunPart::PumpFwd } };
	}
	for (const TPair<float, EGunPart>& Move : Moves)
	{
		const EGunPart Which = Move.Value;
		TWeakObjectPtr<AActor> Weak(Shooter);
		Later(Move.Key, Shooter, [this, GunId, Which, Muzzle, Weak]() { Part(GunId, Which, Muzzle, Weak.Get()); });
	}
}

void UGunSoundSubsystem::Part(FName GunId, EGunPart Which, const FTransform& At, AActor* Shooter)
{
	if (!GunOf(GunId))
	{
		return;
	}
	const FString Id = GunId.ToString();
	// Follow the shooter if they have moved on since the part was timed.
	const FVector Where = Shooter ? Shooter->GetActorLocation() : At.GetLocation();
	PlayAt(Pick(Id, Id + TEXT("_") + PartName(Which)), Where, HandlingAttenuation, HandlingConcurrency,
		HandlingGain, FMath::FRandRange(0.98f, 1.02f), IsOwn(Shooter));
}

void UGunSoundSubsystem::DryClick(FName GunId, const FTransform& At, AActor* Shooter)
{
	Part(GunId, EGunPart::DryClick, At, Shooter);
}

void UGunSoundSubsystem::ShellIn(FName GunId, const FTransform& At, AActor* Shooter)
{
	Part(GunId, EGunPart::ShellIn, At, Shooter);
}

void UGunSoundSubsystem::Reload(FName GunId, const FTransform& At, AActor* Shooter, bool bEmpty)
{
	const FGun* Gun = GunOf(GunId);
	if (!Gun || Gun->bShells)
	{
		return;
	}
	Cancel(Shooter);
	// game/guns/viewmodel.gd reload_events: shares of the reload time.
	TArray<TPair<float, EGunPart>> Moves;
	if (bEmpty)
	{
		Moves = { { 0.05f, EGunPart::MagRelease }, { 0.13f, EGunPart::MagOut }, { 0.5f, EGunPart::MagIn },
			{ 0.62f, EGunPart::MagSlap }, { 0.86f, EGunPart::BoltRack } };
	}
	else
	{
		Moves = { { 0.06f, EGunPart::MagRelease }, { 0.16f, EGunPart::MagOut }, { 0.6f, EGunPart::MagIn },
			{ 0.74f, EGunPart::MagSlap } };
	}
	for (const TPair<float, EGunPart>& Move : Moves)
	{
		const EGunPart Which = Move.Value;
		TWeakObjectPtr<AActor> Weak(Shooter);
		Later(Move.Key * Gun->ReloadTime, Shooter, [this, GunId, Which, At, Weak]() { Part(GunId, Which, At, Weak.Get()); });
	}
}

float UGunSoundSubsystem::Fall(const FVector& From, FVector& OutAt, FName& OutSurface) const
{
	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(GunSoundFall), /*bTraceComplex=*/false);
	Params.bReturnPhysicalMaterial = true;
	const APlayerController* Player = GetWorld()->GetFirstPlayerController();
	if (Player && Player->GetPawn())
	{
		Params.AddIgnoredActor(Player->GetPawn());
	}
	if (GetWorld()->LineTraceSingleByChannel(Hit, From, From - FVector(0, 0, 1500.f), ECC_Visibility, Params))
	{
		OutAt = Hit.ImpactPoint;
		OutSurface = SurfaceOf(Hit);
	}
	else
	{
		OutAt = From - FVector(0, 0, 150.f);
		OutSurface = TEXT("concrete");
	}
	return FMath::Sqrt(2.f * FMath::Max(0.1f, static_cast<float>(From.Z - OutAt.Z) / 100.f) / 9.81f);
}

void UGunSoundSubsystem::Casing(FName GunId, const FTransform& Port)
{
	if (!GunOf(GunId))
	{
		return;
	}
	FVector At;
	FName Surface;
	const float Seconds = Fall(Port.GetLocation(), At, Surface);
	Later(Seconds, nullptr, [this, GunId, At, Surface]() { CasingLanded(GunId, At, Surface); }, false);
}

void UGunSoundSubsystem::CasingLanded(FName GunId, const FVector& At, FName Surface)
{
	if (const FGun* Gun = GunOf(GunId))
	{
		PlayAt(Pick(TEXT("casings"), FString::Printf(TEXT("case_%s_%s"), Gun->Case, *GroundOf(Surface))), At,
			CasingAttenuation, CasingConcurrency, CasingGain, FMath::FRandRange(0.94f, 1.06f), false);
	}
}

void UGunSoundSubsystem::MagDropped(FName GunId, const FTransform& From)
{
	const FGun* Gun = GunOf(GunId);
	if (!Gun || Gun->bShells)
	{
		return;
	}
	FVector At;
	FName Surface;
	const float Seconds = Fall(From.GetLocation(), At, Surface);
	Later(Seconds, nullptr, [this, GunId, At, Surface]() { MagLanded(GunId, At, Surface); }, false);
}

void UGunSoundSubsystem::MagLanded(FName GunId, const FVector& At, FName Surface)
{
	if (const FGun* Gun = GunOf(GunId))
	{
		const float Pitch = FString(Gun->Case) == TEXT("pistol") ? 1.15f : 1.f;
		PlayAt(Pick(TEXT("casings"), TEXT("magdrop_") + GroundOf(Surface)), At, CasingAttenuation, CasingConcurrency,
			CasingGain, Pitch * FMath::FRandRange(0.96f, 1.04f), false);
	}
}

FName UGunSoundSubsystem::SurfaceAt(const FVector& At, const FVector& Normal) const
{
	FHitResult Hit;
	FCollisionQueryParams Params(SCENE_QUERY_STAT(GunSoundSurface), false);
	Params.bReturnPhysicalMaterial = true;
	return GetWorld()->LineTraceSingleByChannel(Hit, At + Normal * 10.f, At - Normal * 20.f, ECC_Visibility, Params)
		? SurfaceOf(Hit) : FName(TEXT("concrete"));
}

void UGunSoundSubsystem::GunEvent(FName Type, FName GunId, const FTransform& At, FName Detail, AActor* Shooter)
{
	const FString T = Type.ToString().ToLower();
	const FVector Where = At.GetLocation();
	if (T == TEXT("shot"))
	{
		Shot(GunId, At, Shooter, /*bCycle=*/false, Detail == TEXT("suppressed"));
	}
	else if (T == TEXT("dry"))
	{
		DryClick(GunId, At, Shooter);
	}
	else if (T == TEXT("handling"))
	{
		for (int32 N = 0; N <= static_cast<int32>(EGunPart::Selector); ++N)
		{
			if (Detail == FName(PartName(static_cast<EGunPart>(N))))
			{
				Part(GunId, static_cast<EGunPart>(N), At, Shooter);
				return;
			}
		}
		UE_LOG(LogGunSounds, Warning, TEXT("No gun part called %s"), *Detail.ToString());
	}
	else if (T == TEXT("impact"))
	{
		Impact(Where, SurfaceAt(Where, At.GetUnitAxis(EAxis::X)));
	}
	else if (T == TEXT("casing_land"))
	{
		CasingLanded(GunId, Where, SurfaceAt(Where, FVector::UpVector));
	}
	else if (T == TEXT("mag_land"))
	{
		MagLanded(GunId, Where, SurfaceAt(Where, FVector::UpVector));
	}
	// reload_start, reload_end and casing: the parts and the landing say it all.
}

void UGunSoundSubsystem::Impact(const FVector& At, FName Surface)
{
	FString S = Surface.ToString().ToLower();
	bool bKnown = false;
	for (const TCHAR* Known : Surfaces)
	{
		bKnown |= S == Known;
	}
	PlayAt(Pick(TEXT("impacts"), TEXT("impact_") + (bKnown ? S : FString(TEXT("concrete")))), At, ImpactAttenuation,
		ImpactConcurrency, ImpactGain, FMath::FRandRange(0.92f, 1.08f), false);
}

void UGunSoundSubsystem::ImpactHit(const FHitResult& Hit)
{
	Impact(Hit.ImpactPoint, SurfaceOf(Hit));
}

FName UGunSoundSubsystem::SurfaceOf(const FHitResult& Hit)
{
	FString Names;
	if (const UPhysicalMaterial* Physical = Hit.PhysMaterial.Get())
	{
		Names += Physical->GetName();
	}
	if (const UPrimitiveComponent* Component = Hit.GetComponent())
	{
		if (const UMaterialInterface* Material = Component->GetMaterial(0))
		{
			Names += TEXT(" ") + Material->GetName();
		}
		Names += TEXT(" ") + Component->GetName();
	}
	Names = Names.ToLower();
	const TPair<const TCHAR*, const TCHAR*> Words[] = {
		{ TEXT("glass"), TEXT("glass") }, { TEXT("window"), TEXT("glass") },
		{ TEXT("water"), TEXT("water") }, { TEXT("puddle"), TEXT("water") },
		{ TEXT("metal"), TEXT("metal") }, { TEXT("steel"), TEXT("metal") }, { TEXT("iron"), TEXT("metal") },
		{ TEXT("wood"), TEXT("wood") }, { TEXT("plank"), TEXT("wood") },
		{ TEXT("dirt"), TEXT("dirt") }, { TEXT("soil"), TEXT("dirt") }, { TEXT("grass"), TEXT("dirt") },
	};
	for (const TPair<const TCHAR*, const TCHAR*>& Word : Words)
	{
		if (Names.Contains(Word.Key))
		{
			return Word.Value;
		}
	}
	return TEXT("concrete");
}

int32 UGunSoundSubsystem::LoadAll()
{
	int32 Missing = 0, Names = 0, Waves = 0;
	auto Want = [&](const FString& Folder, const FString& Name)
	{
		const int32 Count = Find(Folder, Name).Waves.Num();
		++Names;
		Waves += Count;
		if (Count == 0)
		{
			++Missing;
			UE_LOG(LogGunSounds, Warning, TEXT("GUNSOUND missing %s/%s"), *Folder, *Name);
		}
	};
	for (const FGun& Gun : Guns)
	{
		const FString Id(Gun.Id);
		Want(Id, Id + TEXT("_shot"));
		Want(Id, Id + TEXT("_far"));
		if (Id != TEXT("asval"))
		{
			Want(Id, Id + TEXT("_sup"));
		}
		for (EGunPart Which : PartsOf(Gun))
		{
			Want(Id, Id + TEXT("_") + PartName(Which));
		}
	}
	for (const TCHAR* Ground : Grounds)
	{
		for (const TCHAR* Case : Cases)
		{
			Want(TEXT("casings"), FString::Printf(TEXT("case_%s_%s"), Case, Ground));
		}
		Want(TEXT("casings"), FString(TEXT("magdrop_")) + Ground);
	}
	for (const TCHAR* Surface : Surfaces)
	{
		Want(TEXT("impacts"), FString(TEXT("impact_")) + Surface);
	}
	UE_LOG(LogGunSounds, Display, TEXT("GUNSOUND loaded %d waves under %d names, %d missing"), Waves, Names, Missing);
	return Missing;
}

namespace
{
	/** `GunSounds.SelfTest`: loads every sound and fires every event once in front of the player, then reports. */
	void SelfTest(UWorld* World)
	{
		UGunSoundSubsystem* Sounds = World ? World->GetSubsystem<UGunSoundSubsystem>() : nullptr;
		if (!Sounds)
		{
			UE_LOG(LogGunSounds, Error, TEXT("GUNSOUND SELFTEST: no subsystem"));
			return;
		}
		const int32 Missing = Sounds->LoadAll();
		TSharedRef<int32> Played = MakeShared<int32>(0);
		const FDelegateHandle Handle = Sounds->OnGunSound.AddLambda([Played](UAudioComponent*, FName, const FVector&) { ++*Played; });
		const FTransform At(FVector(300.f, 0.f, 150.f));
		for (const FGun& Gun : Guns)
		{
			const FName Id(Gun.Id);
			Sounds->Shot(Id, At, nullptr, true);
			Sounds->Casing(Id, At);
			for (EGunPart Which : PartsOf(Gun))
			{
				Sounds->Part(Id, Which, At, nullptr);
			}
			Sounds->MagDropped(Id, At);
		}
		for (const TCHAR* Surface : Surfaces)
		{
			Sounds->Impact(At.GetLocation(), Surface);
		}
		// The one-handler entry the working-guns plugin's events go through.
		const int32 BeforeEvents = *Played;
		Sounds->GunEvent(TEXT("shot"), TEXT("p19"), At);
		Sounds->GunEvent(TEXT("dry"), TEXT("p19"), At);
		Sounds->GunEvent(TEXT("handling"), TEXT("p19"), At, TEXT("mag_in"));
		Sounds->GunEvent(TEXT("impact"), TEXT("p19"), At);
		Sounds->GunEvent(TEXT("casing_land"), TEXT("p19"), At);
		Sounds->GunEvent(TEXT("mag_land"), TEXT("p19"), At);
		const int32 FromEvents = *Played - BeforeEvents;
		// Reload timing on one gun: five parts, the last at 0.86 of 2.5 s.
		const int32 Before = *Played;
		Sounds->Cancel(nullptr);
		Sounds->Reload(TEXT("ak47"), At, nullptr, true);
		FTimerHandle Timer;
		World->GetTimerManager().SetTimer(Timer, [Sounds, Played, Before, FromEvents, Missing, Handle]()
		{
			const int32 Afterwards = *Played - Before - FromEvents;
			Sounds->OnGunSound.Remove(Handle);
			UE_LOG(LogGunSounds, Display, TEXT("GUNSOUND SELFTEST DONE: %d missing, %d played at once, %d from 6 events, %d later (casings, magazines, reload parts)"),
				Missing, Before, FromEvents, Afterwards);
			FPlatformMisc::RequestExit(false);
		}, 3.0f, false);
	}

	FAutoConsoleCommandWithWorld SelfTestCommand(TEXT("GunSounds.SelfTest"),
		TEXT("Load every gun sound, fire every event, report, quit."), FConsoleCommandWithWorldDelegate::CreateStatic(&SelfTest));
}
