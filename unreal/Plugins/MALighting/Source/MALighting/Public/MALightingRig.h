#pragma once

#include "CoreMinimal.h"
#include "GameFramework/Actor.h"
#include "MALightingRig.generated.h"

class UDirectionalLightComponent;
class UExponentialHeightFogComponent;
class ULightComponent;
class UStaticMeshComponent;
class UMaterialInstanceDynamic;
class UMaterialInterface;
class UPointLightComponent;
class UPostProcessComponent;
class UVolumetricCloudComponent;
class UProceduralMeshComponent;
class USkyAtmosphereComponent;
class USkyLightComponent;
class USpotLightComponent;
class UStaticMesh;
class UTexture;
class UTextureCube;
class UTextureLightProfile;

UENUM(BlueprintType)
enum class EMATime : uint8
{
	Noon,
	Sunrise,
	Night
};

/** One window of the street: the outward face of its glass, in world space. */
USTRUCT(BlueprintType)
struct MALIGHTING_API FMAWindow
{
	GENERATED_BODY()

	/** Three points a triangle. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Lighting") TArray<FVector> Tris;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Lighting") FVector Centre = FVector::ZeroVector;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Lighting") FVector Out = FVector::ForwardVector;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Lighting") int32 Floor = 0;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Lighting") int32 Seed = 0;
};

/** A building's footprint, to know when the camera is indoors. */
USTRUCT(BlueprintType)
struct MALIGHTING_API FMABuilding
{
	GENERATED_BODY()

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Lighting") TArray<FVector2D> Footprint;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Lighting") float Bottom = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Lighting") float Top = 0.f;
};

/** Everything one time of day sets. Blended number by number during a switch. */
struct FMASky
{
	float SunElevation, SunAzimuth;   // degrees, the street data's convention
	float SunLux;
	FLinearColor SunColor;
	float MoonLux;
	float SkyIntensity;
	FLinearColor LowerHemisphere;
	float FogDensity;
	FLinearColor FogColor;
	float Exposure;                   // average scene luminance the eye settles for, outdoors
	float IndoorStops;                // how many stops the eye may open up indoors
	float IndoorAmbient;
	float Lamps;                      // 0 off, 1 full
	float WindowsLit;                 // share of windows with a light on
	float WindowGlow;
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE_TwoParams(FMATimeChanged, EMATime, Time, float, NightAmount);

/**
 * The street's whole light: sun, moon, sky, fog, exposure, street lamps, lit windows.
 * N switches between day and night. Console: MA.Time noon|sunrise|night [seconds]. Command line: -MATime=night.
 */
UCLASS()
class MALIGHTING_API AMALightingRig : public AActor
{
	GENERATED_BODY()

public:
	AMALightingRig();
	virtual void BeginPlay() override;
	virtual void Tick(float DeltaSeconds) override;

	/** Seconds 0 switches at once. */
	UFUNCTION(BlueprintCallable, Category = "Lighting") void SetTime(EMATime NewTime, float Seconds = 2.5f);
	/** The one switch: day (noon) to night and back. */
	UFUNCTION(BlueprintCallable, Category = "Lighting") void ToggleNight();
	UFUNCTION(BlueprintPure, Category = "Lighting") EMATime GetTime() const { return Time; }
	/** 0 in daylight, 1 at night; what rain, water or sounds may read. */
	UFUNCTION(BlueprintPure, Category = "Lighting") float GetNightAmount() const;
	UPROPERTY(BlueprintAssignable, Category = "Lighting") FMATimeChanged OnTimeChanged;
	/** How hard it rains, 0..1 (the rain's own actor says: Source/MakeAlive/WeatherJoin): the sky closes, the fog thickens. */
	UFUNCTION(BlueprintCallable, Category = "Lighting") void SetRainAmount(float Amount) { RainAmount = FMath::Clamp(Amount, 0.f, 1.f); }
	/** Triggers a 0.1-0.15 s double-pulse directional lightning flash (cool-blue moon/sky boost + brief volumetric fog spike). */
	UFUNCTION(BlueprintCallable, Category = "Lighting") void TriggerLightning(float DistanceMeters = 800.f, float ThunderDelay = 2.3f);

	// Filled by place.py.
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Lighting") TArray<FMAWindow> Windows;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Lighting") TArray<FMABuilding> Buildings;
	/** A post's foot, its arm reaching along +X. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Lighting") TArray<FTransform> LampPosts;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Lighting") TObjectPtr<UMaterialInterface> WindowMaterial;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Lighting") TObjectPtr<UMaterialInterface> LampGlowMaterial;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Lighting") TObjectPtr<UMaterialInterface> PoleMaterial;
	/** Optional IES light profiles (near-zero GPU cost on SM5/deferred). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Lighting|IES") TObjectPtr<UTextureLightProfile> StreetLampIES;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Lighting|IES") TObjectPtr<UTextureLightProfile> RoomFixtureIES;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Lighting|IES") TObjectPtr<UTextureLightProfile> FlashlightIES;
	/** Optional 3D color grading LUT for moody night/interior grading. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Lighting|Post") TObjectPtr<UTexture> ColorGradingLUT;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Lighting|Post") float ColorGradingIntensity = 0.7f;

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning") float LampCandelas = 26.f;
	/** B001: the lamp of a lit window's room, in unitless brightness at the window's full glow (strength 1, WindowGlow 1). Tuned so a wall of the
	 *  real room, seen from inside, is as bright as the same wall drawn on the window card (MAWindow.ush) seen from the street. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning") float RoomCandelas = 2.6f;
	/** The room lamp's falloff exponent (bounded falloff, so a lamp near a wall does not blow it out). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning") float RoomFalloff = 2.f;
	/** B001b: panes that touch and share a wall of glass at least this wide (cm) get one lamp for the whole room; below this, one lamp per window as before. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning") float RoomWallWidth = 500.f;
	/** B001b: a glass wall's lamp lights a big, deep room with a wide reach, so it needs this much more than a small window's to read as lit as its glass (12 measured with the sweep of B001b; MA.Set RoomWallGain). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning") float RoomWallGain = 12.f;
	/** The pool of room lamps (RoomLightLimit of them are used), and how far from the eye (cm) a room still gets its lamp; it fades out over the last 40%. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning") int32 RoomLightCount = 6;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning") float RoomLightRange = 1500.f;
	/** Of those lamps, the nearest this many cast shadows (a wall keeps a lamp's light in its room); the rest are cheap fills with a shorter reach (measured: 4 lamps, 2 shadowed, cost 0.75 ms of GPU in a room, 6 and 6 cost 3). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning") float RoomShadowCount = 2.f;
	/** How many of the pool's lamps are used (at most RoomLightCount, the size of the pool): the number MA.Set can change while playing. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning") float RoomLightLimit = 4.f;
	/** 1: the room lamps as before B001 (3 cd, 140 cm behind the glass, dimmed by DarkLevel), only for the before/after pictures (MA.Set RoomsLegacy 1). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning") float RoomsLegacy = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning") int32 FlickerLamp = 2;

	/** How little light reaches the room the eye is in, 0..1: 0 is a lamp and the moon through the windows, 0.65 nearly
	 *  nothing, 1 none at all (a power cut, boarded windows). Only inside a building; the console's `MA.Set DarkLevel 0.65`. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning") float DarkLevel = 0.f;
	/** Even at DarkLevel 1 this share of the outside light (sky, moon) still gets in. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning") float DarkSkyLeak = 0.06f;
	/** Dust in the air of a dark room (extra fog density at DarkLevel 1), so a ray of light shows. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning") float DarkDust = 0.03f;
	/** Rays of cold light falling in through the two windows nearest the eye in a dark room (candelas at DarkLevel 1). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning") float DarkShaftCandelas = 8.f;
	/** The rays only come in from this DarkLevel up (below it the room is lit by the sky's share alone). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning") float DarkShaftFrom = 0.8f;
	/** 0 the shafts are cold (moon and sky), 1 warm, the street lamps' own light coming in. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning") float DarkShaftWarm = 0.f;

	/** The width of the window rays (degrees) and the size of their source (cm): wide and big is dispersed light. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning") float DarkShaftCone = 24.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning") float DarkShaftSource = 60.f;

	/** Colour temperature (Kelvin) of what lights a room (its lamps, the lamps behind lit windows) and of the street lamps. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Chosen") float InsideKelvin = 3000.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Chosen") float OutsideKelvin = 3400.f;
	/** Stops added to what the eye settles for, indoors and out. The player cannot change them. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Chosen") float IndoorBrightness = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Chosen") float OutdoorBrightness = 0.f;
	/** 0: no window has a light on. 1: as the time of day says. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning") float WindowsOn = 1.f;
	/** Volumetric fog distance budget in cm (kept within 3500-6000 cm for RTX 3050 6 GB). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Fog") float VolumetricFogDistance = 4500.f;
	/** Only this many nearest streetlamps scatter volumetric fog (2-4 recommended); distant lamps and halos use 0. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Fog") int32 MaxVolumetricStreetLamps = 3;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Fog") float StreetLampVolumetricIntensity = 1.6f;
	/** Keep volumetric clouds off at night by default (use for daytime / High preset). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Sky") bool bVolumetricCloudsAtNight = false;
	/** Local exposure tuning to lift dark interiors without blowing out streetlamps. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Exposure") float LocalExposureShadowContrast = 0.72f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Exposure") float LocalExposureHighlightContrast = 0.85f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Exposure") float LocalExposureBlurredLuminanceBlend = 0.55f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Exposure") float LocalExposureMiddleGreyBias = 0.35f;
	/** Mesh Distance Field AO (DFAO) settings on the SkyLight for grounded alley contact darkness. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Sky") float SkyLightOcclusionMaxDistance = 600.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Sky") float SkyLightOcclusionContrast = 0.35f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Sky") float SkyLightMinOcclusion = 0.22f;
	/** P338: the daytime look: a crisp cinematic sunlit day (warm key sun, cool blue sky fill, layered blue haze with warm sun glow,
	 *  teal-orange filmic grade). 1 is the full look by day, 0 the old plain clear noon; night is never touched (Day weight = 0 at night).
	 *  Console / ini: `OvercastAmount`. Every Overcast* float is loaded from [MALighting.Chosen]. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastAmount = 1.f;
	/** The key sun's multiplier on its clear-day lux (strong directional key), and its warm tint (linear RGB). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastSunShare = 1.12f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastSunTintR = 1.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastSunTintG = 0.89f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastSunTintB = 0.76f;
	/** The sky light's multiplier (cool blue fill in shadow, kept well below the key for contrast). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastSkyBoost = 0.78f;
	/** The sun's apparent size (degrees, 5 is the engine's limit) and its shadow strength: a small disc with full shadow strength gives crisp readable shadows. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastSunAngle = 0.9f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastShadowAmount = 1.0f;
	/** The sun's movable shadow distance (cm; 9000 = 90 m editor, DistanceScale 0.5 halves it to 45 m in game; P346 cut from 12000). Day only. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastShadowDistance = 9000.f;
	/** Layered haze: density added on top of the time's own, where it starts (cm), and its height falloff (larger = more ground-hugging,
	 *  so upper floors and the sky stay clear while the street has depth haze). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastFogDensity = 0.014f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastFogStart = 1600.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastFogFalloff = 0.16f;
	/** Haze colour with distance (linear RGB, cool blue) and the warm directional sun glow in the haze (strength, cone exponent, start cm). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastFogColorR = 0.16f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastFogColorG = 0.24f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastFogColorB = 0.38f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastFogSunGlow = 0.55f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastFogSunExponent = 6.0f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastFogSunStart = 800.f;
	/** Volumetric fog (same 16 px / 64 slice grid, no extra passes): extinction scale, scattering distribution and the sun's scattering intensity. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastVolumetricExtinction = 1.35f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastVolumetricDistribution = 0.55f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastSunVolumetric = 1.8f;
	/** Sky atmosphere: Rayleigh (deeper blue zenith), Mie (thin horizon haze), Mie anisotropy (sun halo), aerial perspective distance scale (depth) and cloud cover. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastRayleigh = 0.045f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastMie = 0.008f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastMieAnisotropy = 0.78f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastAerialScale = 1.5f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastCloudCoverage = 0.42f;
	/** Grade: saturation, contrast, shadow/highlight split-tone gains (cool shadows, warm highlights), shadow lift and day exposure bias (stops). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastSaturation = 1.12f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastContrast = 1.09f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastShadowLift = 0.0006f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastShadowTintR = 0.90f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastShadowTintG = 0.97f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastShadowTintB = 1.10f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastHighlightTintR = 1.07f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastHighlightTintG = 1.01f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastHighlightTintB = 0.93f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Tuning|Overcast") float OvercastExposureBias = -0.08f;

	/** The night-ambience routine's lamps (console: MA.Fixture, MA.FixtureClear). A black colour means a lamp at InsideKelvin. Kinds: ceiling (a bulb under the ceiling),
	 *  wall (a sconce washing a wall), spot. Flicker: none, failing (mostly on, dips), candle, buzz. */
	void AddFixture(const FString& Name, const FString& Kind, const FVector& At, const FVector& Dir, float Candelas,
		const FLinearColor& Colour, const FString& Flicker);
	void ClearFixtures();
	/** -1: the fixtures flicker live. 0..1: every fixture (and the window rays) held at that share, for a picture of one state. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Fixtures") float FixtureHold = -1.f;

	/** The player's flashlight (key F, or the console's MA.Flashlight 0|1): a narrow beam from the eye, a bright pool and a fast falloff. */
	UFUNCTION(BlueprintCallable, Category = "Lighting") void SetFlashlight(bool bOn) { bFlashlight = bOn; }
	UFUNCTION(BlueprintPure, Category = "Lighting") bool GetFlashlight() const { return bFlashlight; }
	/** Presses F the way the window does (into the viewport) and logs "FLASHLIGHT KEY PASS" when the flashlight changed. */
	void StartKeyTest();
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Flashlight") float FlashlightCandelas = 9.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Flashlight") float FlashlightInnerCone = 14.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Flashlight") float FlashlightOuterCone = 38.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Flashlight") float FlashlightRadius = 2200.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Flashlight") float FlashlightVolumetric = 1.5f;
	/** 0..1: how cold the beam is (0 a warm bulb, 1 a white LED). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Flashlight") float FlashlightCold = 0.35f;

	/** 0..1, a window's place in the order the lit ones come in (a window is lit when this is below the time's share). */
	float LitRoll(const FMAWindow& W) const { return WindowRoll(W); }
	/** B001: is this window lit now? One answer for the card seen from outside and the lamp of the room behind it. */
	bool IsWindowLit(const FMAWindow& W) const { return WindowRoll(W) < Now.WindowsLit * WindowsOn; }
	/** B001: the lamp's brightness of this window's room now, as a share of RoomCandelas: 0 for a dark window. Flicker included. */
	float RoomLevel(int32 WindowIndex) const;
	/** B001: where this window's room lamp stands (world cm), and whether its room is one of the flickering quarter (for pictures). */
	FVector RoomLampAt(int32 WindowIndex) const { return RoomInfo.IsValidIndex(WindowIndex) ? RoomInfo[WindowIndex].Lamp : FVector::ZeroVector; }
	/** B001b: how many panes share this window's lamp (1 for an ordinary window) and how wide that wall of glass is (cm). */
	int32 RoomPanes(int32 WindowIndex) const { return RoomInfo.IsValidIndex(WindowIndex) && RoomInfo[WindowIndex].Cluster >= 0 ? RoomClusters[RoomInfo[WindowIndex].Cluster].Members.Num() : 1; }
	float RoomWidth(int32 WindowIndex) const { return RoomInfo.IsValidIndex(WindowIndex) && RoomInfo[WindowIndex].Cluster >= 0 ? RoomClusters[RoomInfo[WindowIndex].Cluster].Width : 0.f; }
	bool RoomFlickers(int32 WindowIndex) const { return RoomInfo.IsValidIndex(WindowIndex) && FMath::Frac(RoomInfo[WindowIndex].Hash6 * 37.1f) < 0.25f; }
	int32 CountLitWindows() const;
	int32 CountLamps() const { return LampSpots.Num(); }
	bool IsIndoors(const FVector& At) const;

private:
	static FMASky Preset(EMATime T);
	static FMASky Blend(const FMASky& A, const FMASky& B, float T);
	void Apply(const FMASky& Sky);
	void LoadChosen();
	void BuildLamps();
	void BuildWindows();
	void TickRooms(const FVector& Eye);
	void TickRoomFade(float DeltaSeconds);
	void TickShafts(const FVector& Eye);
	void TickFixtures();
	void TickLightning(float DeltaSeconds);

	struct FFixture
	{
		FString Name;
		ULightComponent* Light = nullptr;
		UStaticMeshComponent* Shade = nullptr;
		UMaterialInstanceDynamic* Glow = nullptr;
		float Base = 1.f;
		int32 Profile = 0;
		int32 Seed = 0;
	};
	TArray<FFixture> Fixtures;
	void TickLamps();
	void RemoveLevelSky();
	float WindowRoll(const FMAWindow& W) const;

	UPROPERTY(VisibleAnywhere) TObjectPtr<UDirectionalLightComponent> Sun;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UDirectionalLightComponent> Moon;
	UPROPERTY(VisibleAnywhere) TObjectPtr<USkyAtmosphereComponent> Atmosphere;
	UPROPERTY(VisibleAnywhere) TObjectPtr<USkyLightComponent> SkyLight;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UExponentialHeightFogComponent> Fog;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UPostProcessComponent> Post;
	UPROPERTY(VisibleAnywhere) TObjectPtr<UVolumetricCloudComponent> Clouds;
	UPROPERTY() TObjectPtr<UProceduralMeshComponent> WindowMesh;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> WindowGlowMid;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> CloudMid;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> LampMid;
	UPROPERTY() TObjectPtr<UMaterialInstanceDynamic> FlickerMid;
	UPROPERTY() TArray<TObjectPtr<USpotLightComponent>> LampSpots;
	UPROPERTY() TArray<TObjectPtr<UPointLightComponent>> LampHalos;
	UPROPERTY() TArray<TObjectPtr<UPointLightComponent>> Rooms;
	/** B001: what each room lamp of the pool lights (an index into Windows, -1 for none), how far it is faded in, and where it fades to. */
	TArray<int32> RoomWindow;
	TArray<float> RoomFade, RoomTarget;
	bool bRoomsWereLegacy = false;
	/** B001: what a window's card and its room's lamp share, worked out once in BuildWindows from the window's seed (MAWindow.ush has the same room). */
	struct FRoomInfo
	{
		FLinearColor Tint = FLinearColor::White;
		float Strength = 1.f;          // the card's alpha: 0.375 .. 1
		bool bScreen = false;          // a screen's blue light, not a ceiling lamp
		float Hash6 = 0.f;             // which rooms flicker
		FVector Lamp = FVector::ZeroVector; // the lamp's place in the room, world cm
		// B001b: the pane's own box in its frame (x across, z up from its centre, cm), kept to group the panes of a glass wall into one room.
		FVector Across = FVector::RightVector;
		float MinU = 0.f, MaxU = 0.f, MinV = 0.f, MaxV = 0.f;
		int32 Cluster = -1;            // the glass wall this pane belongs to (an index into RoomClusters), -1 for an ordinary window
	};
	TArray<FRoomInfo> RoomInfo;        // parallel to Windows
	/** B001b: a glass wall: the panes that share one big room, with one lamp for all of them (the lamp of Members[0], the window the lamp stays on). */
	struct FRoomCluster
	{
		TArray<int32> Members;
		float Width = 0.f;             // cm along the glass
		float Radius = 700.f;          // the lamp's reach with shadows (cm); without shadows it reaches 65% of this
	};
	TArray<FRoomCluster> RoomClusters;
	void BuildRoomClusters();
	/** The lamp's reach for this window's room, with or without shadows. */
	float RoomRadius(int32 WindowIndex, bool bShadow) const;
	UPROPERTY() TObjectPtr<USpotLightComponent> Flash;
	UPROPERTY() TArray<TObjectPtr<USpotLightComponent>> Shafts;
	UPROPERTY() TObjectPtr<UTextureCube> AmbientCube;
	UPROPERTY() TObjectPtr<UStaticMesh> Cylinder;
	UPROPERTY() TObjectPtr<UStaticMesh> Cube;
	UPROPERTY() TObjectPtr<UStaticMesh> Sphere;

	EMATime Time = EMATime::Noon;
	FMASky From, Now;
	float Alpha = 1.f, BlendSeconds = 0.f;
	float Indoors = 0.f;
	bool bFlashlight = false;
	int32 KeyTestTicks = -1;
	bool bKeyBefore = false;
	float RainAmount = 0.f;
	float RoomClock = 0.f;
	bool bLuminanceIsEV = false;
	bool bSkyCapturePending = false;
	float LightningTimer = -1.f;
	float LightningDuration = 0.14f;
	float LightningFlash = 0.f;
	float LightningDistanceFactor = 1.f;
};
