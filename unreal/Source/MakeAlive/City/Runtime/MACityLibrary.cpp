// P287: UMACityLibrary lookups; the data is written by tools/unreal/city_library.py.
#include "City/Runtime/MACityLibrary.h"

#include "Engine/StaticMesh.h"

const UStaticMesh* FMACityLibraryEntry::LoadMesh(bool bCollision) const
{
	const TSoftObjectPtr<UStaticMesh>& Ref = bCollision ? CollisionMesh : Mesh;
	return Ref.LoadSynchronous();
}

const FMACityLibraryEntry* UMACityLibrary::Find(const FString& BuildingId) const
{
	for (const FMACityLibraryEntry& Entry : Entries)
	{
		if (Entry.BuildingId == BuildingId)
		{
			return &Entry;
		}
	}
	return nullptr;
}
