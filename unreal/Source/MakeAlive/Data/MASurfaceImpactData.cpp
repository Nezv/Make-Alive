#include "Data/MASurfaceImpactData.h"

#include "PhysicalMaterials/PhysicalMaterial.h"

const FMASurfaceImpactEntry* UMASurfaceImpactData::FindEntry(EMASurfaceType Surface) const
{
	return Entries.FindByPredicate([Surface](const FMASurfaceImpactEntry& Entry) { return Entry.Surface == Surface; });
}

const FMASurfaceImpactEntry* UMASurfaceImpactData::FindEntryByPhysicalMaterial(const UPhysicalMaterial* Material) const
{
	if (!Material)
	{
		return nullptr;
	}
	const FSoftObjectPath Path(Material);
	return Entries.FindByPredicate([&Path](const FMASurfaceImpactEntry& Entry)
	{
		return !Entry.PhysicalMaterial.IsNull() && Entry.PhysicalMaterial.ToSoftObjectPath() == Path;
	});
}

FMASurfaceImpactEntry UMASurfaceImpactData::GetEntryOrDefault(EMASurfaceType Surface) const
{
	if (const FMASurfaceImpactEntry* Found = FindEntry(Surface))
	{
		return *Found;
	}
	if (const FMASurfaceImpactEntry* Fallback = FindEntry(EMASurfaceType::Default))
	{
		return *Fallback;
	}
	return FMASurfaceImpactEntry();
}

EMASurfaceType UMASurfaceImpactData::GetSurfaceOfPhysicalMaterial(const UPhysicalMaterial* Material) const
{
	const FMASurfaceImpactEntry* Found = FindEntryByPhysicalMaterial(Material);
	return Found ? Found->Surface : EMASurfaceType::Default;
}

FPrimaryAssetId UMASurfaceImpactData::GetPrimaryAssetId() const
{
	return FPrimaryAssetId(TEXT("MASurfaceImpact"), SetId.IsNone() ? GetFName() : SetId);
}
