// P342 stub compile + selection-logic tests for MAVehicleWeathering.cpp (no engine needed).
// Build: see run_stub_check.ps1 (MSVC BuildTools, cl.exe). Includes the real source file into this TU.
#include "UEStub.h"
#include "Vehicles/MAVehicleWeathering.cpp"

#include <cstdio>
#include <cstdlib>

static int Failures = 0;
#define CHECK(Cond, Msg) do { if (!(Cond)) { std::printf("FAIL: %s\n", Msg); ++Failures; } } while (0)

int main()
{
	// 1. Palette: every family has a positive total, every entry usable by at least one family
	for (int F = 0; F < 4; ++F)
	{
		float Sum = 0.f;
		for (const FPaintChoice& C : Palette) { Sum += C.Weights[F]; }
		std::printf("palette family %d total weight %.0f\n", F, Sum);
		CHECK(Sum > 0.f, "palette family total > 0");
	}
	for (const FPaintChoice& C : Palette)
	{
		CHECK(C.Weights[0] + C.Weights[1] + C.Weights[2] + C.Weights[3] > 0.f, "palette entry has a weight");
	}

	// 2. Archetype weights per class sum to 100 and PickWeather hits them
	for (int C = 0; C < 3; ++C)
	{
		float Sum = 0.f;
		for (int I = 0; I < (int)EWeather::Count; ++I) { Sum += WeatherWeights[C][I]; }
		CHECK(std::fabs(Sum - 100.f) < 0.01f, "weather weights sum to 100");
		int Counts[(int)EWeather::Count] = {0};
		FRandomStream Rng(1234 + C);
		const int N = 20000;
		for (int I = 0; I < N; ++I) { ++Counts[(int)PickWeather(C, Rng.FRand())]; }
		for (int I = 0; I < (int)EWeather::Count; ++I)
		{
			const float Pct = 100.f * Counts[I] / N;
			const float Want = WeatherWeights[C][I];
			if (std::fabs(Pct - Want) > 2.0f) { std::printf("FAIL: class %d weather %d got %.1f%% want %.0f%%\n", C, I, Pct, Want); ++Failures; }
		}
	}

	// 3. Palette picks: sampled colours stay inside the palette range and every family uses more than 8 distinct colours
	for (const TCHAR* Family : {TEXT("sedan"), TEXT("pickup"), TEXT("suv4x4"), TEXT("van")})
	{
		const uint8 Bit = FamilyBit(Family);
		TArray<int32> Used;
		FRandomStream Rng(77);
		for (int I = 0; I < 4000; ++I)
		{
			const FLinearColor C = PickPaint(Bit, Rng.FRand());
			int32 Best = 0; float BestD = 1e9f;
			for (int P = 0; P < (int)(sizeof(Palette) / sizeof(Palette[0])); ++P)
			{
				const FLinearColor PC = FLinearColor::FromSRGBColor(FColor(Palette[P].R, Palette[P].G, Palette[P].B));
				const float D = std::fabs(PC.R - C.R) + std::fabs(PC.G - C.G) + std::fabs(PC.B - C.B);
				if (D < BestD) { BestD = D; Best = P; }
			}
			CHECK(BestD < 1e-4f, "paint pick is a palette colour");
			Used.AddUnique(Best);
		}
		std::printf("%ls: %d palette colours used\n", *FString(Family), Used.Num());
		CHECK(Used.Num() >= 8, "family uses at least 8 palette colours");
	}

	// 4. Jitter keeps colours in range and actually varies them
	{
		const FLinearColor Base = FLinearColor::FromSRGBColor(FColor(150, 154, 158));
		FLinearColor Lo(1, 1, 1, 1), Hi(0, 0, 0, 1);
		FRandomStream Rng(9);
		for (int I = 0; I < 500; ++I)
		{
			const FLinearColor J = JitterPaint(Base, Rng.FRand(), Rng.FRand(), Rng.FRand());
			CHECK(J.R >= 0.f && J.R <= 1.f && J.G >= 0.f && J.G <= 1.f && J.B >= 0.f && J.B <= 1.f, "jitter in 0..1");
			Lo.R = FMath::Min(Lo.R, J.R); Hi.R = FMath::Max(Hi.R, J.R);
		}
		std::printf("jitter red range %.3f..%.3f around %.3f\n", Lo.R, Hi.R, Base.R);
		CHECK(Hi.R - Lo.R > 0.02f, "jitter gives visible spread");
	}

	// 5. Factory colours every known special family; unknown returns false
	for (const TCHAR* Family : {TEXT("taxi"), TEXT("police"), TEXT("ambulance"), TEXT("firetruck"), TEXT("bus"), TEXT("military_truck")})
	{
		FLinearColor Out;
		CHECK(FixedFactoryPaint(Family, Out), "factory colour exists");
	}
	{
		FLinearColor Out;
		CHECK(!FixedFactoryPaint(TEXT("pickup"), Out), "pickup is not a fixed factory colour");
	}

	// 6. PickModel: sedans ~30 % police, all other families untouched
	{
		int32 Sedans = 0, Police = 0;
		for (int I = 0; I < 20000; ++I)
		{
			const FString Key = FString::Printf(TEXT("vehicle_%d"), I);
			const FString M = MAVehicleWeathering::PickModel(TEXT("sedan_crashed"), Key);
			++Sedans;
			if (M.StartsWith(TEXT("police_"))) { ++Police; }
			CHECK(M == TEXT("sedan_crashed") || M == TEXT("police_crashed"), "pick model keeps state");
			CHECK(MAVehicleWeathering::PickModel(TEXT("pickup_intact"), Key) == TEXT("pickup_intact"), "pickup unchanged");
			CHECK(MAVehicleWeathering::PickModel(TEXT("taxi_intact"), Key) == TEXT("taxi_intact"), "taxi unchanged");
		}
		const float Pct = 100.f * Police / Sedans;
		std::printf("sedans turned police: %.1f%%\n", Pct);
		CHECK(Pct > 28.f && Pct < 32.f, "police share ~30%");
	}

	// 7. Family / class classification
	CHECK(VehicleClass(TEXT("sedan")) == 0 && VehicleClass(TEXT("taxi")) == 0 && VehicleClass(TEXT("police")) == 0, "class 0");
	CHECK(VehicleClass(TEXT("pickup")) == 1 && VehicleClass(TEXT("van")) == 1 && VehicleClass(TEXT("suv4x4")) == 1, "class 1");
	CHECK(VehicleClass(TEXT("bus")) == 2 && VehicleClass(TEXT("firetruck")) == 2 && VehicleClass(TEXT("ambulance")) == 2
		&& VehicleClass(TEXT("military_truck")) == 2, "class 2");
	CHECK(IsCivilian(TEXT("sedan")) && IsCivilian(TEXT("pickup")) && IsCivilian(TEXT("suv4x4")) && IsCivilian(TEXT("van")), "civilian");
	CHECK(!IsCivilian(TEXT("taxi")) && !IsCivilian(TEXT("police")) && !IsCivilian(TEXT("bus")), "not civilian");
	CHECK(GlassTints[0].R >= 0.f && GlassTints[5].B < 0.02f, "glass tints sane");

	// 8. Weather range sanity: Kept is the cleanest, RustBucket has the most rust, SunBaked the most fade, MudPlugged the most mud
	const FWeatherRange& Kept = WeatherRanges[(int32)EWeather::Kept];
	const FWeatherRange& Dusty = WeatherRanges[(int32)EWeather::Dusty];
	const FWeatherRange& Sun = WeatherRanges[(int32)EWeather::SunBaked];
	const FWeatherRange& MudP = WeatherRanges[(int32)EWeather::MudPlugged];
	const FWeatherRange& RustB = WeatherRanges[(int32)EWeather::RustBucket];
	const FWeatherRange& Grim = WeatherRanges[(int32)EWeather::Grimed];
	CHECK(Kept.RustMax < RustB.RustMin, "rust bucket rustier than kept");
	CHECK(Kept.MudMax < MudP.MudMin, "mud plugged muddier than kept");
	CHECK(Kept.FadeMax < Sun.FadeMin, "sun baked more faded than kept");
	CHECK(Grim.DirtMin > Kept.DirtMax && Dusty.DirtMin > Kept.DirtMax, "dusty / grimed dirtier than kept");

	if (Failures == 0) { std::printf("ALL P342 STUB CHECKS PASSED\n"); }
	return Failures == 0 ? 0 : 1;
}
