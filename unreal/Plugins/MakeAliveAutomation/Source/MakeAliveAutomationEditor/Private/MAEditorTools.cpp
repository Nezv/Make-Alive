#include "MAEditorTools.h"

#include "Commandlets/Commandlet.h"
#include "UObject/StrongObjectPtr.h"

int32 UMAEditorTools::RunGameCommandlet(const FString& Name, const FString& Params)
{
	UClass* Class = FindObject<UClass>(nullptr, *FString::Printf(TEXT("/Script/MakeAlive.%sCommandlet"), *Name));
	if (!Class || !Class->IsChildOf<UCommandlet>())
	{
		return -1;
	}
	TStrongObjectPtr<UCommandlet> Commandlet(NewObject<UCommandlet>(GetTransientPackage(), Class));
	return Commandlet->Main(Params);
}
