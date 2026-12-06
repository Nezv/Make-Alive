#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "GunSoundSubsystem.generated.h"

class UAudioComponent;
class USoundAttenuation;
class USoundConcurrency;
class USoundWave;

/** One part of working a gun. The game may fire these itself, or call Reload / Shot and let them be timed. */
UENUM(BlueprintType)
enum class EGunPart : uint8
{
	DryClick, MagRelease, MagOut, MagIn, MagSlap, BoltRack, ShellIn, PumpBack, PumpFwd,
	BoltUp, BoltBack, BoltFwd, BoltDown, Draw, Holster, AimIn, AimOut, Selector
};

/** Fired for every sound as it starts, so reverberation and occlusion (S090) can take hold of it. */
DECLARE_MULTICAST_DELEGATE_ThreeParams(FOnGunSound, UAudioComponent* /*may be null with no audio device*/, FName /*sound*/, const FVector& /*location*/);

/**
 * Plays the guns' sounds on the gun events. Gun ids are those of assets/guns/guns.json:
 * p19 p90 type95 ak47 asval usas12 spas12 t5000 dragunov. Surfaces: concrete metal wood glass dirt water.
 * `Shooter` may be null; when it is the local player's pawn the gun's own sounds play flat, in the ears.
 */
UCLASS()
class GUNSOUNDS_API UGunSoundSubsystem : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	virtual void Initialize(FSubsystemCollectionBase& Collection) override;

	/** The one entry for a game that sends its own events (S095's FNightGunEvent maps onto it one to one):
	 *  shot (Detail "suppressed" with a silencer), dry, handling (Detail: the part's name), impact (At's X is
	 *  the surface normal), casing_land, mag_land. reload_start, reload_end and casing are silent here. */
	UFUNCTION(BlueprintCallable, Category = "Gun Sounds")
	void GunEvent(FName Type, FName GunId, const FTransform& At, FName Detail = NAME_None, AActor* Shooter = nullptr);

	/** A round went off at the muzzle. bCycle also times the pump (SPAS-12) or the bolt (T-5000) after it. */
	UFUNCTION(BlueprintCallable, Category = "Gun Sounds")
	void Shot(FName GunId, const FTransform& Muzzle, AActor* Shooter = nullptr, bool bCycle = true, bool bSilencer = false);

	UFUNCTION(BlueprintCallable, Category = "Gun Sounds")
	void DryClick(FName GunId, const FTransform& At, AActor* Shooter = nullptr);

	/** A magazine reload begins: release, out, in, slap (and the charging handle when it was empty), timed to
	 *  the gun's reload time. On the SPAS-12 (shells one at a time) it does nothing: call ShellIn per shell. */
	UFUNCTION(BlueprintCallable, Category = "Gun Sounds")
	void Reload(FName GunId, const FTransform& At, AActor* Shooter = nullptr, bool bEmpty = false);

	UFUNCTION(BlueprintCallable, Category = "Gun Sounds")
	void ShellIn(FName GunId, const FTransform& At, AActor* Shooter = nullptr);

	/** Any single part: draw, holster, aim, selector, or a reload part the game times itself. */
	UFUNCTION(BlueprintCallable, Category = "Gun Sounds")
	void Part(FName GunId, EGunPart Which, const FTransform& At, AActor* Shooter = nullptr);

	/** Drop whatever is still to come for this shooter (gun switched, reload broken off). */
	UFUNCTION(BlueprintCallable, Category = "Gun Sounds")
	void Cancel(AActor* Shooter = nullptr);

	/** A spent case left the ejection port: it is heard where and when it lands on what is below. */
	UFUNCTION(BlueprintCallable, Category = "Gun Sounds")
	void Casing(FName GunId, const FTransform& Port);

	/** A case that the game simulated itself touched something. */
	UFUNCTION(BlueprintCallable, Category = "Gun Sounds")
	void CasingLanded(FName GunId, const FVector& At, FName Surface);

	/** An empty magazine falls from the gun: heard where and when it lands. */
	UFUNCTION(BlueprintCallable, Category = "Gun Sounds")
	void MagDropped(FName GunId, const FTransform& At);

	/** A dropped magazine that the game simulated itself touched something. */
	UFUNCTION(BlueprintCallable, Category = "Gun Sounds")
	void MagLanded(FName GunId, const FVector& At, FName Surface);

	UFUNCTION(BlueprintCallable, Category = "Gun Sounds")
	void Impact(const FVector& At, FName Surface);

	UFUNCTION(BlueprintCallable, Category = "Gun Sounds")
	void ImpactHit(const FHitResult& Hit);

	/** The surface a hit is on, from the names of its physical material, material and mesh. */
	static FName SurfaceOf(const FHitResult& Hit);

	/** Loads every sound. Returns how many names have none (logged). */
	int32 LoadAll();

	FOnGunSound OnGunSound;

	/** How loud the near and the far layer of a shot are at `Metres` from the muzzle. */
	static void ShotLayers(float Metres, float& Near, float& Far);

protected:
	virtual bool DoesSupportWorldType(const EWorldType::Type WorldType) const override;

private:
	struct FVariants
	{
		TArray<USoundWave*> Waves;
		int32 Last = -1;
	};

	const FVariants& Find(const FString& Folder, const FString& Name);
	USoundWave* Pick(const FString& Folder, const FString& Name);
	void PlayAt(USoundWave* Wave, const FVector& At, USoundAttenuation* Attenuation, USoundConcurrency* Concurrency, float Volume, float Pitch, bool bFlat);
	/** Run `What` in a while. Cancellable ones are dropped by Cancel(Shooter). */
	void Later(float Seconds, AActor* Shooter, TFunction<void()> What, bool bCancellable = true);
	/** Seconds until something let go at `From` lands, and where and on what. */
	float Fall(const FVector& From, FVector& OutAt, FName& OutSurface) const;
	bool IsOwn(const AActor* Shooter) const;
	/** What surface is at a point, looking against its normal. */
	FName SurfaceAt(const FVector& At, const FVector& Normal) const;
	float MetresToListener(const FVector& At) const;

	TMap<FString, FVariants> Cache;
	TMultiMap<TWeakObjectPtr<AActor>, FTimerHandle> Pending;

	UPROPERTY() TArray<TObjectPtr<USoundWave>> Held; // keeps the loaded waves alive
	UPROPERTY() TObjectPtr<USoundAttenuation> NearShotAttenuation;
	UPROPERTY() TObjectPtr<USoundAttenuation> FarShotAttenuation;
	UPROPERTY() TObjectPtr<USoundAttenuation> HandlingAttenuation;
	UPROPERTY() TObjectPtr<USoundAttenuation> CasingAttenuation;
	UPROPERTY() TObjectPtr<USoundAttenuation> ImpactAttenuation;
	UPROPERTY() TObjectPtr<USoundConcurrency> ShotConcurrency;
	UPROPERTY() TObjectPtr<USoundConcurrency> HandlingConcurrency;
	UPROPERTY() TObjectPtr<USoundConcurrency> CasingConcurrency;
	UPROPERTY() TObjectPtr<USoundConcurrency> ImpactConcurrency;
};
