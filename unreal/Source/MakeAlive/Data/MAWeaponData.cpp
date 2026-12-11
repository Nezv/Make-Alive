#include "MAWeaponData.h"

FPrimaryAssetId UMAWeaponData::GetPrimaryAssetId() const
{
	return FPrimaryAssetId(TEXT("MAWeapon"), WeaponId.IsNone() ? GetFName() : WeaponId);
}
