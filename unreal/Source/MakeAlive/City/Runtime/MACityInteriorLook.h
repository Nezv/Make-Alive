// P367: the surfaces inside the library buildings.
//
// A library mesh has one "wall" slot for the facade and the rooms alike (and one "ground" slot for the plinth and the
// floors), so which surface a pixel is cannot be told by the slot. The shell material
// (/Game/CityKit/Interior, tools/P367_Interiors_WaveOne/make_kit.py) is the facade's M_Building with a room layer on
// top: a pixel whose face looks into a room takes that room's plaster, paper, tiles, boards or concrete from real
// photo textures, the rest stays the facade exactly. Which room is where comes from the library's room polygons, as a
// small map texture per building model made here; the building's looted level and seed go in per-instance data.
//
// MA.City.Interiors 0 (or -MAInteriorsOff) leaves the city as the facade code made it, for before/after pictures.
#pragma once

#include "CoreMinimal.h"
#include "Engine/DeveloperSettings.h"
#include "MACityInteriorLook.generated.h"

class UMaterialInterface;
class AActor;
class UWorld;
struct FMACityLayout;
struct FStaticMaterial;

UCLASS(Config = Game, DefaultConfig)
class MAKEALIVE_API UMACityInteriorSettings : public UDeveloperSettings
{
	GENERATED_BODY()

public:
	/** The facade material with the room layer. */
	UPROPERTY(Config, EditAnywhere, Category = "Interior") TSoftObjectPtr<UMaterialInterface> Shell;
};

namespace MACityInteriorLook
{
	/** What kind of surfaces a room has; make_kit.py's tables are in this order. */
	enum class ERoomClass : uint8
	{
		None, Home, Kitchen, Bath, Office, Shop, Store, Hospital, School, Passage, Eatery, Guard, Garage
	};

	/** The class of a sidecar room kind in a building of this program ("" for none). */
	MAKEALIVE_API ERoomClass ClassOf(const FString& Kind, const FString& Program);

	/** A slot that is only ever inside (a library that keeps interior_wall / floor apart): the facade's weathering
	 *  leaves it alone. */
	MAKEALIVE_API bool IsInteriorSlot(const FStaticMaterial& Slot);

	/** Gives every drawn library building its room surfaces. After the facades are weathered and
	 *  FMACityBuilding::Looted is set. Logs one CITYINTERIOR line. */
	MAKEALIVE_API void Dress(UWorld* World, const FMACityLayout& Layout, const TArray<TObjectPtr<AActor>>& Spawned);
}
