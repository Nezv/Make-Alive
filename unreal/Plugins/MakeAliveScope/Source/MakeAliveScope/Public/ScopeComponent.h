#pragma once

#include "CoreMinimal.h"
#include "Camera/CameraModifier.h"
#include "Components/ActorComponent.h"
#include "ScopeComponent.generated.h"

class UMaterialInstanceDynamic;
class UMaterialInterface;
class USceneCaptureComponent2D;
class UTextureRenderTarget2D;
class UScopeComponent;

UENUM()
enum class EScopeReticle : uint8
{
	Duplex,   // a fine crosshair, mil dots, thick posts (T-5000)
	Chevron   // the PSO-1: chevrons, windage ticks, range curve (Dragunov)
};

/** What one scoped gun's scope is. Ids are those of assets/guns/guns.json. */
struct MAKEALIVESCOPE_API FScopeSpec
{
	FName Gun;
	float Zoom = 1.f;
	EScopeReticle Reticle = EScopeReticle::Duplex;
	FVector Lens = FVector::ZeroVector; // eyepiece glass in the imported gun's own space, cm (muzzle along -Y)
	float LensRadius = 0.f;             // cm
	float Raise = 0.2f, Lower = 0.14f;  // seconds, when the component times the raise itself
	bool bBolt = false;                 // working the bolt takes the eye off the glass

	/** Null for a gun without a scope. */
	static const FScopeSpec* Find(FName GunId);
};

/** How the scope is drawn: console variable ma.Scope.Quality. */
namespace ScopeQuality
{
	enum Type
	{
		Zoom = 0, // no second camera: the whole view narrows, same eyepiece over it
		Low = 1,  // second camera at 60% of the eyepiece's pixels, no bounced light or reflections
		Medium = 2, // 75% of the pixels, bounced light, no Lumen reflections
		High = 3  // every pixel, everything
	};
}

/**
 * A rifle scope for the local player: put it on the pawn (or controller), tell it the gun and how far the
 * sights are up. While up it renders a second view (picture in picture) magnified by the gun's number and
 * draws it in a round eyepiece with the reticle, the black tube ring and the dimmed, blurred world around.
 * It owns no input and moves no gun: whoever handles the weapons calls it.
 */
UCLASS(ClassGroup = (MakeAlive), meta = (BlueprintSpawnableComponent))
class MAKEALIVESCOPE_API UScopeComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	UScopeComponent();

	/** The gun in hand. GunRoot is the component its parts hang from (used for the eyepiece's place on screen,
	 *  and everything under it is hidden from the scope camera). A gun without a scope turns the scope off. */
	UFUNCTION(BlueprintCallable, Category = "Scope")
	void SetGun(FName GunId, USceneComponent* GunRoot);

	/** Where the eyepiece glass is in the world, every frame, for a viewmodel that already knows it
	 *  (otherwise it is FScopeSpec::Lens inside GunRoot). */
	UFUNCTION(BlueprintCallable, Category = "Scope")
	void SetLensWorld(const FVector& Lens) { LensWorld = Lens; bLensGiven = true; }

	/** The view's field of view without any aiming zoom, degrees across. Above 0, it is held while a scoped gun
	 *  is in hand, whatever narrows the camera for aiming. 0: the camera is left alone. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Scope")
	float NakedFov = 0.f;

	/** Called at the top of every tick of the component, before it reads anything: whoever runs the guns sets the
	 *  gun, the eyepiece's place and the raise there, so none of them lags a frame behind the camera. */
	TFunction<void(UScopeComponent&)> BeforeTick;

	/** Either call this on press and release, and the component times the raise... */
	UFUNCTION(BlueprintCallable, Category = "Scope")
	void SetAiming(bool bNewAiming);

	/** ...or drive it each frame with your own eased raise, 0 (hip) to 1 (eye on the sights). */
	UFUNCTION(BlueprintCallable, Category = "Scope")
	void SetAimAlpha(float Alpha);

	/** A shot: the eye's shadow jumps and settles; on the bolt gun the eye leaves the glass while it is worked.
	 *  So pass SetAimAlpha the plain raise, without a bolt's break of your own. */
	UFUNCTION(BlueprintCallable, Category = "Scope")
	void NotifyShot();

	/** 0 unlit reticle, 1 fully lit (red). At night turn it up. */
	UFUNCTION(BlueprintCallable, Category = "Scope")
	void SetReticleLight(float Brightness) { ReticleLight = Brightness; }

	/** Multiply mouse (and stick) turning by this: 1 at the hip, 1/zoom through the scope. */
	UFUNCTION(BlueprintPure, Category = "Scope")
	float GetLookScale() const { return 1.f / FMath::Lerp(1.f, GetZoom(), Shown); }

	UFUNCTION(BlueprintPure, Category = "Scope")
	float GetZoom() const { return Spec ? Spec->Zoom : 1.f; }

	/** How much of the scope is on screen, 0..1. */
	UFUNCTION(BlueprintPure, Category = "Scope")
	float GetShown() const { return Shown; }

	float GetAimAlpha() const { return Alpha; }
	/** The second camera's horizontal field of view now, degrees (0 when it is not drawing). */
	float GetCaptureFov() const;
	int32 GetCaptureSize() const;

	virtual void TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* Function) override;

protected:
	virtual void BeginPlay() override;
	virtual void EndPlay(const EEndPlayReason::Type Reason) override;

private:
	friend class UScopeCameraModifier;

	void UpdateCapture(const FVector& Eye, const FRotator& Look, float Radius, float Focal);
	void StopCapture();
	void SetMainViewSaving(bool bOn);

	UPROPERTY() TObjectPtr<USceneCaptureComponent2D> Capture;
	UPROPERTY() TObjectPtr<UTextureRenderTarget2D> Target;
	UPROPERTY() TObjectPtr<UMaterialInterface> Material;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> Instance;
	UPROPERTY() TObjectPtr<UCameraModifier> Modifier;
	TWeakObjectPtr<USceneComponent> Gun;

	const FScopeSpec* Spec = nullptr;
	float Alpha = 0.f, Shown = 0.f, ReticleLight = 0.f;
	float SinceShot = 100.f;
	FVector LensWorld = FVector::ZeroVector;
	bool bLensGiven = false;
	bool bAiming = false, bTimed = true;
	int32 AppliedQuality = -1;
	float SavedPercentage = -1.f;
	FRotator LastLook = FRotator::ZeroRotator;
	FVector2D Shadow = FVector2D::ZeroVector, ShadowSpeed = FVector2D::ZeroVector;
};

/** Draws the eyepiece over the player's own view only (a volume would also paint the scope camera's picture),
 *  and narrows the view in the Zoom quality. */
UCLASS()
class MAKEALIVESCOPE_API UScopeCameraModifier : public UCameraModifier
{
	GENERATED_BODY()

public:
	TWeakObjectPtr<UScopeComponent> Scope;

	virtual bool ModifyCamera(float DeltaTime, FMinimalViewInfo& View) override;
	virtual void ModifyPostProcess(float DeltaTime, float& PostProcessBlendWeight, FPostProcessSettings& Settings) override;
};
