#include "Data/MASurvivorPersonaData.h"

bool UMASurvivorPersonaData::IsMale() const
{
	return Sex == EMASurvivorSex::Male;
}

FPrimaryAssetId UMASurvivorPersonaData::GetPrimaryAssetId() const
{
	return FPrimaryAssetId(TEXT("MASurvivorPersona"), PersonaId.IsNone() ? GetFName() : PersonaId);
}
