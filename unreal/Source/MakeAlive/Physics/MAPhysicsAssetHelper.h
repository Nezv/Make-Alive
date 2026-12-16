// P017 (PHYS-03): builds and checks the human Chaos ragdoll asset PA_MetaHuman_Human on a MetaHuman body mesh.
// The numbers live in tools/P015_Physics_WaveOne/physics/build_human_physics_asset.py; this class turns them into bodies, joints and limits.
// Everything shape- or joint-related is given in the CHARACTER's frame, (x, y, z) = (left, forward, up) in cm, and converted
// here to component space from the mesh's own bind pose, so one table serves both MetaHumans (the Body mesh faces +Y).
#pragma once

#include "CoreMinimal.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "MAPhysicsAssetHelper.generated.h"

class UPhysicalMaterial;
class UPhysicsAsset;
class USkeletalMesh;

UENUM(BlueprintType)
enum class EMAPhysShape : uint8
{
	Sphyl UMETA(DisplayName = "Capsule (Sphyl)"),
	Box,
};

/** The way the child's long axis swings when the joint's flexion angle grows (positive flexion). */
UENUM(BlueprintType)
enum class EMAFlexTarget : uint8
{
	Forward,
	Back,
	Up,
	Down,
};

/** One body of the asset: a capsule or a box along an axis that starts at the bone. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAPhysBodySpec
{
	GENERATED_BODY()

	/** The skeleton bone that owns the body. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA")
	FName Bone;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA")
	EMAPhysShape Shape = EMAPhysShape::Sphyl;

	/** The long axis runs from Bone to this bone (and sets the auto length). NAME_None: use AxisDir. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA")
	FName AxisToBone;

	/** Long axis in the character frame (left, forward, up), used when AxisToBone is None. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA")
	FVector AxisDir = FVector(0, 0, 1);

	/** Total length along the axis, caps included (cm). Negative: the distance to AxisToBone. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA")
	float Length = -1.f;

	/** Added to the length (cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA")
	float LengthExtra = 0.f;

	/** Where the shape begins along the axis, from the bone (cm; negative = behind the bone). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA")
	float AlongStart = 0.f;

	/** Shift of the shape, character frame (left, forward, up), cm. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA")
	FVector Offset = FVector::ZeroVector;

	/** Capsule radius (cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA")
	float Radius = 5.f;

	/** Box: full size (x = forward-ish, y = across, both square to the axis; the box's z is the length). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA")
	FVector2D BoxSize = FVector2D(20.f, 30.f);

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA")
	float MassKg = 1.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA")
	float LinearDamping = 0.05f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA")
	float AngularDamping = 3.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA")
	TObjectPtr<UPhysicalMaterial> PhysMaterial = nullptr;
};

/** One joint between a body and the body it hangs from. The twist axis is the child's long axis. */
USTRUCT(BlueprintType)
struct MAKEALIVE_API FMAPhysJointSpec
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA")
	FName Child;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA")
	FName Parent;

	/** The child's long axis (twist axis) runs from Child to this bone. NAME_None: use AxisDir. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA")
	FName AxisToBone;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA")
	FVector AxisDir = FVector(0, 0, 1);

	/** Where a growing flexion angle swings the child's axis. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA")
	EMAFlexTarget FlexTarget = EMAFlexTarget::Forward;

	/** Flexion range about the left-right axis, degrees. Relative to the bind pose, or - with bFlexAbsolute - measured
	 *  from the straight limb (0 = parent's and child's axes in line), which the bind pose may already bend. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA")
	float FlexMinDeg = -10.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA")
	float FlexMaxDeg = 10.f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA")
	bool bFlexAbsolute = false;

	/** The sideways swing (abduction, lateral bend), plus and minus, degrees. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA")
	float Swing1Deg = 10.f;

	/** Twist about the child's long axis, plus and minus, degrees. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "MA")
	float TwistDeg = 10.f;
};

UCLASS()
class MAKEALIVE_API UMAPhysicsAssetHelper : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/** Creates (or empties, if it exists) the physics asset PackagePath/AssetName for Mesh. Editor only; the caller saves it. */
	UFUNCTION(BlueprintCallable, Category = "MA|Physics")
	static UPhysicsAsset* CreateOrResetPhysicsAsset(USkeletalMesh* Mesh, const FString& PackagePath, const FString& AssetName);

	/** Adds one body. Returns an error text, empty if it went well. Editor only. */
	UFUNCTION(BlueprintCallable, Category = "MA|Physics")
	static FString AddBody(UPhysicsAsset* PhysicsAsset, USkeletalMesh* Mesh, const FMAPhysBodySpec& Spec);

	/** Adds one joint (its two bodies exist) and stops the two bodies colliding. Returns an error text, empty if fine. Editor only. */
	UFUNCTION(BlueprintCallable, Category = "MA|Physics")
	static FString AddJoint(UPhysicsAsset* PhysicsAsset, USkeletalMesh* Mesh, const FMAPhysJointSpec& Spec);

	/** Stops two bodies colliding (the table of the asset, not a joint). Editor only. */
	UFUNCTION(BlueprintCallable, Category = "MA|Physics")
	static bool DisableCollisionBetween(UPhysicsAsset* PhysicsAsset, FName BoneA, FName BoneB);

	/** Rebuilds the asset's lookup tables once all bodies and joints are in. Editor only. */
	UFUNCTION(BlueprintCallable, Category = "MA|Physics")
	static void FinishPhysicsAsset(UPhysicsAsset* PhysicsAsset, USkeletalMesh* Mesh);

	/** Checks the asset against Mesh (editor or runtime): the bones, the surface materials, the 75 kg, the joint limits and that
	 *  the bind pose sits inside them. Returns the report, one line per body, joint and error; line 1 is "RESULT: PASS ..." or "RESULT: FAIL ...". */
	UFUNCTION(BlueprintCallable, Category = "MA|Physics")
	static FString VerifyHumanPhysicsAsset(const UPhysicsAsset* PhysicsAsset, const USkeletalMesh* Mesh, float ExpectedMassKg);
};
