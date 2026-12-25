#include "Vehicles/MAVehicleWeathering.h"

#include "Components/MeshComponent.h"
#include "Components/SkinnedMeshComponent.h"
#include "Materials/Material.h"
#include "Components/SceneComponent.h"
#include "Components/StaticMeshComponent.h"
#include "Engine/StaticMesh.h"
#include "Engine/StaticMeshActor.h"
#include "Engine/World.h"
#include "GameFramework/Actor.h"
#include "Materials/MaterialInstanceDynamic.h"
#include "Materials/MaterialInterface.h"
#include "Math/RandomStream.h"
#include "Misc/Crc.h"

namespace
{
	// tools/P202_Vehicles_WaveOne/vehicles_unreal/vehicle_materials.py: M_VehiclePaint parameters Colour (vector),
	// Dirt, Mud, Rust, Fade, Burn (scalars); M_VehicleGlass Tint (vector), Dirt, Cracks, Soot; M_VehicleGlassFar Tint,
	// Rough; M_VehicleInterior Dirt, Burn. The instances MI_VehiclePaint_<colour>, MI_VehicleGlass_Dirty / _Broken /
	// _Burned, MI_VehicleGlassFar, MI_VehicleInterior.
	const TCHAR* InstancesDir = TEXT("/Game/Authored/Environment/Vehicles/Instances");

	/** Poses of a weathered vehicle. */
	enum class EPose : uint8
	{
		AsPlaced,
		Diagonal,
		Rolled,
	};

	void SplitModel(const FString& Model, FString& OutFamily, FString& OutState)
	{
		int32 Cut = INDEX_NONE;
		if (Model.FindLastChar(TEXT('_'), Cut))
		{
			OutFamily = Model.Left(Cut);
			OutState = Model.Mid(Cut + 1);
		}
		else
		{
			OutFamily = Model;
			OutState = TEXT("intact");
		}
	}

	/** Cars that may be swung across the road or turned over (the bus, fire engine, ambulance and army truck stay as placed). */
	bool IsLight(const FString& Family)
	{
		return Family == TEXT("sedan") || Family == TEXT("taxi") || Family == TEXT("police") || Family == TEXT("pickup")
			|| Family == TEXT("suv4x4") || Family == TEXT("van");
	}

	/** Cars whose paint colour the weathering picks (a taxi stays yellow, a cruiser black and white, the rest keep theirs). */
	bool IsCivilian(const FString& Family)
	{
		return Family == TEXT("sedan") || Family == TEXT("pickup") || Family == TEXT("suv4x4") || Family == TEXT("van");
	}

	UMaterialInterface* LoadInstance(const TCHAR* Name)
	{
		const FString Path = FString::Printf(TEXT("%s/%s.%s"), InstancesDir, Name, Name);
		return LoadObject<UMaterialInterface>(nullptr, *Path, nullptr, LOAD_Quiet | LOAD_NoWarn);
	}

	UStaticMesh* LoadVehicleMesh(const FString& Model)
	{
		const FString Path = FString::Printf(TEXT("/Game/Vehicles/%s.%s"), *Model, *Model);
		return LoadObject<UStaticMesh>(nullptr, *Path, nullptr, LOAD_Quiet | LOAD_NoWarn);
	}

	// ------------------------------------------------------------------ paint
	// Family bits of the civilian palette: one table, a weight per family, so a sedan, a pickup, a 4x4 and a van each
	// draw from their own colour mix (a van is usually white or grey, a pickup work-coloured, a sedan a wider spread).

	constexpr uint8 FamSedan = 1;
	constexpr uint8 FamPickup = 2;
	constexpr uint8 FamSuv = 4;
	constexpr uint8 FamVan = 8;

	uint8 FamilyBit(const FString& Family)
	{
		if (Family == TEXT("sedan")) return FamSedan;
		if (Family == TEXT("pickup")) return FamPickup;
		if (Family == TEXT("suv4x4")) return FamSuv;
		if (Family == TEXT("van")) return FamVan;
		return 0;
	}

	/** sRGB bytes. Drier, brighter factory paints than the old grey-teal set so cars hold their own against bright
	 *  overcast streets; dusty brights and dark earth tones still sit beside each other. Weight 0 = not for that family. */
	struct FPaintChoice
	{
		uint8 R, G, B;
		float Weights[4]; // sedan, pickup, suv4x4, van
	};
	const FPaintChoice Palette[] = {
		{ 52,  96, 102, {11.f,  4.f,  6.f,  4.f}}, // slate teal
		{ 64,  90, 118, {10.f,  6.f,  7.f,  6.f}}, // steel blue
		{120, 148, 166, { 5.f,  3.f,  2.f,  5.f}}, // pale sky blue
		{ 34,  48,  76, { 7.f,  2.f,  8.f,  3.f}}, // dark navy
		{ 42,  46,  52, {12.f, 10.f, 12.f,  8.f}}, // charcoal
		{ 20,  21,  24, { 8.f,  4.f,  8.f,  2.f}}, // black
		{ 86,  94,  54, { 8.f,  9.f, 12.f,  3.f}}, // dull olive
		{ 46,  74,  56, { 5.f,  5.f,  9.f,  2.f}}, // forest green
		{106, 122, 102, { 4.f,  3.f,  3.f,  3.f}}, // sage green
		{112,  78,  52, { 6.f, 11.f,  8.f,  6.f}}, // faded brown
		{156, 134, 100, { 4.f,  9.f,  6.f,  7.f}}, // sand / tan
		{104, 108, 112, {12.f, 12.f,  8.f, 10.f}}, // medium grey
		{150, 154, 158, {10.f,  6.f,  6.f,  7.f}}, // dusty silver
		{208, 206, 196, { 7.f, 14.f,  5.f, 18.f}}, // dirty white
		{204, 190, 158, { 3.f,  3.f,  2.f,  6.f}}, // cream
		{136,  52,  46, { 6.f,  7.f,  5.f,  4.f}}, // faded brick red
		{ 92,  42,  46, { 4.f,  2.f,  4.f,  2.f}}, // maroon
		{150,  84,  44, { 2.f,  4.f,  3.f,  3.f}}, // burnt orange
		{166, 138,  64, { 2.f,  1.f,  1.f,  3.f}}, // faded ochre
		{ 66, 128, 128, { 2.f,  1.f,  1.f,  2.f}}, // faded turquoise
		{ 78,  58,  42, { 2.f,  4.f,  4.f,  2.f}}, // dark brown
	};

	FLinearColor PickPaint(uint8 Bit, float Die)
	{
		float Total = 0.f;
		for (const FPaintChoice& C : Palette)
		{
			for (int32 F = 0; F < 4; ++F)
			{
				if (Bit & (1 << F))
				{
					Total += C.Weights[F];
				}
			}
		}
		float At = Die * Total;
		for (const FPaintChoice& C : Palette)
		{
			for (int32 F = 0; F < 4; ++F)
			{
				if (Bit & (1 << F))
				{
					const float W = C.Weights[F];
					if (At < W)
					{
						return FLinearColor::FromSRGBColor(FColor(C.R, C.G, C.B));
					}
					At -= W;
				}
			}
		}
		return FLinearColor::FromSRGBColor(FColor(104, 108, 112));
	}

	/** The factory colours of the liveried vehicles (same sRGB bytes as MI_VehiclePaint_<colour>); a little fade and
	 *  repaint variation is layered on these too, so one taxi is not the next taxi's twin. */
	bool FixedFactoryPaint(const FString& Family, FLinearColor& Out)
	{
		struct FFactory
		{
			const TCHAR* Family;
			uint8 R, G, B;
		};
		const FFactory Factories[] = {
			{TEXT("taxi"), 214, 166, 38},
			{TEXT("police"), 16, 17, 20},
			{TEXT("ambulance"), 214, 210, 196},
			{TEXT("firetruck"), 150, 30, 26},
			{TEXT("bus"), 222, 210, 170},
			{TEXT("military_truck"), 78, 82, 48},
		};
		for (const FFactory& F : Factories)
		{
			if (Family == F.Family)
			{
				Out = FLinearColor::FromSRGBColor(FColor(F.R, F.G, F.B));
				return true;
			}
		}
		return false;
	}

	/** Per-car paint variation around the chosen colour: some sun-faded or deeper repaint, slight warm/cool shift. */
	FLinearColor JitterPaint(const FLinearColor& Base, float SatDie, float ValDie, float WarmDie)
	{
		const float Lum = 0.30f * Base.R + 0.59f * Base.G + 0.11f * Base.B;
		const float Sat = 0.86f + 0.30f * SatDie;
		const float Val = 0.88f + 0.26f * ValDie;
		const float Warm = (WarmDie - 0.5f) * 0.14f;
		FLinearColor Out;
		Out.R = FMath::Clamp(FMath::Lerp(Lum, Base.R, Sat) * Val * (1.0f + Warm), 0.f, 1.f);
		Out.G = FMath::Clamp(FMath::Lerp(Lum, Base.G, Sat) * Val, 0.f, 1.f);
		Out.B = FMath::Clamp(FMath::Lerp(Lum, Base.B, Sat) * Val * (1.0f - Warm), 0.f, 1.f);
		Out.A = 1.f;
		return Out;
	}

	// ------------------------------------------------------------------ weathering archetypes

	enum class EWeather : uint8
	{
		Kept,       // shed-kept, only recently abandoned: still glossy, chrome still glints
		Dusty,      // a thick coat of road dust on every flat and run
		SunBaked,   // chalked roof and bonnet, flaking paint
		MudPlugged, // off-road / farm truck: caked low and splashed high
		RustBucket, // eaten through at arches and sills
		Grimed,     // road grime and oil, low and dirty all over
		Count
	};

	struct FWeatherRange
	{
		float DirtMin, DirtMax;
		float MudMin, MudMax;
		float RustMin, RustMax;
		float FadeMin, FadeMax;
	};
	const FWeatherRange WeatherRanges[static_cast<int32>(EWeather::Count)] = {
		/* Kept */       {0.22f, 0.38f, 0.16f, 0.30f, 0.16f, 0.30f, 0.10f, 0.26f},
		/* Dusty */      {0.72f, 0.96f, 0.28f, 0.44f, 0.30f, 0.46f, 0.32f, 0.52f},
		/* SunBaked */   {0.44f, 0.64f, 0.24f, 0.40f, 0.42f, 0.62f, 0.72f, 1.00f},
		/* MudPlugged */ {0.48f, 0.68f, 0.86f, 1.18f, 0.42f, 0.62f, 0.28f, 0.48f},
		/* RustBucket */ {0.48f, 0.68f, 0.42f, 0.64f, 0.95f, 1.25f, 0.56f, 0.84f},
		/* Grimed */     {0.86f, 1.10f, 0.66f, 0.94f, 0.52f, 0.78f, 0.32f, 0.54f},
	};

	/** Share of each archetype per vehicle class (rows sum to 100): 0 sedan, 1 work (pickup, van, 4x4), 2 heavy and liveried. */
	const float WeatherWeights[3][static_cast<int32>(EWeather::Count)] = {
		{16.f, 22.f, 22.f, 10.f, 12.f, 18.f},
		{ 9.f, 20.f, 16.f, 22.f, 18.f, 15.f},
		{ 8.f, 24.f, 20.f, 14.f, 16.f, 18.f},
	};

	int32 VehicleClass(const FString& Family)
	{
		if (Family == TEXT("sedan") || Family == TEXT("taxi") || Family == TEXT("police")) return 0;
		if (Family == TEXT("pickup") || Family == TEXT("van") || Family == TEXT("suv4x4")) return 1;
		return 2;
	}

	EWeather PickWeather(int32 Class, float Die)
	{
		const float* Weights = WeatherWeights[FMath::Clamp(Class, 0, 2)];
		float At = Die * 100.f;
		for (int32 I = 0; I < static_cast<int32>(EWeather::Count); ++I)
		{
			if (At < Weights[I])
			{
				return static_cast<EWeather>(I);
			}
			At -= Weights[I];
		}
		return EWeather::Dusty;
	}

	// ------------------------------------------------------------------ glass

	/** Linear tints of old laminated glass and smoke. */
	struct FGlassTint
	{
		float R, G, B;
	};
	const FGlassTint GlassTints[] = {
		{0.012f, 0.030f, 0.022f}, // green
		{0.016f, 0.026f, 0.036f}, // blue-grey
		{0.022f, 0.024f, 0.026f}, // smoke
		{0.034f, 0.026f, 0.016f}, // bronze
		{0.012f, 0.032f, 0.030f}, // teal
		{0.010f, 0.011f, 0.012f}, // charcoal
	};

	/** The kind of a vehicle mesh's material slot, as import_drivable.py's slot_key; none for tyres and the like. */
	FName SlotKind(const FName SlotName)
	{
		const FString Slot = SlotName.ToString().ToLower();
		for (const TCHAR* Kind : {TEXT("glass_far"), TEXT("paint"), TEXT("trim"), TEXT("glass"), TEXT("interior")})
		{
			if (Slot.StartsWith(Kind))
			{
				return FName(Kind);
			}
		}
		return NAME_None;
	}

	/** False: on this kind of mesh the engine would draw its default material in its place. */
	bool CanDraw(const UMaterialInterface* Material, bool bSkinned)
	{
		const UMaterial* Base = Material ? Material->GetMaterial() : nullptr;
		return !bSkinned || !Base || Base->GetUsageByFlag(MATUSAGE_SkeletalMesh);
	}

	FVector LocalOnVehicle(bool bLengthIsY, double Across, double Along, double Z)
	{
		return bLengthIsY ? FVector(Across, Along, Z) : FVector(Along, Across, Z);
	}
}

namespace MAVehicleWeathering
{
	FString PickModel(const FString& Model, const FString& Key)
	{
		FString Family, State;
		SplitModel(Model, Family, State);
		if (Family != TEXT("sedan"))
		{
			return Model;
		}
		FRandomStream Rng((int32)FCrc::StrCrc32(*Key) ^ 0x2F6B3D);
		// sedans are 27 % of the mix and cruisers 6 %: 30 % of the sedans turned cruiser makes about 15 % police cars
		return Rng.FRand() < 0.30f ? FString::Printf(TEXT("police_%s"), *State) : Model;
	}

	void Apply(AStaticMeshActor* Vehicle, const FString& Model, const FString& Key)
	{
		UStaticMeshComponent* Comp = Vehicle ? Vehicle->GetStaticMeshComponent() : nullptr;
		if (!Comp || !Comp->GetStaticMesh())
		{
			return;
		}
		FString Family, State;
		SplitModel(Model, Family, State);

		// every draw up front, so one decision never moves another's; the first nine are the original order, so a
		// seed's pose stays where it was and the P342 draws are only appended
		FRandomStream Rng((int32)FCrc::StrCrc32(*Key) ^ 0x51ED27);
		const float PoseDie = Rng.FRand();
		const float RollKindDie = Rng.FRand();
		const float AmountDie = Rng.FRand();
		const float SignDie = Rng.FRand();
		const float ColourDie = Rng.FRand();
		const float DirtDie = Rng.FRand();
		const float MudDie = Rng.FRand();
		const float RustDie = Rng.FRand();
		const float FadeDie = Rng.FRand();
		// P342
		const float ArchetypeDie = Rng.FRand();
		const float SaturateDie = Rng.FRand();
		const float ValueDie = Rng.FRand();
		const float WarmDie = Rng.FRand();
		const float TintDie = Rng.FRand();
		const float BrightDie = Rng.FRand();
		const float GlassDirtDie = Rng.FRand();
		const float CrackDie = Rng.FRand();
		const float CrackedGlassDie = Rng.FRand();
		const float SootDie = Rng.FRand();
		const float InteriorDie = Rng.FRand();

		EPose Pose = EPose::AsPlaced;
		if (IsLight(Family))
		{
			Pose = PoseDie < 0.13f ? EPose::Rolled : PoseDie < 0.33f ? EPose::Diagonal : EPose::AsPlaced;
		}

		if (Pose != EPose::AsPlaced)
		{
			const FTransform Old = Vehicle->GetActorTransform();
			const FBoxSphereBounds OldBounds = Comp->GetStaticMesh()->GetBounds();
			const FVector OldCentre = Old.TransformPosition(OldBounds.Origin);
			const double SignedTurn = SignDie < 0.5f ? 1.0 : -1.0;
			FQuat NewRot = Old.GetRotation();
			double NewZ = Old.GetLocation().Z;
			FBoxSphereBounds NewBounds = OldBounds;

			if (Pose == EPose::Diagonal)
			{
				// across the road: 18 to 38 degrees more than the generator's own skew
				const double Extra = SignedTurn * (18.0 + 20.0 * AmountDie);
				NewRot = FQuat(FVector::UpVector, FMath::DegreesToRadians(Extra)) * Old.GetRotation();
				Vehicle->Tags.AddUnique(TEXT("MACrashedAngle"));
			}
			else
			{
				// a wreck that rolled: the crashed mesh, if the car was still whole, turned about its long axis
				if (State == TEXT("intact"))
				{
					if (UStaticMesh* Crashed = LoadVehicleMesh(Family + TEXT("_crashed")))
					{
						Comp->SetStaticMesh(Crashed);
						State = TEXT("crashed");
						NewBounds = Crashed->GetBounds();
					}
				}
				const bool bLengthIsY = NewBounds.BoxExtent.Y >= NewBounds.BoxExtent.X;
				const FVector LongAxis = bLengthIsY ? FVector::YAxisVector : FVector::XAxisVector;
				const double RollDeg = RollKindDie < 0.7f
					? SignedTurn * (82.0 + 12.0 * AmountDie)  // on its side, leaning a little
					: 180.0 + (AmountDie - 0.5) * 10.0;       // on its roof
				NewRot = Old.GetRotation() * FQuat(LongAxis, FMath::DegreesToRadians(RollDeg));

				// ground it: where the wheels stood is where the lowest corner of the turned bounds goes (2 cm into the road)
				const double GroundMinZ = Old.GetLocation().Z + OldBounds.Origin.Z - OldBounds.BoxExtent.Z;
				double MinRelZ = TNumericLimits<double>::Max();
				for (int32 Corner = 0; Corner < 8; ++Corner)
				{
					const FVector Offset((Corner & 1) ? NewBounds.BoxExtent.X : -NewBounds.BoxExtent.X,
						(Corner & 2) ? NewBounds.BoxExtent.Y : -NewBounds.BoxExtent.Y,
						(Corner & 4) ? NewBounds.BoxExtent.Z : -NewBounds.BoxExtent.Z);
					MinRelZ = FMath::Min(MinRelZ, NewRot.RotateVector(NewBounds.Origin + Offset).Z);
				}
				NewZ = GroundMinZ - MinRelZ - 2.0;
				Vehicle->Tags.AddUnique(TEXT("MAOverturned"));
			}

			// turn about the bounds centre, so the car stays where the generator put its middle
			const FVector Pivot = NewRot.RotateVector(NewBounds.Origin);
			Vehicle->SetActorLocationAndRotation(FVector(OldCentre.X - Pivot.X, OldCentre.Y - Pivot.Y, NewZ), NewRot, false,
				nullptr, ETeleportType::TeleportPhysics);
		}

		// ------------------------------------------------------------------ look, after any mesh swap (a new mesh
		// brings its own materials back). Only parameters the existing masters already declare are set on MIDs, so the
		// shader, the draw count and the GPU cost are unchanged.

		const bool bBurned = State == TEXT("burned");
		const bool bWrecked = State == TEXT("crashed") || Pose == EPose::Rolled;
		// some intact light cars were vandalised or cracked a window before the end: a cracked windscreen only
		const bool bCrackedIntact = !bBurned && !bWrecked && IsLight(Family) && CrackedGlassDie < 0.10f;

		// paint: palette + jitter, archetype + family and wreck bias
		const int32 Class = VehicleClass(Family);
		const EWeather Weather = PickWeather(Class, ArchetypeDie);
		const FWeatherRange& Range = WeatherRanges[static_cast<int32>(Weather)];
		FLinearColor PaintColour(0.f, 0.f, 0.f, 1.f);
		bool bSetPaintColour = false;
		if (IsCivilian(Family))
		{
			PaintColour = PickPaint(FamilyBit(Family), ColourDie);
			bSetPaintColour = true;
		}
		else if (FixedFactoryPaint(Family, PaintColour))
		{
			bSetPaintColour = true;
		}
		if (bSetPaintColour)
		{
			PaintColour = JitterPaint(PaintColour, SaturateDie, ValueDie, WarmDie);
		}

		float DirtBias = 0.f;
		float MudBias = 0.f;
		float RustBias = 0.f;
		if (Family == TEXT("pickup")) { MudBias = 0.08f; RustBias = 0.06f; }
		else if (Family == TEXT("suv4x4")) { MudBias = 0.10f; RustBias = 0.04f; }
		else if (Family == TEXT("van")) { DirtBias = 0.06f; MudBias = 0.04f; }
		else if (Family == TEXT("taxi")) { MudBias = 0.02f; }
		else if (Class == 2) { DirtBias = 0.08f; MudBias = 0.06f; RustBias = 0.04f; }
		const float WreckMud = bWrecked ? 0.08f : 0.f;
		const float WreckDirt = bWrecked ? 0.05f : 0.f;
		const float WreckRust = bWrecked ? 0.05f : 0.f;
		const float Dirt = FMath::Clamp(FMath::Lerp(Range.DirtMin, Range.DirtMax, DirtDie) + DirtBias + WreckDirt, 0.f, 1.25f);
		const float Mud = FMath::Clamp(FMath::Lerp(Range.MudMin, Range.MudMax, MudDie) + MudBias + WreckMud, 0.f, 1.25f);
		const float Rust = FMath::Clamp(FMath::Lerp(Range.RustMin, Range.RustMax, RustDie) + RustBias + WreckRust, 0.f, 1.35f);
		const float Fade = FMath::Clamp(FMath::Lerp(Range.FadeMin, Range.FadeMax, FadeDie), 0.f, 1.0f);

		// glass: tint, dust film (some windows nearly clean, some opaque), cracks on broken panes, soot when burned
		const FGlassTint& TintChoice = GlassTints[FMath::Clamp(static_cast<int32>(TintDie * 6.f), 0, 5)];
		const float TintGain = 0.80f + 0.55f * BrightDie;
		const FLinearColor GlassTint(TintChoice.R * TintGain, TintChoice.G * TintGain, TintChoice.B * TintGain, 1.f);
		// the glass master's film needs Dirt well under 0.5 before a pane turns clear, so the range runs almost to zero
		float GlassWeather = 0.f;
		if (Weather == EWeather::Dusty || Weather == EWeather::SunBaked) { GlassWeather = 0.15f; }
		else if (Weather == EWeather::Kept) { GlassWeather = -0.12f; }
		else if (Weather == EWeather::Grimed) { GlassWeather = 0.06f; }

		float GlassDirt = 0.5f;
		float GlassCracks = 0.f;
		float GlassSoot = 0.f;
		if (bBurned)
		{
			GlassDirt = 0.62f + 0.36f * GlassDirtDie;
			GlassCracks = 0.45f + 0.45f * CrackDie;
			GlassSoot = 0.62f + 0.30f * SootDie;
		}
		else if (bWrecked)
		{
			GlassDirt = FMath::Clamp(0.30f + 0.55f * GlassDirtDie + 0.5f * GlassWeather, 0.15f, 1.0f);
			GlassCracks = 0.62f + 0.38f * CrackDie;
		}
		else if (bCrackedIntact)
		{
			GlassDirt = FMath::Clamp(0.18f + 0.52f * GlassDirtDie + 0.5f * GlassWeather, 0.10f, 0.95f);
			GlassCracks = 0.42f + 0.34f * CrackDie;
		}
		else
		{
			GlassDirt = FMath::Clamp(0.06f + 0.84f * GlassDirtDie + GlassWeather, 0.02f, 1.0f);
		}

		// far glass (LOD1): the same tint, matted and dust-brown as the film thickens; soot-dark for a burned car
		FLinearColor FarTint;
		float FarRough = 0.09f;
		if (bBurned)
		{
			FarTint = FLinearColor(0.016f, 0.014f, 0.012f, 1.f);
			FarRough = 0.62f + 0.22f * GlassDirtDie;
		}
		else
		{
			const float DustK = FMath::Clamp((GlassDirt - 0.30f) / 0.70f, 0.f, 1.f);
			FarTint = FLinearColor(FMath::Lerp(GlassTint.R * 2.0f, 0.205f, DustK), FMath::Lerp(GlassTint.G * 2.0f, 0.172f, DustK),
				FMath::Lerp(GlassTint.B * 2.0f, 0.130f, DustK), 1.f);
			FarRough = 0.08f + 0.30f * GlassDirt;
		}

		const float InteriorDirt = FMath::Clamp(0.25f + 0.62f * InteriorDie + (bWrecked ? 0.10f : 0.f), 0.1f, 1.2f);

		const UStaticMesh* Mesh = Comp->GetStaticMesh();
		const TArray<FStaticMaterial>& Slots = Mesh->GetStaticMaterials();
		UMaterialInterface* GlassParent = nullptr;
		if (!bBurned)
		{
			GlassParent = LoadInstance((bWrecked || bCrackedIntact) ? TEXT("MI_VehicleGlass_Broken") : TEXT("MI_VehicleGlass_Dirty"));
		}
		TMap<UMaterialInterface*, UMaterialInstanceDynamic*> Painted; // paint and trim share one instance: one MID for both
		const int32 Count = FMath::Min(Comp->GetNumMaterials(), Slots.Num());
		for (int32 Index = 0; Index < Count; ++Index)
		{
			const FString Slot = Slots[Index].MaterialSlotName.ToString().ToLower();
			if (Slot.StartsWith(TEXT("glass_far")))
			{
				UMaterialInterface* Current = Comp->GetMaterial(Index);
				if (Current)
				{
					if (UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Current, Vehicle))
					{
						Mid->SetVectorParameterValue(TEXT("Tint"), FarTint);
						Mid->SetScalarParameterValue(TEXT("Rough"), FarRough);
						Comp->SetMaterial(Index, Mid);
					}
				}
				continue;
			}
			if (Slot.StartsWith(TEXT("glass")))
			{
				UMaterialInterface* Parent = bBurned ? Comp->GetMaterial(Index) : (GlassParent ? GlassParent : Comp->GetMaterial(Index));
				if (Parent)
				{
					if (UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Parent, Vehicle))
					{
						Mid->SetVectorParameterValue(TEXT("Tint"), GlassTint);
						Mid->SetScalarParameterValue(TEXT("Dirt"), GlassDirt);
						Mid->SetScalarParameterValue(TEXT("Cracks"), GlassCracks);
						Mid->SetScalarParameterValue(TEXT("Soot"), GlassSoot);
						Comp->SetMaterial(Index, Mid);
					}
				}
				continue;
			}
			if (Slot.StartsWith(TEXT("interior")))
			{
				// a burned cabin keeps its charred instance; the rest get their own dust
				UMaterialInterface* Current = bBurned ? nullptr : Comp->GetMaterial(Index);
				if (Current)
				{
					if (UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Current, Vehicle))
					{
						Mid->SetScalarParameterValue(TEXT("Dirt"), InteriorDirt);
						Comp->SetMaterial(Index, Mid);
					}
				}
				continue;
			}
			UMaterialInterface* Current = Comp->GetMaterial(Index);
			if (bBurned || !Current || !(Slot.StartsWith(TEXT("paint")) || Slot.StartsWith(TEXT("trim"))))
			{
				continue;
			}
			UMaterialInstanceDynamic** Found = Painted.Find(Current);
			UMaterialInstanceDynamic* Mid = Found ? *Found : nullptr;
			if (!Mid)
			{
				Mid = UMaterialInstanceDynamic::Create(Current, Vehicle);
				if (!Mid)
				{
					continue;
				}
				if (bSetPaintColour)
				{
					Mid->SetVectorParameterValue(TEXT("Colour"), PaintColour);
				}
				Mid->SetScalarParameterValue(TEXT("Fade"), Fade);
				Mid->SetScalarParameterValue(TEXT("Dirt"), Dirt);
				Mid->SetScalarParameterValue(TEXT("Mud"), Mud);
				Mid->SetScalarParameterValue(TEXT("Rust"), Rust);
				Painted.Add(Current, Mid);
			}
			Comp->SetMaterial(Index, Mid);
		}
	}

	void CopyLook(const UMeshComponent* From, UMeshComponent* To)
	{
		if (!From || !To)
		{
			return;
		}
		TMap<FName, UMaterialInterface*> Worn;
		for (const FName& Name : From->GetMaterialSlotNames())
		{
			if (const FName Kind = SlotKind(Name); !Kind.IsNone())
			{
				Worn.Add(Kind, From->GetMaterial(From->GetMaterialIndex(Name)));
			}
		}
		const bool bSkinned = To->IsA<USkinnedMeshComponent>();
		for (const FName& Name : To->GetMaterialSlotNames())
		{
			const int32 Index = To->GetMaterialIndex(Name);
			UMaterialInterface* const* Material = Worn.Find(SlotKind(Name));
			if (Material && CanDraw(*Material, bSkinned))
			{
				To->SetMaterial(Index, *Material);
			}
			else if (!CanDraw(To->GetMaterial(Index), bSkinned))
			{
				To->SetMaterial(Index, nullptr); // NightGlass's window glass is for static meshes only: the car's own
			}
		}
	}

	AActor* AddPoliceLightbar(AStaticMeshActor* Vehicle)
	{
		UStaticMeshComponent* Comp = Vehicle ? Vehicle->GetStaticMeshComponent() : nullptr;
		UWorld* World = Vehicle ? Vehicle->GetWorld() : nullptr;
		if (!Comp || !Comp->GetStaticMesh() || !World)
		{
			return nullptr;
		}
		const FString MeshName = Comp->GetStaticMesh()->GetName();
		if (!MeshName.StartsWith(TEXT("police")) || MeshName.EndsWith(TEXT("burned")))
		{
			return nullptr;
		}
		UStaticMesh* Cube = LoadObject<UStaticMesh>(nullptr, TEXT("/Engine/BasicShapes/Cube.Cube"), nullptr, LOAD_Quiet | LOAD_NoWarn);
		UMaterialInterface* Plain = LoadObject<UMaterialInterface>(nullptr, TEXT("/Engine/BasicShapes/BasicShapeMaterial.BasicShapeMaterial"),
			nullptr, LOAD_Quiet | LOAD_NoWarn);
		if (!Cube || !Plain)
		{
			return nullptr;
		}

		// The mesh's own frame, cm: the roof is the top of the bounds, the bar sits on its middle. The built-in textured bar
		// is 15 cm tall up there; this one wraps its top: a dark mount plate, then a red and a blue lens.
		const FBoxSphereBounds Bounds = Comp->GetStaticMesh()->GetBounds();
		const bool bLengthIsY = Bounds.BoxExtent.Y >= Bounds.BoxExtent.X;
		const double Top = Bounds.Origin.Z + Bounds.BoxExtent.Z;
		const FVector Middle(Bounds.Origin.X, Bounds.Origin.Y, Top);

		FActorSpawnParameters Params;
		Params.SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
		AActor* Bar = World->SpawnActor<AActor>(AActor::StaticClass(), Vehicle->GetActorTransform(), Params);
		if (!Bar)
		{
			return nullptr;
		}
		USceneComponent* Root = NewObject<USceneComponent>(Bar, TEXT("Root"));
		Root->SetMobility(EComponentMobility::Movable);
		Bar->SetRootComponent(Root);
		Root->RegisterComponent();
		Bar->Tags.Add(TEXT("MACityGameplay"));
		Bar->Tags.Add(TEXT("MAPoliceLightbar"));

		struct FPiece
		{
			const TCHAR* Name;
			double Across, Z;       // centre, cm from the roof middle
			double SizeAcross, SizeAlong, SizeZ;
			FLinearColor Colour;
		};
		// Sleek low-profile plates flush on the built-in bar's top (Top = its top face): a 2.5 cm dark mount sunk 1 cm into
		// the housing, and two 3.5 cm lens plates resting on it, narrower than the housing so nothing overhangs or doubles it.
		const FPiece Pieces[] = {
			{TEXT("Mount"), 0.0, 0.25, 120.0, 22.0, 2.5, FLinearColor(0.012f, 0.012f, 0.014f)},
			{TEXT("Red"), 28.0, 2.25, 52.0, 17.0, 3.5, FLinearColor(0.42f, 0.015f, 0.012f)},
			{TEXT("Blue"), -28.0, 2.25, 52.0, 17.0, 3.5, FLinearColor(0.015f, 0.05f, 0.45f)},
		};
		for (const FPiece& Piece : Pieces)
		{
			UStaticMeshComponent* Part = NewObject<UStaticMeshComponent>(Bar, FName(*FString::Printf(TEXT("Lightbar_%s"), Piece.Name)));
			Part->SetMobility(EComponentMobility::Movable);
			Part->SetStaticMesh(Cube);
			if (UMaterialInstanceDynamic* Mid = UMaterialInstanceDynamic::Create(Plain, Bar))
			{
				Mid->SetVectorParameterValue(TEXT("Color"), Piece.Colour);
				Part->SetMaterial(0, Mid);
			}
			Part->SetCollisionEnabled(ECollisionEnabled::NoCollision);
			Part->SetCastShadow(false);
			Part->SetupAttachment(Root);
			Part->RegisterComponent();
			Bar->AddInstanceComponent(Part);
			// the bar is in the vehicle's frame: place each piece with the vehicle's transform, no scale on the vehicle
			const FVector Local = Middle + LocalOnVehicle(bLengthIsY, Piece.Across, 0.0, Piece.Z);
			const FVector Size = bLengthIsY ? FVector(Piece.SizeAcross, Piece.SizeAlong, Piece.SizeZ) : FVector(Piece.SizeAlong, Piece.SizeAcross, Piece.SizeZ);
			Part->SetWorldTransform(FTransform(FQuat::Identity, Local, Size / 100.0) * Vehicle->GetActorTransform());
		}
		Bar->AttachToActor(Vehicle, FAttachmentTransformRules::KeepWorldTransform);
		return Bar;
	}
}
