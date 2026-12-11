#include "MAInventoryComponent.h"

#include "GameFramework/Actor.h"
#include "Net/UnrealNetwork.h"

DEFINE_LOG_CATEGORY_STATIC(LogMAInventory, Log, All);

UMAInventoryComponent::UMAInventoryComponent()
{
	SetIsReplicatedByDefault(true);
}

void UMAInventoryComponent::GetLifetimeReplicatedProps(TArray<FLifetimeProperty>& OutLifetimeProps) const
{
	Super::GetLifetimeReplicatedProps(OutLifetimeProps);
	DOREPLIFETIME(UMAInventoryComponent, Items);
}

void UMAInventoryComponent::AddItem(FName ItemId, const FText& DisplayName, int32 Quantity)
{
	AActor* Owner = GetOwner();
	if (!Owner || !Owner->HasAuthority() || ItemId.IsNone() || Quantity <= 0)
	{
		return;
	}

	for (FMAInventoryItem& Existing : Items)
	{
		if (Existing.ItemId == ItemId)
		{
			Existing.Quantity += Quantity;
			if (Existing.DisplayName.IsEmpty() && !DisplayName.IsEmpty())
			{
				Existing.DisplayName = DisplayName;
			}
			UE_LOG(LogMAInventory, Display, TEXT("INVENTORY %s +%d %s (now %d)"), *Owner->GetName(), Quantity, *ItemId.ToString(), Existing.Quantity);
			OnInventoryUpdated.Broadcast();
			return;
		}
	}

	FMAInventoryItem& Added = Items.AddDefaulted_GetRef();
	Added.ItemId = ItemId;
	Added.DisplayName = DisplayName;
	Added.Quantity = Quantity;
	UE_LOG(LogMAInventory, Display, TEXT("INVENTORY %s +%d %s"), *Owner->GetName(), Quantity, *ItemId.ToString());
	OnInventoryUpdated.Broadcast();
}

void UMAInventoryComponent::OnRep_Items()
{
	OnInventoryUpdated.Broadcast();
}
