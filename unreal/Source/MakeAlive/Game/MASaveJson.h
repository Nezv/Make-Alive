// P119: the few things every part of a saved game writes and reads.
#pragma once

#include "CoreMinimal.h"
#include "Dom/JsonObject.h"

namespace MASaveJson
{
	inline void SetVector(FJsonObject& Out, const TCHAR* Name, const FVector& V)
	{
		Out.SetArrayField(Name, { MakeShared<FJsonValueNumber>(V.X), MakeShared<FJsonValueNumber>(V.Y), MakeShared<FJsonValueNumber>(V.Z) });
	}

	inline bool GetVector(const FJsonObject& In, const TCHAR* Name, FVector& Out)
	{
		const TArray<TSharedPtr<FJsonValue>>* Values = nullptr;
		if (!In.TryGetArrayField(Name, Values) || Values->Num() != 3)
		{
			return false;
		}
		Out = FVector((*Values)[0]->AsNumber(), (*Values)[1]->AsNumber(), (*Values)[2]->AsNumber());
		return true;
	}

	inline double Number(const FJsonObject& In, const TCHAR* Name, double Default = 0.0)
	{
		double Value = Default;
		In.TryGetNumberField(Name, Value);
		return Value;
	}

	inline bool Flag(const FJsonObject& In, const TCHAR* Name)
	{
		bool bValue = false;
		In.TryGetBoolField(Name, bValue);
		return bValue;
	}

	inline FString Text(const FJsonObject& In, const TCHAR* Name)
	{
		FString Value;
		In.TryGetStringField(Name, Value);
		return Value;
	}

	/** The objects of an array field (an empty list when there is none). */
	inline TArray<TSharedPtr<FJsonObject>> Objects(const FJsonObject& In, const TCHAR* Name)
	{
		TArray<TSharedPtr<FJsonObject>> Out;
		const TArray<TSharedPtr<FJsonValue>>* Values = nullptr;
		if (In.TryGetArrayField(Name, Values))
		{
			for (const TSharedPtr<FJsonValue>& Value : *Values)
			{
				const TSharedPtr<FJsonObject>* Object = nullptr;
				if (Value->TryGetObject(Object))
				{
					Out.Add(*Object);
				}
			}
		}
		return Out;
	}

	inline void SetObjects(FJsonObject& Out, const TCHAR* Name, const TArray<TSharedPtr<FJsonObject>>& Objects)
	{
		TArray<TSharedPtr<FJsonValue>> Values;
		for (const TSharedPtr<FJsonObject>& Object : Objects)
		{
			Values.Add(MakeShared<FJsonValueObject>(Object));
		}
		Out.SetArrayField(Name, Values);
	}

	/** A USTRUCT as Unreal's own text: a field added or removed later does not break an older save. */
	template <typename T>
	TSharedRef<FJsonValueString> Struct(const T& Value)
	{
		FString Out;
		T::StaticStruct()->ExportText(Out, &Value, nullptr, nullptr, PPF_None, nullptr);
		return MakeShared<FJsonValueString>(Out);
	}

	template <typename T>
	bool ReadStruct(const FString& Text, T& Out)
	{
		return T::StaticStruct()->ImportText(*Text, &Out, nullptr, PPF_None, GLog, T::StaticStruct()->GetName()) != nullptr;
	}

	template <typename T>
	void SetStructs(FJsonObject& Out, const TCHAR* Name, const TArray<T>& Items)
	{
		TArray<TSharedPtr<FJsonValue>> Values;
		for (const T& Item : Items)
		{
			Values.Add(Struct(Item));
		}
		Out.SetArrayField(Name, Values);
	}

	template <typename T>
	TArray<T> Structs(const FJsonObject& In, const TCHAR* Name)
	{
		TArray<T> Out;
		const TArray<TSharedPtr<FJsonValue>>* Values = nullptr;
		if (In.TryGetArrayField(Name, Values))
		{
			for (const TSharedPtr<FJsonValue>& Value : *Values)
			{
				T Item;
				if (ReadStruct(Value->AsString(), Item))
				{
					Out.Add(Item);
				}
			}
		}
		return Out;
	}
}
