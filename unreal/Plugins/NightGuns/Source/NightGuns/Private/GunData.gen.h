// Written by tools/P253_Weapons_WaveTwo/S095/gen_data.py from assets/guns/*.glb. Camera axes, centimetres.
#pragma once

struct FGunAnchors
{
	const TCHAR* Id;
	FVector Muzzle, Sight, Grip, Support, MagAt, Port, Lens;
	bool bHasMag, bHasLens;
};

static const FGunAnchors GunAnchors[] = {
	{ TEXT("p19"), FVector(15.50, 0.00, 5.00), FVector(-4.00, 0.00, 7.60), FVector(-3.50, 0.00, -5.00), FVector(-3.00, -2.50, -7.00), FVector(-4.00, 0.00, -8.00), FVector(0.00, 0.00, 0.00), FVector(0.00, 0.00, 0.00), true, false },
	{ TEXT("p90"), FVector(29.00, 0.00, 2.00), FVector(0.00, 0.00, 12.60), FVector(0.00, 0.00, -6.00), FVector(11.00, 0.00, -6.00), FVector(-10.00, 0.00, 8.00), FVector(0.00, 0.00, 0.00), FVector(0.00, 0.00, 0.00), true, false },
	{ TEXT("type95"), FVector(48.00, 0.00, 1.20), FVector(-9.00, 0.00, 14.70), FVector(1.50, 0.00, -7.50), FVector(17.50, 0.00, -7.00), FVector(-16.00, 0.00, -12.00), FVector(0.00, 0.00, 0.00), FVector(0.00, 0.00, 0.00), true, false },
	{ TEXT("ak47"), FVector(62.00, 0.00, 1.40), FVector(10.00, 0.00, 7.90), FVector(-9.00, 0.00, -6.50), FVector(20.00, 0.00, -3.00), FVector(7.50, 0.00, -10.00), FVector(0.00, 0.00, 0.00), FVector(0.00, 0.00, 0.00), true, false },
	{ TEXT("asval"), FVector(43.00, 0.00, 1.60), FVector(5.00, 0.00, 7.40), FVector(-7.50, 0.00, -6.00), FVector(14.00, 0.00, -3.00), FVector(5.00, 0.00, -8.00), FVector(0.00, 0.00, 0.00), FVector(0.00, 0.00, 0.00), true, false },
	{ TEXT("usas12"), FVector(56.00, 0.00, 1.40), FVector(-8.50, 0.00, 14.70), FVector(-9.50, 0.00, -7.50), FVector(28.00, 0.00, -4.00), FVector(5.00, 0.00, -13.00), FVector(0.00, 0.00, 0.00), FVector(0.00, 0.00, 0.00), true, false },
	{ TEXT("spas12"), FVector(50.00, 0.00, 3.40), FVector(-2.00, 0.00, 7.10), FVector(-9.50, 0.00, -7.00), FVector(23.00, 0.00, -4.00), FVector(0.00, 0.00, 0.00), FVector(2.00, 0.00, -4.50), FVector(0.00, 0.00, 0.00), false, false },
	{ TEXT("t5000"), FVector(67.00, 0.00, 4.20), FVector(-20.00, 0.00, 11.80), FVector(-13.50, 0.00, -7.00), FVector(12.00, 0.00, -3.00), FVector(-2.00, 0.00, -6.00), FVector(0.00, 0.00, 0.00), FVector(-18.60, 0.00, 11.80), true, true },
	{ TEXT("dragunov"), FVector(83.00, 0.00, 2.00), FVector(-17.00, 0.00, 10.80), FVector(-14.50, 0.00, -6.00), FVector(22.00, 0.00, -2.00), FVector(5.00, 0.00, -8.00), FVector(0.00, 0.00, 0.00), FVector(-12.40, 0.00, 10.80), true, true },
};
