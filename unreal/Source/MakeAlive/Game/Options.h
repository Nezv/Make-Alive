#pragma once

#include "CoreMinimal.h"
#include "Subsystems/GameInstanceSubsystem.h"
#include "Options.generated.h"

class APlayerController;
class SWidget;
class UGameViewportClient;
class UWorld;

/** Which shoulder the aim camera sits on (saved "AimShoulder": Right 0, Left 1, Auto 2). */
enum class EMAAimShoulder : uint8
{
	Right = 0,
	Left = 1,
};

/** When the street's clock runs (saved "TimeOfDay"). Night is the shipped look; Dynamic is a full day in
 *  45 minutes. Nothing reads this yet: the weather task (P178) owns making the modes move. */
enum class EMATimeOfDayMode : uint8
{
	Night = 0,
	Dynamic = 1,
	Sunrise = 2,
	Day = 3,
	Dusk = 4,
};

/** The player's options, on a page like library/references/ref_menu_in-game.jpg, and the FPS counter in the top left.
 *  What the player changed is kept in %LOCALAPPDATA%\MakeAlive\options.txt, so an update of the game keeps it; what
 *  was never changed stays as the game has it. The check, picture and measuring runs do not read that file.
 *  One for each game instance, so two players in one editor (S122) each have their own page and counter. */
UCLASS()
class MAKEALIVE_API UMAOptionsSubsystem : public UGameInstanceSubsystem
{
	GENERATED_BODY()

public:
	virtual void Deinitialize() override;

	/** Applies what is saved and puts the counter up. */
	void Begin(UWorld* World);
	/** The page over everything. In the street the game pauses and the page has a way to the main menu. */
	void Open(UWorld* World, bool bInStreet);
	/** Takes the page down, if it is up. */
	void Close();

	// What the page and the counter ask and tell.

	/** What the player chose for Name; null if never changed. */
	const int32* SavedValue(const TCHAR* Name) const { return Saved.Find(Name); }
	/** Remembers a choice, and writes it to the file. */
	void Keep(const TCHAR* Name, int32 Value);
	/** Remembers a choice without writing it yet (the Dev page's slider drags; SaveNow when the drag ends). */
	void Stage(const TCHAR* Name, int32 Value);
	/** Writes what was kept and staged to the file. */
	void SaveNow() const;
	/** Forgets a choice, and writes that to the file (the Dev page's hour going off). */
	void Forget(const TCHAR* Name);
	/** Sets the game to what is saved. */
	void Apply(UWorld* World);
	bool ShowFps() const;
	/** DLSS is chosen and this card has it. */
	bool DlssOn() const;
	/** Third-person (walking) field of view in degrees, 75 to 100, default 80: the camera component
	 *  reads this live for the walking view (the first-person lens and the aim zoom are not this). */
	float ThirdPersonFov() const;
	/** The shoulder the third-person camera keeps to where there is room, unless AutoShoulder. */
	EMAAimShoulder DefaultAimShoulder() const;
	/** The camera takes the shoulder with the view by itself (the default). */
	bool AutoShoulder() const;
	/** The camera reads the situation (sprint, crouch, zombies round you...), default on. */
	bool SmartCamera() const;
	/** Camera sway with steps: 0 off, 0.5 low, 1 full (saved "CameraSway" 0, 1, 2; default full). */
	float CameraSway() const;
	/** Mouse look speed as a multiplier of the shipped DegreesPerPixel, 0.5 to 2, default 1 (saved %). LookInput multiplies by this. */
	float MouseSensitivity() const;
	/** Mouse Y is flipped, default off. LookInput negates its pitch step when this is on. */
	bool InvertY() const;
	/** The time-of-day mode, default Night. The weather task (P178) must read this; Apply does nothing for it. */
	EMATimeOfDayMode TimeOfDayMode() const;
	/** Master volume, 0 to 1, default 1 (saved %). The project has no sound mix or sound classes yet, so
	 *  nothing applies these until one exists and reads them. */
	float MasterVolume() const;
	/** Guns and effects volume, 0 to 1, default 1. See MasterVolume. */
	float SfxVolume() const;
	/** Ambient and rain volume, 0 to 1, default 1. See MasterVolume. */
	float AmbientVolume() const;
	/** Voices volume, 0 to 1, default 1. See MasterVolume. */
	float VoicesVolume() const;
	// The Dev page (P240, DevSpace): hour and rain read -1 while never chosen, so the shipped street
	// (night, the rain actor's own amount) is untouched until Nez sets them.
	/** Dev time of day in hours, 0 to 24 (saved in tenths); -1 while never chosen. */
	float DevTimeHour() const;
	/** Dev rain, 0 to 1 (saved %); -1 while never chosen. */
	float DevRain() const;
	/** Dev fog density multiplier, 0 to 3 (saved in tenths), default 1. */
	float DevFogMultiplier() const;
	/** Dev sun/key-light intensity multiplier, 0 to 4 (saved in tenths), default 1. */
	float DevSunMultiplier() const;
	/** Dev neutral white daylight on the new-game screen, default off. */
	bool DevNeutralLight() const;
	// P274: the Dev page's gameplay cheats. Session only: held here in memory, never in Saved, so they are
	// always off at launch; DevSpace applies them to the running world. The HUD's DEV tag reads these.
	bool DevGodMode() const { return bDevGodMode; }
	bool DevZombiesOff() const { return bDevZombiesOff; }
	bool DevFreezeZombies() const { return bDevFreezeZombies; }
	bool DevFly() const { return bDevFly; }
	bool DevInfiniteAmmo() const { return bDevInfiniteAmmo; }
	/** Dev global time dilation, 0.25 to 2, default 1. */
	float DevTimeScale() const { return DevTimeScaleValue; }
	bool AnyDevCheatOn() const { return bDevGodMode || bDevZombiesOff || bDevFreezeZombies || bDevFly || bDevInfiniteAmmo || !FMath::IsNearlyEqual(DevTimeScaleValue, 1.f, 0.01f); }
	void SetDevGodMode(bool bOn) { bDevGodMode = bOn; }
	void SetDevZombiesOff(bool bOn) { bDevZombiesOff = bOn; }
	void SetDevFreezeZombies(bool bOn) { bDevFreezeZombies = bOn; }
	void SetDevFly(bool bOn) { bDevFly = bOn; }
	void SetDevInfiniteAmmo(bool bOn) { bDevInfiniteAmmo = bOn; }
	void SetDevTimeScale(float Scale) { DevTimeScaleValue = FMath::Clamp(Scale, 0.25f, 2.f); }
	/** Back to the shipped values: forgets every saved choice, saves that, and sets the game to the shipped
	 *  video values captured before the first Apply. */
	void ResetDefaults(UWorld* World);
	/** The world the page was opened over. */
	UWorld* GetPageWorld() const { return PageWorld.Get(); }
	bool IsPageInStreet() const { return bPageInStreet; }

private:
	/** Reads the file, the first time. */
	void Read();
	/** Writes Saved to the file (nothing on a run without a player). */
	void SaveFile() const;
	/** The shipped values, taken before the first Apply: what ResetDefaults goes back to. */
	void CaptureDefaults();

	/** This game instance's own player in World. */
	APlayerController* LocalController(UWorld* World) const;

	TMap<FString, int32> Saved; // only what the player changed
	bool bRead = false;
	TSharedPtr<SWidget> Page, Counter, DevTag;
	TWeakObjectPtr<UGameViewportClient> Viewport; // where Page and Counter are up
	TWeakObjectPtr<UWorld> PageWorld;
	bool bPageInStreet = false;
	float ScaleAtStart = -1.f; // r.ScreenPercentage before the player chose one: what Auto goes back to
	// The shipped values at the first Read (CaptureDefaults), for ResetDefaults.
	bool bCapturedDefaults = false;
	int32 DefaultWidth = 0, DefaultHeight = 0, DefaultWindowMode = 0;
	float DefaultVSync = 0.f, DefaultAntiAliasing = 0.f, DefaultMaxFps = 0.f;
	int32 DefaultLighting = 5, DefaultGrass = 2, DefaultDlss = 0, DefaultFrameGen = 0, DefaultReflex = 0;
	// P274 dev cheats (session only, above): never written to the file, off at every launch.
	bool bDevGodMode = false, bDevZombiesOff = false, bDevFreezeZombies = false, bDevFly = false, bDevInfiniteAmmo = false;
	float DevTimeScaleValue = 1.f;
};

/** The same, for whoever has a world at hand. */
namespace MAOptions
{
	/** Applies what is saved and puts the counter up. For each game mode's BeginPlay. */
	void Begin(UWorld* World);
	/** The page over everything. In the street the game pauses and the page has a way to the main menu. */
	void Open(UWorld* World, bool bInStreet);
	/** Takes the page down, if it is up. */
	void Close();
	/** Takes down the page of World's game instance only. */
	void Close(UWorld* World);
}
