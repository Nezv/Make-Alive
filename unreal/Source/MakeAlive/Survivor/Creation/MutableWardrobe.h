// S127 · Milestone 1: the survivors' wardrobe on UE 5.8 Mutable (SPECS 5.34).
//
// Runtime half: UMutableWardrobeComponent makes a UCustomizableObjectInstance of a CO_Survivor_* asset, sets its
// parameters by name and attaches the merged skeletal mesh to a MetaHuman's body component.
// Editor half (UMutableGraphLib, WITH_EDITOR only): generic node/pin calls for the Customizable Object graph, which the
// Mutable plugin keeps private, so that tools/P258_Clothes_WaveThree/characters/mutable/build_pilot.py can author the graph from Python.
#pragma once

#include "CoreMinimal.h"
#include "Components/ActorComponent.h"
#include "Kismet/BlueprintFunctionLibrary.h"
#include "MutableWardrobe.generated.h"

class UCustomizableObject;
class UCustomizableObjectInstance;
class UCustomizableObjectInstanceUsage;
class USkeletalMesh;
class USkeletalMeshComponent;
class UEdGraphNode;
struct FUpdateContext;
class UCustomizableObjectInstance;

/** The parameter names of the CO_Survivor_* assets (build_pilot.py makes them; keep both in step). */
namespace MutableWardrobeNames
{
	inline const TCHAR* InnerTop = TEXT("InnerTop");
	inline const TCHAR* OuterLayer = TEXT("OuterLayer");
	inline const TCHAR* Bottoms = TEXT("Bottoms");
	inline const TCHAR* Footwear = TEXT("Footwear");
	inline const TCHAR* Headwear = TEXT("Headwear");
	inline const TCHAR* Dirt = TEXT("DirtAmount");
	inline const TCHAR* Blood = TEXT("BloodAmount");
	inline const TCHAR* Tear = TEXT("TearMaskStrength");
	inline const TCHAR* Tint = TEXT("FabricTint");
	inline const TCHAR* BodyBuild = TEXT("BodyBuild");
	/** P258: the survivors' three body shapes, 0..1 each; the body and every garment carry the same three morph targets. */
	inline const TCHAR* BodySlim = TEXT("BodySlim");
	inline const TCHAR* BodyHeavy = TEXT("BodyHeavy");
	inline const TCHAR* BodyBroad = TEXT("BodyBroad");
}

/** What one survivor wears and how worn it is: the whole input of the wardrobe. */
USTRUCT(BlueprintType)
struct FMutableWardrobeLook
{
	GENERATED_BODY()

	/** Option names of the slot's enum parameter ("None" = nothing worn). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wardrobe") FString InnerTop = TEXT("None");
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wardrobe") FString OuterLayer = TEXT("None");
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wardrobe") FString Bottoms = TEXT("None");
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wardrobe") FString Footwear = TEXT("None");
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wardrobe") FString Headwear = TEXT("None");

	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wardrobe", meta = (ClampMin = "0", ClampMax = "1")) float Dirt = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wardrobe", meta = (ClampMin = "0", ClampMax = "1")) float Blood = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wardrobe", meta = (ClampMin = "0", ClampMax = "1")) float TearMaskStrength = 0.f;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wardrobe") FLinearColor FabricTint = FLinearColor(0.5f, 0.5f, 0.5f, 1.f);
	/** The other slots' dyes (P006): FabricTint is the InnerTop's. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wardrobe") FLinearColor TintOuterLayer = FLinearColor(0.62f, 0.60f, 0.56f, 1.f);
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wardrobe") FLinearColor TintBottoms = FLinearColor(0.06f, 0.06f, 0.065f, 1.f);
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wardrobe") FLinearColor TintFootwear = FLinearColor(0.045f, 0.036f, 0.03f, 1.f);
	/** 0 slim, 0.5 the MetaHuman's own body, 1 heavy: the garments follow it (P258). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wardrobe", meta = (ClampMin = "0", ClampMax = "1")) float BodyBuild = 0.5f;
	/** 0 the MetaHuman's own shoulders and chest, 1 broad ones: added to BodyBuild (P258). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wardrobe", meta = (ClampMin = "0", ClampMax = "1")) float BodyBroad = 0.f;

	/** Dismemberment cut zones: a cut limb takes its sleeve or trouser leg with it. */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wardrobe") bool CutHead = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wardrobe") bool CutArmL = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wardrobe") bool CutArmR = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wardrobe") bool CutLegL = false;
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wardrobe") bool CutLegR = false;
};

DECLARE_DYNAMIC_MULTICAST_DELEGATE_OneParam(FMutableWardrobeUpdated, bool, bSucceeded);
DECLARE_MULTICAST_DELEGATE_OneParam(FMutableWardrobeUpdatedNative, bool);

/**
 * Put on an actor with a MetaHuman body (or any USkeletalMeshComponent): it makes the instance of `Object`, applies the
 * Look and shows the merged mesh on `Target`. One component per survivor.
 */
UCLASS(ClassGroup = (MakeAlive), meta = (BlueprintSpawnableComponent))
class MAKEALIVE_API UMutableWardrobeComponent : public UActorComponent
{
	GENERATED_BODY()

public:
	/** The CO_Survivor_* asset to wear (CO_Survivor_Pilot_F or _M). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wardrobe") TSoftObjectPtr<UCustomizableObject> Object;
	/** The Component Name of the CO's skeletal mesh component ("Body"). */
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wardrobe") FName MeshComponentName = TEXT("Body");
	UPROPERTY(EditAnywhere, BlueprintReadWrite, Category = "Wardrobe") FMutableWardrobeLook Look;
	/** Where the merged mesh goes; empty = the first USkeletalMeshComponent of the owner. */
	UPROPERTY(BlueprintReadWrite, Category = "Wardrobe") TObjectPtr<USkeletalMeshComponent> Target;
	UPROPERTY(BlueprintAssignable, Category = "Wardrobe") FMutableWardrobeUpdated OnUpdated;
	/** The same, for C++ (P006: the dice stage plays its idle again once the merged mesh is on the body). */
	FMutableWardrobeUpdatedNative OnUpdatedNative;

	UPROPERTY(Transient, BlueprintReadOnly, Category = "Wardrobe") TObjectPtr<UCustomizableObjectInstance> Instance;
	UPROPERTY(Transient) TObjectPtr<UCustomizableObjectInstanceUsage> Usage;
	/** What Target wore before Build, for Release. */
	UPROPERTY(Transient) TObjectPtr<USkeletalMesh> OriginalMesh;

	/** Makes the instance and attaches it to Target. False when the CO is missing or not compiled. */
	UFUNCTION(BlueprintCallable, Category = "Wardrobe") bool Build(UCustomizableObject* InObject = nullptr, USkeletalMeshComponent* InTarget = nullptr);
	/** Copies Look into the instance's parameters (by name) and starts the asynchronous update. */
	UFUNCTION(BlueprintCallable, Category = "Wardrobe") void Apply(const FMutableWardrobeLook& InLook);
	UFUNCTION(BlueprintCallable, Category = "Wardrobe") void Refresh();
	/** P006 (MA.Clothes 1 or 2 again): lets go of the instance and puts the body's own mesh back, with its leader pose. */
	UFUNCTION(BlueprintCallable, Category = "Wardrobe") void Release();
	UFUNCTION(BlueprintPure, Category = "Wardrobe") bool IsBuilt() const { return Instance != nullptr && Usage != nullptr; }

	UFUNCTION(BlueprintCallable, Category = "Wardrobe") void SetOption(const FString& Parameter, const FString& Option);
	UFUNCTION(BlueprintCallable, Category = "Wardrobe") void SetAmount(const FString& Parameter, float Value);
	UFUNCTION(BlueprintCallable, Category = "Wardrobe") void SetSwitch(const FString& Parameter, bool bValue);
	UFUNCTION(BlueprintCallable, Category = "Wardrobe") void SetTint(const FString& Parameter, FLinearColor Value);

	/** Seconds the last update took (instance parameters set to mesh on the component). */
	UFUNCTION(BlueprintPure, Category = "Wardrobe") float LastUpdateSeconds() const { return LastUpdateSec; }
	UFUNCTION(BlueprintPure, Category = "Wardrobe") bool IsUpdating() const { return bUpdating; }
	/** True once an update has put the dressed mesh on the body (until then the body shows its own, undressed mesh). */
	UFUNCTION(BlueprintPure, Category = "Wardrobe") bool HasMesh() const { return bHasMesh; }

private:
	UFUNCTION() void Updated(const FUpdateContext& Result);
	double UpdateStarted = 0.0;
	float LastUpdateSec = 0.f;
	bool bUpdating = false;
	bool bHasMesh = false;
};

/**
 * Editor-only calls on a Customizable Object's graph, for build_pilot.py. The node classes of Mutable's graph are private to
 * the plugin, so nodes are made by class name and set by property name, pins are found by name.
 */
UCLASS()
class MAKEALIVE_API UMutableGraphLib : public UBlueprintFunctionLibrary
{
	GENERATED_BODY()

public:
	/** Makes a node of the class (e.g. "CONodeComponentSkeletalMesh") in the CO's graph. Null when the class is unknown. */
	UFUNCTION(BlueprintCallable, Category = "MutableGraph") static UEdGraphNode* AddNode(UCustomizableObject* CO, const FString& ClassName, int32 X, int32 Y);
	/** Every node already in the graph (the CO starts with its base Object node). */
	UFUNCTION(BlueprintCallable, Category = "MutableGraph") static TArray<UEdGraphNode*> GetNodes(UCustomizableObject* CO);
	UFUNCTION(BlueprintCallable, Category = "MutableGraph") static void RemoveNode(UCustomizableObject* CO, UEdGraphNode* Node);
	/** ImportText on the named property (object references as "/Game/Path/Asset.Asset"). Empty string on success, else the reason. */
	UFUNCTION(BlueprintCallable, Category = "MutableGraph") static FString SetProperty(UObject* Node, const FString& Property, const FString& Value);
	/** Sets a property on the pin data of every pin whose name starts with PinName (e.g. UVLayoutMode on a section's image pins). Returns the count. */
	/** Sets a property on every UV layout object owned by Node (e.g. PackingStrategy = Overlay so pass-through textures keep their UVs). Returns the count. */
	UFUNCTION(BlueprintCallable, Category = "MutableGraph") static FString SetLayoutProperty(UObject* Node, const FString& Property, const FString& Value);
	UFUNCTION(BlueprintCallable, Category = "MutableGraph") static FString SetPinDataProperty(UObject* Node, const FString& PinName, const FString& Property, const FString& Value);
	UFUNCTION(BlueprintCallable, Category = "MutableGraph") static FString GetProperty(UObject* Node, const FString& Property);
	/** "In|Out : category : name" for every pin: how a script finds the right pin name. */
	UFUNCTION(BlueprintCallable, Category = "MutableGraph") static TArray<FString> ListPins(UEdGraphNode* Node);
	/** Links an output pin of From to an input pin of To by pin names (a prefix of the name is enough when it is unique). Empty on success, else the reason. */
	UFUNCTION(BlueprintCallable, Category = "MutableGraph") static FString Connect(UEdGraphNode* From, const FString& OutputPin, UEdGraphNode* To, const FString& InputPin);
	/** Rebuilds the pins of a node after one of its properties changed (as the editor does). */
	UFUNCTION(BlueprintCallable, Category = "MutableGraph") static void Reconstruct(UEdGraphNode* Node);
	/** Adds a pin on a node that has an "add pin" button (component materials, LOD pins...). */
	UFUNCTION(BlueprintCallable, Category = "MutableGraph") static void AddPinFromUI(UEdGraphNode* Node);
	/** Compiles synchronously; the log lines of the compile are the report. True when the CO is compiled afterwards. */
	UFUNCTION(BlueprintCallable, Category = "MutableGraph") static bool CompileNow(UCustomizableObject* CO, bool bFullOptimization = false);
	/** Names and kinds of the CO's parameters, "Name : Kind" lines. */
	UFUNCTION(BlueprintCallable, Category = "MutableGraph") static TArray<FString> ListParameters(UCustomizableObject* CO);
	/** The skeletal meshes of an instance's component, after an update. */
	UFUNCTION(BlueprintCallable, Category = "MutableGraph") static USkeletalMesh* InstanceMesh(UCustomizableObjectInstance* Instance, FName ComponentName);
	/** Starts the instance's update (async: Mutable builds on its own threads; the script polls UpdateStatus on later ticks). */
	UFUNCTION(BlueprintCallable, Category = "MutableGraph") static void BeginUpdate(UCustomizableObjectInstance* Instance);
	/** True once the update BeginUpdate started has ended; Result is "Success", "Error"... and Seconds how long it took. */
	UFUNCTION(BlueprintCallable, Category = "MutableGraph") static bool UpdateStatus(UCustomizableObjectInstance* Instance, FString& Result, float& Seconds);
	/**
	 * P258: gives the mesh one morph target per name, on every LOD. Points are places on the body's skin (component cm) and Deltas
	 * how far each moves (Names.Num() blocks of Points.Num()); a vertex moves as the smooth average of the points round it, so a
	 * garment lying over the skin takes the body's new shape without folding. Saved in the mesh's own source data. Returns a report.
	 */
	UFUNCTION(BlueprintCallable, Category = "MutableGraph") static FString AddShapeMorphs(USkeletalMesh* Mesh, const TArray<FName>& Names, const TArray<FVector>& Points, const TArray<FVector>& Deltas);
	/** Triangles per LOD of a built skeletal mesh (what the GPU draws), and its section count per LOD in SectionCounts. */
	UFUNCTION(BlueprintCallable, Category = "MutableGraph") static TArray<int32> TriangleCounts(USkeletalMesh* Mesh);
};
