#include "Survivor/Camera/MACameraSettings.h"

DEFINE_LOG_CATEGORY_STATIC(LogMACamera, Log, All);

UMACameraSettings::UMACameraSettings()
{
	//             situation                 back  right   up  wider sway
	Framings = {
		{ EMAFraming::Walk,       245.f, 45.f,  -8.f,  0.f, 1.f },
		{ EMAFraming::Sprint,     300.f, 45.f,   0.f,  8.f, 1.f },
		{ EMAFraming::Crouch,     185.f, 50.f, -24.f, -3.f, 0.6f },
		{ EMAFraming::ClimbUp,    220.f, 48.f, -22.f,  0.f, 0.7f },
		{ EMAFraming::ClimbDown,  240.f, 48.f,  28.f,  4.f, 0.7f },
		{ EMAFraming::Edge,       240.f, 52.f,  30.f,  4.f, 0.6f },
		{ EMAFraming::Cover,      190.f, 55.f,  14.f,  0.f, 0.6f },
		{ EMAFraming::Hurt,       205.f, 45.f, -14.f, -4.f, 1.4f },
		{ EMAFraming::Melee,      285.f, 52.f,  12.f,  4.f, 0.6f },
		{ EMAFraming::Surrounded, 345.f, 40.f,  48.f,  8.f, 0.5f },
		{ EMAFraming::Aim,        122.f, 41.f,   8.f, -8.f, 0.3f },
		{ EMAFraming::Indoors,     75.f, 40.f,   6.f,  0.f, 0.6f },
		{ EMAFraming::LowRoof,    135.f, 72.f,  12.f,  6.f, 0.5f },
		{ EMAFraming::Squeezed,    60.f, 30.f,   8.f,  0.f, 0.4f },
	};
}

const FMACameraFraming& UMACameraSettings::Row(EMAFraming Situation) const
{
	for (const FMACameraFraming& Each : Framings)
	{
		if (Each.Situation == Situation)
		{
			return Each;
		}
	}
	static const FMACameraFraming Walking;
	static bool bSaid = false;
	if (!bSaid)
	{
		bSaid = true;
		UE_LOG(LogMACamera, Error, TEXT("CAMERA the framing table has no row %s ([/Script/MakeAlive.MACameraSettings] Framings)"),
			*UEnum::GetValueAsString(Situation));
	}
	return Walking;
}

FMACameraFraming UMACameraSettings::Frame(const float (&Weights)[int32(EMAFraming::Count)]) const
{
	FMACameraFraming Out = Row(EMAFraming::Walk);
	for (const FMACameraFraming& Each : Framings)
	{
		const float Much = Weights[int32(Each.Situation)];
		Out.Back = FMath::Lerp(Out.Back, Each.Back, Much);
		Out.Right = FMath::Lerp(Out.Right, Each.Right, Much);
		Out.Up = FMath::Lerp(Out.Up, Each.Up, Much);
		Out.Wider = FMath::Lerp(Out.Wider, Each.Wider, Much);
		Out.Sway = FMath::Lerp(Out.Sway, Each.Sway, Much);
	}
	return Out;
}
