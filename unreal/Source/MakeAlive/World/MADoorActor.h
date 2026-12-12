#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "NavAreas/NavArea.h"
#include "MADoorActor.generated.h"

class AMADoorActor;
class UBoxComponent;
class UNavModifierComponent;
class USceneComponent;
class USoundBase;
class UStaticMesh;
class UStaticMeshComponent;

/** P024: the one state a door replicates. The sign says which side the leaf swung to (+ is local +Y of the actor). */
UENUM(BlueprintType)
enum class EMADoorState : uint8
{
	Closed,
	OpenPos,   // opened quietly, leaf toward +Y
	OpenNeg,   // opened quietly, leaf toward -Y
	BargedPos, // flung open by a sprinting survivor, leaf toward +Y
	BargedNeg,
	Broken,    // bashed to splinters: no leaf, no collision, open for good
};

/** Closed doors cost a zombie this much to path through, so it goes around if there is any way around and bashes
 *  the door when there is none. The open and broken door uses UNavArea_Default. */
UCLASS()
class MAKEALIVE_API UMANavArea_DoorClosed : public UNavArea
{
	GENERATED_BODY()
public:
	UMANavArea_DoorClosed();
};

/** A door was bashed to splinters (server). */
DECLARE_MULTICAST_DELEGATE_OneParam(FOnMADoorBroken, AMADoorActor*);
/** A zombie (or anything else) was knocked back by a barge (server). The AI binds this to play its stagger. */
DECLARE_MULTICAST_DELEGATE_ThreeParams(FOnMADoorStagger, AMADoorActor*, AActor* /*Staggered*/, AActor* /*Barger*/);

/**
 * Rides on a survivor so that a client's E key can reach the door: a client may only call a server function on an
 * actor it owns, and a door is owned by nobody. The door's server adds one to each survivor that comes near
 * (replicated, so the owning client has it too), and AMADoorActor's own tick uses it. Nothing else lives here.
 */
UCLASS()
class MAKEALIVE_API UMADoorUserComponent : public UActorComponent
{
	GENERATED_BODY()
public:
	UMADoorUserComponent();

	/** Ask the server to use Door: it re-checks reach and decides quiet open/close or barge from the survivor's speed. */
	UFUNCTION(Server, Reliable)
	void Server_UseDoor(AMADoorActor* Door);
};

/**
 * P024: an interactive, multiplayer-replicated hinged door that stands in an empty doorway.
 *
 * Geometry (actor space, centimetres): the hinge is the actor's origin; the closed leaf runs along +X from it,
 * DoorWidth long, DoorThickness thick (Y), DoorHeight tall. The doorway normal is the actor's Y. Place it at the
 * hinge-side jamb with the actor's X along the doorway.
 *
 *  - E while walking or crouching: the leaf swings 90 degrees away from the user in SwingSeconds (0.6 s) and the
 *    server reports a CreakNoiseRange (8 m) hearing noise. E again closes it (not onto someone standing in it).
 *  - Sprint barge: running into a closed door, or E while sprinting, flings it BargeAngle open in BargeSeconds
 *    (0.15 s), knocks back and staggers whatever zombie stands in the leaf's sweep, and reports a BargeNoiseRange
 *    (35 m) noise.
 *  - Barricade: a closed door costs a zombie's path UMANavArea_DoorClosed (a UNavModifierComponent switches the
 *    area class); zombies in reach bash it for ZombieBashDamage each BashInterval until DoorHealth reaches 0 and it
 *    splinters open (Broken). BashDoor() and TakeDamage() do the same from outside.
 *
 * The server decides everything: DoorState (ReplicatedUsing OnRep_DoorState) and DoorHealth replicate; every
 * machine interpolates the leaf itself, so the swing is smooth and costs no network traffic while it runs.
 */
UCLASS()
class MAKEALIVE_API AMADoorActor : public AActor
{
	GENERATED_BODY()

public:
	AMADoorActor();

	virtual void GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const override;
	virtual void OnConstruction(const FTransform& Transform) override;
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;
	virtual float TakeDamage(float Damage, const FDamageEvent& DamageEvent, AController* EventInstigator, AActor* DamageCauser) override;

	// ---- Tuning (SPECS: swing 0.6 s, barge 0.15 s, 8 m creak, 35 m bang) ----
	UPROPERTY(EditAnywhere, Category = "Door") float DoorWidth = 110.f;
	UPROPERTY(EditAnywhere, Category = "Door") float DoorHeight = 215.f;
	UPROPERTY(EditAnywhere, Category = "Door") float DoorThickness = 5.f;
	/** The leaf's mesh, a 1 m unit cube scaled to the door when unset. Its origin must be a corner on the hinge. */
	UPROPERTY(EditAnywhere, Category = "Door") TObjectPtr<UStaticMesh> LeafMesh;

	UPROPERTY(EditAnywhere, Category = "Door|Swing") float OpenAngle = 90.f;
	UPROPERTY(EditAnywhere, Category = "Door|Swing") float BargeAngle = 95.f;
	UPROPERTY(EditAnywhere, Category = "Door|Swing") float SwingSeconds = 0.6f;
	UPROPERTY(EditAnywhere, Category = "Door|Swing") float BargeSeconds = 0.15f;

	/** cm. */
	UPROPERTY(EditAnywhere, Category = "Door|Noise") float CreakNoiseRange = 800.f;
	UPROPERTY(EditAnywhere, Category = "Door|Noise") float BargeNoiseRange = 3500.f;
	/** The server reports a noise for each bash (cm; 0 = silent bashing, the default). */
	UPROPERTY(EditAnywhere, Category = "Door|Noise") float BashNoiseRange = 0.f;
	UPROPERTY(EditAnywhere, Category = "Door|Noise") TObjectPtr<USoundBase> CreakSound;
	UPROPERTY(EditAnywhere, Category = "Door|Noise") TObjectPtr<USoundBase> BargeSound;
	UPROPERTY(EditAnywhere, Category = "Door|Noise") TObjectPtr<USoundBase> BashSound;
	UPROPERTY(EditAnywhere, Category = "Door|Noise") TObjectPtr<USoundBase> SplinterSound;

	UPROPERTY(EditAnywhere, Category = "Door|Barricade") float MaxDoorHealth = 150.f;
	UPROPERTY(EditAnywhere, Category = "Door|Barricade") float ZombieBashDamage = 12.f;
	UPROPERTY(EditAnywhere, Category = "Door|Barricade") float BashInterval = 1.f;
	/** The path cost class of the door while closed and whole. */
	UPROPERTY(EditAnywhere, Category = "Door|Barricade") TSubclassOf<UNavArea> ClosedNavArea;

	UPROPERTY(EditAnywhere, Category = "Door|Barge") float StaggerKnockback = 450.f;
	UPROPERTY(EditAnywhere, Category = "Door|Barge") float StaggerSeconds = 1.6f;
	/** A survivor at least this fast (cm/s) into a closed door barges it; sprinting is 800, walking 500. */
	UPROPERTY(EditAnywhere, Category = "Door|Barge") float BargeSpeed = 650.f;

	// ---- State ----
	EMADoorState GetDoorState() const { return DoorState; }
	float GetDoorHealth() const { return DoorHealth; }
	bool IsClosed() const { return DoorState == EMADoorState::Closed; }
	bool IsBroken() const { return DoorState == EMADoorState::Broken; }
	/** The leaf's angle now (degrees about the hinge), as drawn on this machine. */
	float GetLeafAngle() const { return LeafAngle; }

	FOnMADoorBroken OnDoorBroken;
	FOnMADoorStagger OnDoorStagger;

	// ---- Server API ----
	/** Server only. The door used by User: quiet open/close, or a barge if User is sprinting into it closed.
	 *  False if refused (too far, someone in the doorway, broken, or called on a client). */
	bool Interact(AActor* User);
	/** Server only. Flings the door open away from Barger. False if it is not closed. */
	bool Barge(AActor* Barger);
	/** Server only. Damage to a closed door; at 0 it splinters. Returns whether it broke now. */
	bool BashDoor(float Damage, AActor* Basher);
	/** Server only. Back to closed, whole and full health (a rebuilt barricade, a restarted round). */
	void ResetDoor();

private:
	UFUNCTION()
	void OnRep_DoorState();
	UFUNCTION()
	void OnRep_DoorHealth();
	UFUNCTION()
	void OnTriggerBegin(UPrimitiveComponent* Comp, AActor* Other, UPrimitiveComponent* OtherComp, int32 BodyIndex, bool bFromSweep, const FHitResult& Sweep);
	UFUNCTION()
	void OnTriggerEnd(UPrimitiveComponent* Comp, AActor* Other, UPrimitiveComponent* OtherComp, int32 BodyIndex);

	void SetDoorState(EMADoorState NewState);
	void Settle(bool bSnap);
	void StartSwing(float ToAngle, float Seconds);
	void ApplyLeaf();
	void ApplyNav();
	void Layout();
	void Noise(float Range, AActor* Who) const;
	void Play(USoundBase* Sound) const;
	bool Blocked() const;
	bool ReachedBy(const AActor* User, float Slack) const;
	void StaggerBehind(bool bPositive, AActor* Barger);
	float AngleFor(EMADoorState State) const;
	static bool IsZombie(const AActor* Actor);
	static bool IsSprinting(const AActor* Actor);
	FVector LeafCentre() const;
	bool Wanted() const;

	UPROPERTY(ReplicatedUsing = OnRep_DoorState) EMADoorState DoorState = EMADoorState::Closed;
	UPROPERTY(ReplicatedUsing = OnRep_DoorHealth) float DoorHealth = 150.f;

	UPROPERTY(VisibleAnywhere) TObjectPtr<USceneComponent> Hinge;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UStaticMeshComponent> Leaf;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UBoxComponent> LeafBox;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UBoxComponent> Trigger;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UBoxComponent> NavBox;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UNavModifierComponent> NavModifier;

	TArray<TWeakObjectPtr<APawn>> Nearby;
	EMADoorState Shown = EMADoorState::Closed; // what this machine last drew
	bool bShownOnce = false;
	float LeafAngle = 0.f, SwingFrom = 0.f, SwingTo = 0.f, SwingTime = 0.f, SwingLength = 0.f;
	float BashClock = 0.f;
	float LastUse = -10.f;
};
