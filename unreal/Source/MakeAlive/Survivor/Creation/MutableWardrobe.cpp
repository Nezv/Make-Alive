#include "Survivor/Creation/MutableWardrobe.h"

#include "Components/SkeletalMeshComponent.h"
#include "GameFramework/Actor.h"
#include "Engine/SkeletalMesh.h"
#include "Rendering/SkeletalMeshRenderData.h"
#include "Rendering/SkeletalMeshLODRenderData.h"
#include "MuCO/CustomizableObject.h"
#include "MuCO/CustomizableObjectInstance.h"
#include "MuCO/CustomizableObjectInstanceUsage.h"
#include "MuCO/CustomizableObjectSystem.h"
#include "MuCO/CustomizableObjectParameterTypeDefinitions.h"


#if WITH_EDITOR
#include "EdGraph/EdGraph.h"
#include "EdGraph/EdGraphNode.h"
#include "EdGraph/EdGraphPin.h"
#include "EdGraph/EdGraphSchema.h"
#include "UObject/UnrealType.h"
#include "MuCOE/CustomizableObjectEditorFunctionLibrary.h"
#include "MuCOE/Nodes/CustomizableObjectNode.h"
#include "Async/ParallelFor.h"
#include "MeshDescription.h"
#include "SkeletalMeshAttributes.h"
#endif

DEFINE_LOG_CATEGORY_STATIC(LogMutableWardrobe, Log, All);

TArray<int32> UMutableGraphLib::TriangleCounts(USkeletalMesh* Mesh)
{
	TArray<int32> Out;
	if (const FSkeletalMeshRenderData* Render = Mesh ? Mesh->GetResourceForRendering() : nullptr)
	{
		for (const FSkeletalMeshLODRenderData& Lod : Render->LODRenderData)
		{
			Out.Add(Lod.GetTotalFaces());
		}
	}
	return Out;
}

// ---- runtime -------------------------------------------------------------------------------------------------------

bool UMutableWardrobeComponent::Build(UCustomizableObject* InObject, USkeletalMeshComponent* InTarget)
{
	UCustomizableObject* CO = InObject ? InObject : Object.LoadSynchronous();
	if (!CO)
	{
		UE_LOG(LogMutableWardrobe, Warning, TEXT("Wardrobe: no Customizable Object set"));
		return false;
	}
	if (!CO->IsCompiled())
	{
		UE_LOG(LogMutableWardrobe, Warning, TEXT("Wardrobe: %s is not compiled"), *CO->GetName());
		return false;
	}
	Target = InTarget ? InTarget : (Target ? Target.Get() : (GetOwner() ? GetOwner()->FindComponentByClass<USkeletalMeshComponent>() : nullptr));
	if (!Target)
	{
		UE_LOG(LogMutableWardrobe, Warning, TEXT("Wardrobe: %s has no skeletal mesh component"), GetOwner() ? *GetOwner()->GetName() : TEXT("?"));
		return false;
	}
	if (Instance && Usage && Usage->GetAttachParent() == Target) // already built on this body: the same instance goes on
	{
		return true;
	}
	Release();
	OriginalMesh = Target->GetSkeletalMeshAsset();
	Instance = CO->CreateInstance();
	Usage = NewObject<UCustomizableObjectInstanceUsage>(this);
	Usage->SetCustomizableObjectInstance(Instance);
	Usage->SetComponentName(MeshComponentName);
	Usage->AttachTo(Target);
	// Since Unreal 5.9 Mutable no longer gives the merged mesh the body's post-process animation, which moves MetaHuman's corrective
	// joints: without them the shoulders fold in and the skin comes through the shirt.
	const USkeletalMesh* Reference = CO->GetSkeletalMeshComponentReferenceSkeletalMesh(MeshComponentName);
	const TSubclassOf<UAnimInstance> PostProcess = Reference ? Reference->GetPostProcessAnimBlueprint() : nullptr;
	if (!PostProcess)
	{
		UE_LOG(LogMutableWardrobe, Error, TEXT("Wardrobe: %s has no reference mesh with a post-process animation for %s: its joints will crease"), *CO->GetName(), *MeshComponentName.ToString());
	}
	Target->SetOverridePostProcessAnimBP(PostProcess);
	return true;
}

void UMutableWardrobeComponent::Apply(const FMutableWardrobeLook& InLook)
{
	Look = InLook;
	if (!Instance)
	{
		return;
	}
	namespace N = MutableWardrobeNames;
	auto Slot = [this](const TCHAR* Name, const FString& Option) { if (Instance->GetCustomizableObject()->ContainsParameter(Name)) Instance->SetEnumParameterSelectedOption(Name, Option); };
	auto Amount = [this](const TCHAR* Name, float V) { if (Instance->GetCustomizableObject()->ContainsParameter(Name)) Instance->SetFloatParameterSelectedOption(Name, V); };
	// a cut is a one-or-none group: "On" or "None"
	auto Flag = [this](const TCHAR* Name, bool V) { if (Instance->GetCustomizableObject()->ContainsParameter(Name)) Instance->SetEnumParameterSelectedOption(Name, V ? TEXT("On") : TEXT("None")); };
	Slot(N::InnerTop, Look.InnerTop);
	Slot(N::OuterLayer, Look.OuterLayer);
	Slot(N::Bottoms, Look.Bottoms);
	Slot(N::Footwear, Look.Footwear);
	Slot(N::Headwear, Look.Headwear);
	Amount(N::Dirt, Look.Dirt);
	Amount(N::Blood, Look.Blood);
	Amount(N::Tear, Look.TearMaskStrength);
	Amount(N::BodySlim, FMath::Clamp(1.f - 2.f * Look.BodyBuild, 0.f, 1.f));
	Amount(N::BodyHeavy, FMath::Clamp(2.f * Look.BodyBuild - 1.f, 0.f, 1.f));
	Amount(N::BodyBroad, Look.BodyBroad);
	if (Instance->GetCustomizableObject()->ContainsParameter(N::Tint))
	{
		Instance->SetColorParameterSelectedOption(N::Tint, Look.FabricTint);
	}
	auto Tint = [this](const TCHAR* Name, const FLinearColor& V) { if (Instance->GetCustomizableObject()->ContainsParameter(Name)) Instance->SetColorParameterSelectedOption(Name, V); };
	Tint(TEXT("TintOuterLayer"), Look.TintOuterLayer);
	Tint(TEXT("TintBottoms"), Look.TintBottoms);
	Tint(TEXT("TintFootwear"), Look.TintFootwear);
	Flag(TEXT("Cut_Head"), Look.CutHead);
	Flag(TEXT("Cut_ArmL"), Look.CutArmL);
	Flag(TEXT("Cut_ArmR"), Look.CutArmR);
	Flag(TEXT("Cut_LegL"), Look.CutLegL);
	Flag(TEXT("Cut_LegR"), Look.CutLegR);
	Refresh();
}

void UMutableWardrobeComponent::Refresh()
{
	if (!Instance)
	{
		return;
	}
	bUpdating = true;
	UpdateStarted = FPlatformTime::Seconds();
	FInstanceUpdateDelegate Done;
	Done.BindUFunction(this, TEXT("Updated"));
	Instance->UpdateSkeletalMeshAsyncResult(Done, true, true);
}

void UMutableWardrobeComponent::Updated(const FUpdateContext& Result)
{
	bUpdating = false;
	LastUpdateSec = float(FPlatformTime::Seconds() - UpdateStarted);
	const bool bOk = Result.UpdateResult == EUpdateResult::Success || Result.UpdateResult == EUpdateResult::Warning;
	bHasMesh = bHasMesh || bOk;
	UE_LOG(LogMutableWardrobe, Display, TEXT("Wardrobe: %s outer %s updated in %.1f s, result %d"), GetOwner() ? *GetOwner()->GetName() : TEXT("?"),
		*Look.OuterLayer, LastUpdateSec, int32(Result.UpdateResult)); // P258: how long each look takes, and whether it failed
	// The merged mesh is a new skeletal mesh: the body's leader (a walking pawn) and the parts that follow the body must bind to it again.
	if (bOk && Target)
	{
		if (USkinnedMeshComponent* Leader = Target->LeaderPoseComponent.Get())
		{
			Target->SetLeaderPoseComponent(Leader, true);
		}
		if (AActor* Owner = GetOwner())
		{
			TInlineComponentArray<USkeletalMeshComponent*> Parts(Owner);
			for (USkeletalMeshComponent* Part : Parts)
			{
				if (Part != Target && Part->LeaderPoseComponent.Get() == Target)
				{
					Part->SetLeaderPoseComponent(Target, true);
				}
			}
		}
	}
	OnUpdated.Broadcast(bOk);
	OnUpdatedNative.Broadcast(bOk);
}

void UMutableWardrobeComponent::Release()
{
	if (Usage)
	{
		Usage->AttachTo(nullptr);
		Usage->SetCustomizableObjectInstance(nullptr);
	}
	Usage = nullptr;
	Instance = nullptr;
	bUpdating = false;
	bHasMesh = false;
	if (Target && OriginalMesh)
	{
		Target->SetOverridePostProcessAnimBP(nullptr, false);
		USkinnedMeshComponent* Leader = Target->LeaderPoseComponent.Get();
		Target->SetSkeletalMesh(OriginalMesh);
		if (Leader)
		{
			Target->SetLeaderPoseComponent(Leader, true);
		}
		if (AActor* Owner = GetOwner())
		{
			TInlineComponentArray<USkeletalMeshComponent*> Parts(Owner);
			for (USkeletalMeshComponent* Part : Parts)
			{
				if (Part != Target && Part->LeaderPoseComponent.Get() == Target)
				{
					Part->SetLeaderPoseComponent(Target, true);
				}
			}
		}
	}
	OriginalMesh = nullptr;
}

void UMutableWardrobeComponent::SetOption(const FString& Parameter, const FString& Option) { if (Instance) Instance->SetEnumParameterSelectedOption(Parameter, Option); }
void UMutableWardrobeComponent::SetAmount(const FString& Parameter, float Value) { if (Instance) Instance->SetFloatParameterSelectedOption(Parameter, Value); }
void UMutableWardrobeComponent::SetSwitch(const FString& Parameter, bool bValue) { if (Instance) Instance->SetEnumParameterSelectedOption(Parameter, bValue ? TEXT("On") : TEXT("None")); }
void UMutableWardrobeComponent::SetTint(const FString& Parameter, FLinearColor Value) { if (Instance) Instance->SetColorParameterSelectedOption(Parameter, Value); }

// ---- editor: the graph --------------------------------------------------------------------------------------------

#if WITH_EDITOR

namespace
{
	// Source is private in UCustomizableObject: read the UPROPERTY by reflection.
	UEdGraph* GraphOf(UCustomizableObject* CO)
	{
		FObjectProperty* Prop = CO ? FindFProperty<FObjectProperty>(UCustomizableObject::StaticClass(), TEXT("Source")) : nullptr;
		return Prop ? Cast<UEdGraph>(Prop->GetObjectPropertyValue_InContainer(CO)) : nullptr;
	}

	UClass* FindNodeClass(const FString& ClassName)
	{
		// Mutable's node classes live in the editor module, under their C++ names without the U.
		UClass* Found = FindFirstObject<UClass>(*ClassName, EFindFirstObjectOptions::NativeFirst);
		if (!Found)
		{
			Found = FindFirstObject<UClass>(*(TEXT("U") + ClassName), EFindFirstObjectOptions::NativeFirst);
		}
		return (Found && Found->IsChildOf(UEdGraphNode::StaticClass())) ? Found : nullptr;
	}

	UEdGraphPin* FindPinByName(UEdGraphNode* Node, const FString& Name, EEdGraphPinDirection Direction, FString& Why)
	{
		UEdGraphPin* Exact = nullptr;
		TArray<UEdGraphPin*> Starts;
		for (UEdGraphPin* Pin : Node->Pins)
		{
			if (!Pin || Pin->Direction != Direction || Pin->bOrphanedPin)
			{
				continue;
			}
			const FString Own = Pin->PinName.ToString();
			if (Own.Equals(Name, ESearchCase::IgnoreCase))
			{
				Exact = Pin;
				break;
			}
			if (Own.StartsWith(Name, ESearchCase::IgnoreCase))
			{
				Starts.Add(Pin);
			}
		}
		if (Exact)
		{
			return Exact;
		}
		if (Starts.Num() == 1)
		{
			return Starts[0];
		}
		Why = Starts.Num() ? FString::Printf(TEXT("pin '%s' is ambiguous on %s (%d)"), *Name, *Node->GetName(), Starts.Num()) : FString::Printf(TEXT("no pin '%s' on %s"), *Name, *Node->GetName());
		return nullptr;
	}
}

UEdGraphNode* UMutableGraphLib::AddNode(UCustomizableObject* CO, const FString& ClassName, int32 X, int32 Y)
{
	UEdGraph* Graph = GraphOf(CO);
	UClass* Class = FindNodeClass(ClassName);
	if (!Graph || !Class)
	{
		UE_LOG(LogMutableWardrobe, Warning, TEXT("AddNode: %s (%s)"), !Graph ? TEXT("CO has no graph") : TEXT("unknown class"), *ClassName);
		return nullptr;
	}
	// The editor's own sequence (FCustomizableObjectSchemaAction_NewNode::CreateNode).
	UEdGraphNode* Node = NewObject<UEdGraphNode>(Graph, Class, NAME_None, RF_Transactional);
	Graph->AddNode(Node, true);
	Node->CreateNewGuid();
	Node->PostPlacedNewNode();
	if (UCustomizableObjectNode* Typed = Cast<UCustomizableObjectNode>(Node))
	{
		Typed->BeginConstruct();
		Typed->PostBackwardsCompatibleFixup();
	}
	Node->ReconstructNode();
	Node->NodePosX = X;
	Node->NodePosY = Y;
	return Node;
}

TArray<UEdGraphNode*> UMutableGraphLib::GetNodes(UCustomizableObject* CO)
{
	TArray<UEdGraphNode*> Out;
	if (UEdGraph* Graph = GraphOf(CO))
	{
		for (UEdGraphNode* Node : Graph->Nodes)
		{
			Out.Add(Node);
		}
	}
	return Out;
}

void UMutableGraphLib::RemoveNode(UCustomizableObject* CO, UEdGraphNode* Node)
{
	if (UEdGraph* Graph = GraphOf(CO))
	{
		if (Node)
		{
			Node->BreakAllNodeLinks();
			Graph->RemoveNode(Node);
		}
	}
}

FString UMutableGraphLib::SetProperty(UObject* Node, const FString& Property, const FString& Value)
{
	if (!Node)
	{
		return TEXT("no node");
	}
	FProperty* Prop = Node->GetClass()->FindPropertyByName(*Property);
	if (!Prop)
	{
		return FString::Printf(TEXT("%s has no property %s"), *Node->GetClass()->GetName(), *Property);
	}
	void* Address = Prop->ContainerPtrToValuePtr<void>(Node);
	const TCHAR* End = Prop->ImportText_Direct(*Value, Address, Node, PPF_None);
	Node->MarkPackageDirty();
	return End ? FString() : FString::Printf(TEXT("could not read '%s' as %s"), *Value, *Prop->GetCPPType());
}

FString UMutableGraphLib::SetLayoutProperty(UObject* Node, const FString& Property, const FString& Value)
{
	if (!Node)
	{
		return TEXT("no node");
	}
	TArray<UObject*> Inner;
	GetObjectsWithOuter(Node, Inner, EGetObjectsFlags::IncludeNestedObjects);
	int32 Done = 0;
	for (UObject* Obj : Inner)
	{
		if (!Obj || !Obj->GetClass()->GetName().Contains(TEXT("CustomizableObjectLayout")))
		{
			continue;
		}
		FProperty* Prop = Obj->GetClass()->FindPropertyByName(*Property);
		if (Prop && Prop->ImportText_Direct(*Value, Prop->ContainerPtrToValuePtr<void>(Obj), Obj, PPF_None))
		{
			Obj->MarkPackageDirty();
			++Done;
		}
	}
	return FString::Printf(TEXT("%d"), Done);
}

FString UMutableGraphLib::SetPinDataProperty(UObject* Node, const FString& PinName, const FString& Property, const FString& Value)
{
	UCustomizableObjectNode* CoNode = Cast<UCustomizableObjectNode>(Node);
	if (!CoNode)
	{
		return TEXT("not a customizable object node");
	}
	int32 Done = 0;
	for (UEdGraphPin* Pin : CoNode->Pins)
	{
		if (!Pin || !Pin->PinName.ToString().StartsWith(PinName))
		{
			continue;
		}
		UObject* Data = CoNode->GetPinData(*Pin);
		FProperty* Prop = Data ? Data->GetClass()->FindPropertyByName(*Property) : nullptr;
		if (!Prop)
		{
			continue;
		}
		if (!Prop->ImportText_Direct(*Value, Prop->ContainerPtrToValuePtr<void>(Data), Data, PPF_None))
		{
			return FString::Printf(TEXT("could not read '%s' as %s"), *Value, *Prop->GetCPPType());
		}
		Data->MarkPackageDirty();
		++Done;
	}
	return FString::Printf(TEXT("%d"), Done);
}

FString UMutableGraphLib::GetProperty(UObject* Node, const FString& Property)
{
	FProperty* Prop = Node ? Node->GetClass()->FindPropertyByName(*Property) : nullptr;
	if (!Prop)
	{
		return FString();
	}
	FString Out;
	Prop->ExportTextItem_Direct(Out, Prop->ContainerPtrToValuePtr<void>(Node), nullptr, Node, PPF_None);
	return Out;
}

TArray<FString> UMutableGraphLib::ListPins(UEdGraphNode* Node)
{
	TArray<FString> Out;
	if (Node)
	{
		for (UEdGraphPin* Pin : Node->Pins)
		{
			if (Pin)
			{
				Out.Add(FString::Printf(TEXT("%s : %s : %s%s"), Pin->Direction == EGPD_Input ? TEXT("In") : TEXT("Out"), *Pin->PinType.PinCategory.ToString(), *Pin->PinName.ToString(), Pin->bOrphanedPin ? TEXT(" (orphan)") : TEXT("")));
			}
		}
	}
	return Out;
}

FString UMutableGraphLib::Connect(UEdGraphNode* From, const FString& OutputPin, UEdGraphNode* To, const FString& InputPin)
{
	if (!From || !To)
	{
		return TEXT("no node");
	}
	FString Why;
	UEdGraphPin* A = FindPinByName(From, OutputPin, EGPD_Output, Why);
	UEdGraphPin* B = A ? FindPinByName(To, InputPin, EGPD_Input, Why) : nullptr;
	if (!A || !B)
	{
		return Why;
	}
	const UEdGraphSchema* Schema = From->GetGraph()->GetSchema();
	const FPinConnectionResponse Response = Schema->CanCreateConnection(A, B);
	if (Response.Response == CONNECT_RESPONSE_DISALLOW)
	{
		return FString::Printf(TEXT("cannot link %s.%s -> %s.%s: %s"), *From->GetName(), *A->PinName.ToString(), *To->GetName(), *B->PinName.ToString(), *Response.Message.ToString());
	}
	Schema->TryCreateConnection(A, B);
	return FString();
}

void UMutableGraphLib::Reconstruct(UEdGraphNode* Node)
{
	if (Node)
	{
		Node->ReconstructNode();
	}
}

void UMutableGraphLib::AddPinFromUI(UEdGraphNode* Node)
{
	if (UCustomizableObjectNode* Typed = Cast<UCustomizableObjectNode>(Node))
	{
		Typed->AddPinFromUI();
	}
}

bool UMutableGraphLib::CompileNow(UCustomizableObject* CO, bool bFullOptimization)
{
	if (!CO)
	{
		return false;
	}
	const ECustomizableObjectCompilationState State = UCustomizableObjectEditorFunctionLibrary::CompileCustomizableObjectSynchronously(
		CO, bFullOptimization ? ECustomizableObjectOptimizationLevel::Maximum : ECustomizableObjectOptimizationLevel::None, ECustomizableObjectTextureCompression::Fast, false);
	return State == ECustomizableObjectCompilationState::Completed && CO->IsCompiled();
}

TArray<FString> UMutableGraphLib::ListParameters(UCustomizableObject* CO)
{
	TArray<FString> Out;
	if (CO)
	{
		for (int32 i = 0; i < CO->GetParameterCount(); ++i)
		{
			const FString& Name = CO->GetParameterName(i);
			Out.Add(FString::Printf(TEXT("%s : %s"), *Name, *StaticEnum<EMutableParameterType>()->GetNameStringByValue(int64(CO->GetParameterTypeByName(Name)))));
		}
	}
	return Out;
}

USkeletalMesh* UMutableGraphLib::InstanceMesh(UCustomizableObjectInstance* Instance, FName ComponentName)
{
	return Instance ? Instance->GetComponentMeshSkeletalMesh(ComponentName) : nullptr;
}

namespace
{
	struct FUpdateRun { double Started = 0; double Ended = 0; EUpdateResult Result = EUpdateResult::Success; bool bDone = false; };
	TMap<TWeakObjectPtr<UCustomizableObjectInstance>, TSharedPtr<FUpdateRun>> GRuns;
}

void UMutableGraphLib::BeginUpdate(UCustomizableObjectInstance* Instance)
{
	if (!Instance)
	{
		return;
	}
	TSharedPtr<FUpdateRun> Run = MakeShared<FUpdateRun>();
	Run->Started = FPlatformTime::Seconds();
	GRuns.Add(Instance, Run);
	Instance->UpdatedNativeDelegate.AddLambda([Run](UCustomizableObjectInstance*) { Run->Ended = FPlatformTime::Seconds(); Run->bDone = true; });
	Instance->UpdateSkeletalMeshAsync(true, true);
}

bool UMutableGraphLib::UpdateStatus(UCustomizableObjectInstance* Instance, FString& Result, float& Seconds)
{
	TSharedPtr<FUpdateRun>* Run = GRuns.Find(Instance);
	if (!Run)
	{
		Result = TEXT("not started");
		return true;
	}
	Seconds = float(((*Run)->bDone ? (*Run)->Ended : FPlatformTime::Seconds()) - (*Run)->Started);
	Result = (*Run)->bDone ? TEXT("Done") : TEXT("Updating");
	return (*Run)->bDone;
}

FString UMutableGraphLib::AddShapeMorphs(USkeletalMesh* Mesh, const TArray<FName>& Names, const TArray<FVector>& Points, const TArray<FVector>& Deltas)
{
	if (!Mesh || Names.IsEmpty() || Points.IsEmpty() || Deltas.Num() != Names.Num() * Points.Num())
	{
		return TEXT("ERROR: no mesh, or not one delta per name and point");
	}
	FString Report;
	Mesh->PreEditChange(nullptr);
	for (int32 LOD = 0; LOD < Mesh->GetLODNum(); ++LOD)
	{
		if (!Mesh->HasMeshDescription(LOD)) // made by reduction from an earlier LOD: the reduction carries the morphs along
		{
			Mesh->GetLODInfo(LOD)->ReductionSettings.bRemapMorphTargets = true;
			Report += FString::Printf(TEXT("LOD%d reduced; "), LOD);
			continue;
		}
		Mesh->ModifyMeshDescription(LOD);
		FMeshDescription* Description = Mesh->GetMeshDescription(LOD);
		FSkeletalMeshAttributes Attributes(*Description);
		for (const FName Old : Attributes.GetMorphTargetNames())
		{
			if (Names.Contains(Old))
			{
				Attributes.UnregisterMorphTargetAttribute(Old);
			}
		}
		const TVertexAttributesConstRef<FVector3f> Places = Attributes.GetVertexPositions();
		TArray<FVertexID> Vertices;
		for (const FVertexID Vertex : Description->Vertices().GetElementIDs())
		{
			Vertices.Add(Vertex);
		}
		TArray<FVector3f> Moves;
		Moves.SetNumZeroed(Vertices.Num() * Names.Num());
		ParallelFor(Vertices.Num(), [&](int32 V)
		{
			const FVector Place(Places[Vertices[V]]);
			double Nearest = TNumericLimits<double>::Max();
			for (const FVector& Point : Points)
			{
				Nearest = FMath::Min(Nearest, FVector::DistSquared(Place, Point));
			}
			const double Reach = FMath::Max(2.5, 0.4 * FMath::Sqrt(Nearest)); // cm: the field stays smooth where the cloth stands off
			TArray<FVector, TInlineAllocator<8>> Sum;
			Sum.Init(FVector::ZeroVector, Names.Num());
			double Total = 0.0;
			for (int32 P = 0; P < Points.Num(); ++P)
			{
				const double Far = (FVector::DistSquared(Place, Points[P]) - Nearest) / (2.0 * Reach * Reach);
				if (Far < 12.0)
				{
					const double Weight = FMath::Exp(-Far);
					Total += Weight;
					for (int32 N = 0; N < Names.Num(); ++N)
					{
						Sum[N] += Weight * Deltas[N * Points.Num() + P];
					}
				}
			}
			for (int32 N = 0; N < Names.Num(); ++N)
			{
				Moves[V * Names.Num() + N] = FVector3f(Sum[N] / Total);
			}
		});
		Report += FString::Printf(TEXT("LOD%d %d vertices, most cm"), LOD, Vertices.Num());
		for (int32 N = 0; N < Names.Num(); ++N)
		{
			Attributes.RegisterMorphTargetAttribute(Names[N], false);
			TVertexAttributesRef<FVector3f> Morph = Attributes.GetVertexMorphPositionDelta(Names[N]);
			float Most = 0.f;
			for (int32 V = 0; V < Vertices.Num(); ++V)
			{
				Morph[Vertices[V]] = Moves[V * Names.Num() + N];
				Most = FMath::Max(Most, Moves[V * Names.Num() + N].Size());
			}
			Report += FString::Printf(TEXT(" %.1f"), Most);
		}
		Report += TEXT("; ");
		Mesh->CommitMeshDescription(LOD);
	}
	Mesh->PostEditChange();
	Mesh->MarkPackageDirty();
	return Report + FString::Printf(TEXT("%d morph targets on the mesh"), Mesh->GetMorphTargets().Num());
}

#else

FString UMutableGraphLib::AddShapeMorphs(USkeletalMesh*, const TArray<FName>&, const TArray<FVector>&, const TArray<FVector>&) { return TEXT("editor only"); }
UEdGraphNode* UMutableGraphLib::AddNode(UCustomizableObject*, const FString&, int32, int32) { return nullptr; }
TArray<UEdGraphNode*> UMutableGraphLib::GetNodes(UCustomizableObject*) { return {}; }
void UMutableGraphLib::RemoveNode(UCustomizableObject*, UEdGraphNode*) {}
FString UMutableGraphLib::SetProperty(UObject*, const FString&, const FString&) { return TEXT("editor only"); }
FString UMutableGraphLib::SetPinDataProperty(UObject*, const FString&, const FString&, const FString&) { return TEXT("editor only"); }
FString UMutableGraphLib::SetLayoutProperty(UObject*, const FString&, const FString&) { return TEXT("editor only"); }
FString UMutableGraphLib::GetProperty(UObject*, const FString&) { return FString(); }
TArray<FString> UMutableGraphLib::ListPins(UEdGraphNode*) { return {}; }
FString UMutableGraphLib::Connect(UEdGraphNode*, const FString&, UEdGraphNode*, const FString&) { return TEXT("editor only"); }
void UMutableGraphLib::Reconstruct(UEdGraphNode*) {}
void UMutableGraphLib::AddPinFromUI(UEdGraphNode*) {}
bool UMutableGraphLib::CompileNow(UCustomizableObject*, bool) { return false; }
TArray<FString> UMutableGraphLib::ListParameters(UCustomizableObject*) { return {}; }
USkeletalMesh* UMutableGraphLib::InstanceMesh(UCustomizableObjectInstance*, FName) { return nullptr; }
void UMutableGraphLib::BeginUpdate(UCustomizableObjectInstance*) {}
bool UMutableGraphLib::UpdateStatus(UCustomizableObjectInstance*, FString& Result, float&) { Result = TEXT("editor only"); return true; }

#endif
