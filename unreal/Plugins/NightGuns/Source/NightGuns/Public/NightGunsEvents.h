#pragma once

#include "CoreMinimal.h"
#include "Subsystems/WorldSubsystem.h"
#include "NightGunsEvents.generated.h"

NIGHTGUNS_API DECLARE_LOG_CATEGORY_EXTERN(LogNightGuns, Log, All);

// DefaultEngine.ini defines Bullet here. NightGuns cannot depend on the game module.
namespace NightGuns { inline constexpr ECollisionChannel BulletChannel = ECC_GameTraceChannel1; }

/** What happened to a gun. */
UENUM(BlueprintType)
enum class ENightGunEvent : uint8
{
	Shot,        // one per trigger round (not per pellet). Transform: the muzzle, X along the shot
	DryClick,    // trigger pulled on an empty gun. Transform: the gun
	ReloadStart, // Detail: "empty" or "partial"
	ReloadEnd,   // the magazine (or the last shell) is in
	Handling,    // Detail: mag_release mag_out mag_in mag_slap bolt_rack shell_in pump_back pump_fwd bolt_up bolt_back bolt_fwd bolt_down selector draw holster
	Impact,      // one per pellet that hits. Transform: the hit point, X the surface normal. HitActor, Surface
	Casing,      // a spent case leaves the port. Transform: the port. Detail: pistol rifle shell sniper
	CasingLand,  // that case first touches something. Detail as above
	MagLand      // a dropped magazine first touches something
};

USTRUCT(BlueprintType)
struct NIGHTGUNS_API FNightGunEvent
{
	GENERATED_BODY()

	UPROPERTY(BlueprintReadOnly, Category = "Guns") ENightGunEvent Type = ENightGunEvent::Shot;
	/** The id in assets/guns/guns.json: p19 p90 type95 ak47 asval usas12 spas12 t5000 dragunov. */
	UPROPERTY(BlueprintReadOnly, Category = "Guns") FName GunId;
	UPROPERTY(BlueprintReadOnly, Category = "Guns") FTransform Transform;
	UPROPERTY(BlueprintReadOnly, Category = "Guns") FName Detail;
	UPROPERTY(BlueprintReadOnly, Category = "Guns") TObjectPtr<AActor> HitActor = nullptr;
	UPROPERTY(BlueprintReadOnly, Category = "Guns") TObjectPtr<AActor> Shooter = nullptr;
	/** The physical material's surface type of an impact (EPhysicalSurface). */
	UPROPERTY(BlueprintReadOnly, Category = "Guns") uint8 Surface = 0;
	/** Impact only (W004): the bone the hit landed on, so listeners can tell a headshot from a body shot. */
	UPROPERTY(BlueprintReadOnly, Category = "Guns") FName HitBone = NAME_None;
	/** Shot: true for a suppressed gun (the AS Val). */
	UPROPERTY(BlueprintReadOnly, Category = "Guns") bool bSuppressed = false;
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FNightGunEventSignature, const FNightGunEvent&, Event);

/** Where sound, scopes and rooms hook on: bind OnGunEvent of the world's UNightGunEvents. */
UCLASS()
class NIGHTGUNS_API UNightGunEvents : public UWorldSubsystem
{
	GENERATED_BODY()

public:
	UPROPERTY(BlueprintAssignable, Category = "Guns") FNightGunEventSignature OnGunEvent;

	void Send(const FNightGunEvent& Event)
	{
		Counts.FindOrAdd(Event.Type)++;
		OnGunEvent.Broadcast(Event);
	}

	/** How many of each have been sent (the checks read it). */
	int32 Count(ENightGunEvent Type) const { return Counts.FindRef(Type); }

private:
	TMap<ENightGunEvent, int32> Counts;
};
