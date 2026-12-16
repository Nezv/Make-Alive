#include "ScopeComponent.h"

#include "Camera/CameraComponent.h"
#include "Camera/PlayerCameraManager.h"
#include "Components/PrimitiveComponent.h"
#include "Components/SceneCaptureComponent2D.h"
#include "Engine/LocalPlayer.h"
#include "Engine/TextureRenderTarget2D.h"
#include "Engine/GameViewportClient.h"
#include "GameFramework/Pawn.h"
#include "GameFramework/PlayerController.h"
#include "HAL/IConsoleManager.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "SceneView.h"
#include "UObject/ConstructorHelpers.h"

namespace
{
	TAutoConsoleVariable<int32> CVarQuality(TEXT("ma.Scope.Quality"), ScopeQuality::Medium,
		TEXT("Scope picture: 0 whole view zooms, 1 low, 2 medium, 3 high"));
	TAutoConsoleVariable<float> CVarMainView(TEXT("ma.Scope.MainViewPercent"), 0.f,
		TEXT("While scoped, draw the dimmed world around the eyepiece at this r.ScreenPercentage (0: leave it)"));

	constexpr float RadiusShare = 0.82f; // the eyepiece's radius, as a share of half the screen's height
	constexpr float ShowFrom = 0.82f;    // the eyepiece comes up over the last part of the raise
	constexpr int32 MaxSide = 1200;

	APlayerController* PlayerOf(const AActor* Owner)
	{
		if (const APawn* Pawn = Cast<APawn>(Owner))
		{
			return Cast<APlayerController>(Pawn->GetController());
		}
		return const_cast<APlayerController*>(Cast<APlayerController>(Owner));
	}
}

const FScopeSpec* FScopeSpec::Find(FName GunId)
{
	// Zoom, reticle and times are the game's (as the first version had them); the lens is from tools/P253_Weapons_WaveTwo/guns/models.py.
	static const FScopeSpec Specs[] = {
		{ TEXT("t5000"), 6.f, EScopeReticle::Duplex, FVector(0.f, 18.6f, 11.8f), 1.65f, 0.36f, 0.2f, true },
		{ TEXT("dragunov"), 4.f, EScopeReticle::Chevron, FVector(0.f, 12.4f, 10.8f), 1.35f, 0.32f, 0.19f },
	};
	for (const FScopeSpec& Each : Specs)
	{
		if (Each.Gun == GunId)
		{
			return &Each;
		}
	}
	return nullptr;
}

UScopeComponent::UScopeComponent()
{
	PrimaryComponentTick.bCanEverTick = true;
	PrimaryComponentTick.TickGroup = TG_PostUpdateWork; // after the camera has moved
	bAutoActivate = true;
	// A hard reference, so packaging cooks it with the plugin.
	static ConstructorHelpers::FObjectFinderOptional<UMaterialInterface> Found(TEXT("/MakeAliveScope/M_Scope.M_Scope"));
	Material = Found.Get();
}

void UScopeComponent::BeginPlay()
{
	Super::BeginPlay();
	Target = NewObject<UTextureRenderTarget2D>(this);
	Target->RenderTargetFormat = RTF_RGBA8; // the finished picture's own bytes: no second gamma
	Target->ClearColor = FLinearColor::Black;
	Target->AddressX = TA_Clamp;
	Target->AddressY = TA_Clamp;
	Target->InitAutoFormat(512, 512);

	Capture = NewObject<USceneCaptureComponent2D>(GetOwner(), NAME_None, RF_Transient);
	Capture->SetUsingAbsoluteLocation(true);
	Capture->SetUsingAbsoluteRotation(true);
	Capture->TextureTarget = Target;
	Capture->CaptureSource = SCS_FinalColorLDR;
	Capture->bCaptureEveryFrame = false;
	Capture->bCaptureOnMovement = false;
	Capture->bAlwaysPersistRenderingState = true; // anti-aliasing and bounced light need their history
	Capture->RegisterComponent();

	if (Material)
	{
		Instance = UMaterialInstanceDynamic::Create(Material, this);
		Instance->SetTextureParameterValue(TEXT("ScopeTex"), Target);
	}
	else
	{
		UE_LOG(LogTemp, Error, TEXT("Scope: /MakeAliveScope/M_Scope is missing"));
	}
}

void UScopeComponent::EndPlay(const EEndPlayReason::Type Reason)
{
	SetMainViewSaving(false);
	if (Modifier)
	{
		if (APlayerController* Player = PlayerOf(GetOwner()))
		{
			if (Player->PlayerCameraManager)
			{
				Player->PlayerCameraManager->RemoveCameraModifier(Modifier);
			}
		}
	}
	if (Capture)
	{
		Capture->DestroyComponent();
	}
	Super::EndPlay(Reason);
}

void UScopeComponent::SetGun(FName GunId, USceneComponent* GunRoot)
{
	Spec = FScopeSpec::Find(GunId);
	Gun = GunRoot;
	Alpha = Shown = 0.f;
	bAiming = false;
	bLensGiven = false;
	SinceShot = 100.f;
	StopCapture();
}

void UScopeComponent::SetAiming(bool bNewAiming)
{
	bAiming = bNewAiming;
	bTimed = true;
}

void UScopeComponent::SetAimAlpha(float NewAlpha)
{
	Alpha = FMath::Clamp(NewAlpha, 0.f, 1.f);
	bTimed = false;
}

void UScopeComponent::NotifyShot()
{
	SinceShot = 0.f;
	ShadowSpeed += FVector2D(FMath::FRandRange(-250.f, 250.f), 900.f); // pixels a second at 1080p
}

float UScopeComponent::GetCaptureFov() const
{
	return Capture && Capture->bCaptureEveryFrame ? Capture->FOVAngle : 0.f;
}

int32 UScopeComponent::GetCaptureSize() const
{
	return Target ? Target->SizeX : 0;
}

void UScopeComponent::StopCapture()
{
	if (Capture)
	{
		Capture->bCaptureEveryFrame = false;
	}
	SetMainViewSaving(false);
}

void UScopeComponent::SetMainViewSaving(bool bOn)
{
	IConsoleVariable* Percentage = IConsoleManager::Get().FindConsoleVariable(TEXT("r.ScreenPercentage"));
	const float Wanted = CVarMainView.GetValueOnGameThread();
	if (bOn && Wanted > 0.f && SavedPercentage < 0.f && Percentage)
	{
		SavedPercentage = Percentage->GetFloat();
		Percentage->Set(Wanted, ECVF_SetByConsole);
	}
	else if ((!bOn || Wanted <= 0.f) && SavedPercentage >= 0.f && Percentage)
	{
		Percentage->Set(SavedPercentage, ECVF_SetByConsole);
		SavedPercentage = -1.f;
	}
}

void UScopeComponent::TickComponent(float DeltaTime, ELevelTick TickType, FActorComponentTickFunction* Function)
{
	Super::TickComponent(DeltaTime, TickType, Function);
	if (BeforeTick)
	{
		BeforeTick(*this);
	}
	if (bTimed)
	{
		const float Time = Spec ? (bAiming ? Spec->Raise : Spec->Lower) : 0.15f;
		Alpha = FMath::Clamp(Alpha + (bAiming ? 1.f : -1.f) * DeltaTime / Time, 0.f, 1.f);
	}
	SinceShot += DeltaTime;
	// The T-5000's bolt: off the glass a moment after the shot, back before the next round is ready (1.3 s).
	const float Break = Spec && Spec->bBolt
		? FMath::SmoothStep(0.18f, 0.32f, SinceShot) * (1.f - FMath::SmoothStep(1.04f, 1.18f, SinceShot)) : 0.f;
	Shown = Spec ? FMath::SmoothStep(ShowFrom, 1.f, Alpha * (1.f - 0.85f * Break)) : 0.f;

	APlayerController* Player = PlayerOf(GetOwner());
	if (!Player || !Player->IsLocalController() || !Player->PlayerCameraManager)
	{
		return;
	}
	if (!Modifier)
	{
		Modifier = Player->PlayerCameraManager->AddNewCameraModifier(UScopeCameraModifier::StaticClass());
		CastChecked<UScopeCameraModifier>(Modifier)->Scope = this;
	}

	FVector Eye;
	FRotator Look;
	Player->GetPlayerViewPoint(Eye, Look);
	// The eye is never perfectly behind the scope: turning leaves a shadow on the trailing side.
	const FRotator Turned = (Look - LastLook).GetNormalized();
	LastLook = Look;
	if (DeltaTime > 0.f && FMath::Abs(Turned.Yaw) < 30.f && FMath::Abs(Turned.Pitch) < 30.f)
	{
		const FVector2D Push(-Turned.Yaw, Turned.Pitch);
		const float Step = FMath::Min(DeltaTime, 1.f / 30.f);
		ShadowSpeed += Push * 260.f;
		ShadowSpeed += (-Shadow * 140.f - ShadowSpeed * 18.f) * Step;
		Shadow += ShadowSpeed * Step;
		Shadow = Shadow.GetClampedToMaxSize(80.f);
	}

	ULocalPlayer* Local = Player->GetLocalPlayer();
	if (Shown <= 0.f || !Instance || !Local || !Local->ViewportClient || !Local->ViewportClient->Viewport)
	{
		StopCapture();
		return;
	}
	FSceneViewProjectionData Projection;
	if (!Local->GetProjectionData(Local->ViewportClient->Viewport, Projection))
	{
		return;
	}
	const FIntRect Rect = Projection.GetConstrainedViewRect();
	const FVector2D Size(Rect.Width(), Rect.Height());
	// Pixels per unit of tangent, as the view is really drawn (whatever the aspect rule is).
	const float Focal = Projection.ProjectionMatrix.M[0][0] * Size.X * 0.5f;
	const float Full = RadiusShare * Size.Y * 0.5f;

	// The eyepiece grows out of the gun's own lens and ends centred, where the bullet goes.
	FVector2D Centre = Size * 0.5f;
	float Radius = Full;
	if (bLensGiven || Gun.IsValid())
	{
		const FVector Lens = bLensGiven ? LensWorld : Gun->GetComponentTransform().TransformPosition(Spec->Lens);
		const double Ahead = FVector::DotProduct(Lens - Eye, Look.Vector());
		FVector2D OnScreen;
		if (Ahead > 1.0 && Player->ProjectWorldLocationToScreen(Lens, OnScreen, true))
		{
			Centre = FMath::Lerp(OnScreen, Centre, double(Shown));
			const float LensPixels = FMath::Min(float(Focal * Spec->LensRadius / Ahead), Full);
			Radius = FMath::Lerp(LensPixels, Full, Shown);
		}
	}

	const int32 Quality = CVarQuality.GetValueOnGameThread();
	const bool bPicture = Quality > ScopeQuality::Zoom;
	if (bPicture)
	{
		UpdateCapture(Eye, Look, Full, Focal);
		SetMainViewSaving(Shown >= 1.f);
	}
	else
	{
		StopCapture();
	}

	const float Pixel = Size.Y / 1080.f;
	Instance->SetVectorParameterValue(TEXT("ViewSize"), FLinearColor(Size.X, Size.Y, 0, 0));
	Instance->SetVectorParameterValue(TEXT("Centre"), FLinearColor(Centre.X, Centre.Y, 0, 0));
	Instance->SetScalarParameterValue(TEXT("Radius"), Radius);
	Instance->SetScalarParameterValue(TEXT("Shown"), FMath::SmoothStep(0.f, 0.35f, Shown));
	Instance->SetScalarParameterValue(TEXT("Surround"), Shown);
	Instance->SetScalarParameterValue(TEXT("Picture"), bPicture ? 1.f : 0.f);
	Instance->SetScalarParameterValue(TEXT("Reticle"), Spec->Reticle == EScopeReticle::Chevron ? 1.f : 0.f);
	Instance->SetScalarParameterValue(TEXT("ReticleLight"), ReticleLight);
	Instance->SetVectorParameterValue(TEXT("ShadowOffset"), FLinearColor(Shadow.X * Pixel, Shadow.Y * Pixel, 0, 0));
}

void UScopeComponent::UpdateCapture(const FVector& Eye, const FRotator& Look, float Radius, float Focal)
{
	const int32 Quality = FMath::Clamp(CVarQuality.GetValueOnGameThread(), 1, 3);
	const float Scale = Quality == ScopeQuality::High ? 1.f : Quality == ScopeQuality::Medium ? 0.75f : 0.6f;
	// In steps of 32 pixels: a resized target throws its history away.
	const int32 Side = FMath::Clamp(FMath::RoundToInt32(2.f * Radius * Scale / 32.f) * 32, 256, MaxSide);
	if (Target->SizeX != Side)
	{
		Target->ResizeTarget(Side, Side);
	}
	if (AppliedQuality != Quality)
	{
		AppliedQuality = Quality;
		FEngineShowFlags& Flags = Capture->ShowFlags;
		Flags.SetAntiAliasing(true);
		Flags.SetTemporalAA(true);
		Flags.SetMotionBlur(false);
		Flags.SetDepthOfField(false);
		Flags.SetLensFlares(false);
		Flags.SetLumenReflections(Quality == ScopeQuality::High);
		Flags.SetLumenGlobalIllumination(Quality >= ScopeQuality::Medium);
		Flags.SetScreenSpaceReflections(Quality >= ScopeQuality::Medium);
		Flags.SetAmbientOcclusion(Quality >= ScopeQuality::Medium);
		Flags.SetVolumetricFog(Quality >= ScopeQuality::Medium);
		Flags.SetContactShadows(Quality >= ScopeQuality::Medium);
		Capture->bCameraCutThisFrame = true;
	}

	if (!Capture->bCaptureEveryFrame)
	{
		Capture->bCameraCutThisFrame = true;
		// The gun and arms are not in the scope's picture: everything hung on the eyes, and the given gun.
		// (Gathered each time the eyepiece comes up: parts may have changed.)
		Capture->HiddenComponents.Reset();
		TArray<USceneComponent*> Roots;
		if (Gun.IsValid())
		{
			Roots.Add(Gun.Get());
		}
		if (const UCameraComponent* Eyes = GetOwner()->FindComponentByClass<UCameraComponent>())
		{
			Roots.Add(const_cast<UCameraComponent*>(Eyes));
		}
		for (USceneComponent* Root : Roots)
		{
			TArray<USceneComponent*> Parts;
			Root->GetChildrenComponents(true, Parts);
			Parts.Add(Root);
			for (USceneComponent* Part : Parts)
			{
				if (UPrimitiveComponent* Drawn = Cast<UPrimitiveComponent>(Part))
				{
					Capture->HiddenComponents.AddUnique(Drawn);
				}
			}
		}
		Capture->bCaptureEveryFrame = true;
	}
	Capture->SetWorldLocationAndRotation(Eye, Look);
	// An object is `Zoom` times larger in the eyepiece than to the naked eye: the circle's half width is
	// Radius pixels, so the second camera sees tan(half) = Radius / (Focal * Zoom).
	Capture->FOVAngle = FMath::RadiansToDegrees(2.f * FMath::Atan(Radius / (Focal * Spec->Zoom)));
}

bool UScopeCameraModifier::ModifyCamera(float DeltaTime, FMinimalViewInfo& View)
{
	Super::ModifyCamera(DeltaTime, View);
	const UScopeComponent* Owner = Scope.Get();
	if (Owner && Owner->Spec && Owner->NakedFov > 0.f)
	{
		View.FOV = Owner->NakedFov;
	}
	if (Owner && Owner->Shown > 0.f && CVarQuality.GetValueOnGameThread() == ScopeQuality::Zoom)
	{
		const float Tan = FMath::Tan(FMath::DegreesToRadians(View.FOV) * 0.5f);
		View.FOV = FMath::RadiansToDegrees(2.f * FMath::Atan(Tan / FMath::Lerp(1.f, Owner->GetZoom(), Owner->Shown)));
	}
	return false;
}

void UScopeCameraModifier::ModifyPostProcess(float DeltaTime, float& PostProcessBlendWeight, FPostProcessSettings& Settings)
{
	const UScopeComponent* Owner = Scope.Get();
	if (Owner && Owner->Shown > 0.f && Owner->Instance)
	{
		PostProcessBlendWeight = 1.f;
		Settings.AddBlendable(Owner->Instance, 1.f);
	}
}
