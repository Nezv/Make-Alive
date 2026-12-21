// Minimal stand-ins for the Unreal types used by MAVehicleWeathering.cpp, so the real file can be compiled and its
// pure selection logic exercised with MSVC outside the engine. NOT engine code, NOT included by the game build.
#pragma once
#include <cstdint>
#include <cstdio>
#include <cstdarg>
#include <cstring>
#include <cmath>
#include <string>
#include <vector>
#include <map>
#include <algorithm>

typedef std::uint8_t uint8;
typedef std::int32_t int32;
typedef std::uint32_t uint32;
typedef wchar_t TCHAR;
#define TEXT(x) L##x
#define MAKEALIVE_API
#define INDEX_NONE (-1)
#define LOAD_Quiet 1
#define LOAD_NoWarn 2

class FString
{
public:
	std::wstring S;
	FString() {}
	FString(const TCHAR* In) : S(In ? In : L"") {}
	FString(const std::wstring& In) : S(In) {}
	const TCHAR* operator*() const { return S.c_str(); }
	FString operator+(const FString& O) const { return FString(S + O.S); }
	FString operator+(const TCHAR* O) const { return FString(S + O); }
	bool operator==(const FString& O) const { return S == O.S; }
	bool operator==(const TCHAR* O) const { return S == O; }
	bool operator!=(const FString& O) const { return S != O.S; }
	bool FindLastChar(TCHAR C, int32& OutIndex) const
	{
		const size_t Pos = S.find_last_of(C);
		if (Pos == std::wstring::npos) { OutIndex = INDEX_NONE; return false; }
		OutIndex = (int32)Pos;
		return true;
	}
	FString Left(int32 N) const { return FString(S.substr(0, (size_t)N)); }
	FString Mid(int32 Start) const { return FString(S.substr((size_t)Start)); }
	bool StartsWith(const TCHAR* P) const { return S.rfind(P, 0) == 0; }
	bool EndsWith(const TCHAR* P) const
	{
		const size_t N = std::wcslen(P);
		return S.size() >= N && S.compare(S.size() - N, N, P) == 0;
	}
	FString ToLower() const
	{
		std::wstring Out = S;
		for (wchar_t& Ch : Out) { if (Ch >= L'A' && Ch <= L'Z') { Ch = (wchar_t)(Ch - L'A' + L'a'); } }
		return FString(Out);
	}
	static FString Printf(const TCHAR* Fmt, ...)
	{
		wchar_t Buf[1024];
		va_list Args;
		va_start(Args, Fmt);
		_vsnwprintf_s(Buf, _countof(Buf), _TRUNCATE, Fmt, Args);
		va_end(Args);
		return FString(Buf);
	}
};

class FName
{
public:
	FString S;
	FName() {}
	FName(const TCHAR* In) : S(In) {}
	FName(const FString& In) : S(In) {}
	FString ToString() const { return S; }
	bool operator==(const FName& O) const { return S == O.S; }
	bool operator<(const FName& O) const { return S.S < O.S.S; }
};

template<class T>
struct TArray : public std::vector<T>
{
	int32 Num() const { return (int32)this->size(); }
	void Add(const T& V) { this->push_back(V); }
	void AddUnique(const T& V) { if (std::find(this->begin(), this->end(), V) == this->end()) { this->push_back(V); } }
};

template<class K, class V>
struct TMap : public std::map<K, V>
{
	typename std::map<K, V>::mapped_type* Find(const K& Key)
	{
		auto It = this->find(Key);
		return It == this->end() ? nullptr : &It->second;
	}
	void Add(const K& Key, const V& Val) { (*this)[Key] = Val; }
};

struct FVector
{
	double X = 0.0, Y = 0.0, Z = 0.0;
	FVector() {}
	FVector(double InX, double InY, double InZ) : X(InX), Y(InY), Z(InZ) {}
	FVector operator+(const FVector& O) const { return FVector(X + O.X, Y + O.Y, Z + O.Z); }
	FVector operator-(const FVector& O) const { return FVector(X - O.X, Y - O.Y, Z - O.Z); }
	FVector operator-() const { return FVector(-X, -Y, -Z); }
	FVector operator*(double S) const { return FVector(X * S, Y * S, Z * S); }
	FVector operator/(double S) const { return FVector(X / S, Y / S, Z / S); }
	static const FVector UpVector;
	static const FVector YAxisVector;
	static const FVector XAxisVector;
};
inline const FVector FVector::UpVector(0.0, 0.0, 1.0);
inline const FVector FVector::YAxisVector(0.0, 1.0, 0.0);
inline const FVector FVector::XAxisVector(1.0, 0.0, 0.0);

struct FQuat
{
	double W = 1.0, X = 0.0, Y = 0.0, Z = 0.0;
	FQuat() {}
	FQuat(double InW, double InX, double InY, double InZ) : W(InW), X(InX), Y(InY), Z(InZ) {}
	FQuat(const FVector& Axis, double AngleRad)
	{
		const double S = std::sin(AngleRad * 0.5), C = std::cos(AngleRad * 0.5);
		X = Axis.X * S; Y = Axis.Y * S; Z = Axis.Z * S; W = C;
	}
	FQuat operator*(const FQuat& O) const
	{
		FQuat R;
		R.W = W * O.W - X * O.X - Y * O.Y - Z * O.Z;
		R.X = W * O.X + X * O.W + Y * O.Z - Z * O.Y;
		R.Y = W * O.Y - X * O.Z + Y * O.W + Z * O.X;
		R.Z = W * O.Z + X * O.Y - Y * O.X + Z * O.W;
		return R;
	}
	FVector RotateVector(const FVector& V) const
	{
		// q * (0,V) * q^-1
		const FQuat P(0.0, V.X, V.Y, V.Z);
		const FQuat Qc(W, -X, -Y, -Z);
		const FQuat R = (*this) * P * Qc;
		return FVector(R.X, R.Y, R.Z);
	}
	static const FQuat Identity;
};
inline const FQuat FQuat::Identity;

struct FTransform
{
	FQuat Rot;
	FVector Loc;
	FVector Scale = FVector(1.0, 1.0, 1.0);
	FTransform() {}
	FTransform(const FQuat& InRot, const FVector& InLoc, const FVector& InScale = FVector(1.0, 1.0, 1.0)) : Rot(InRot), Loc(InLoc), Scale(InScale) {}
	FQuat GetRotation() const { return Rot; }
	FVector GetLocation() const { return Loc; }
	FVector TransformPosition(const FVector& V) const { return Loc + Rot.RotateVector(FVector(V.X * Scale.X, V.Y * Scale.Y, V.Z * Scale.Z)); }
	FTransform operator*(const FTransform& O) const
	{
		FTransform R;
		R.Rot = Rot * O.Rot;
		R.Loc = Loc + Rot.RotateVector(O.Loc);
		return R;
	}
};

struct FBoxSphereBounds
{
	FVector Origin;
	FVector BoxExtent = FVector(1.0, 1.0, 1.0);
};

template<class T>
struct TNumericLimits
{
	static T Max() { return (T)1.7976931348623157e308; }
};

struct FMath
{
	template<class T> static T Clamp(T V, T Lo, T Hi) { return V < Lo ? Lo : (V > Hi ? Hi : V); }
	template<class T, class U> static T Clamp(T V, U Lo, U Hi) { return V < (T)Lo ? (T)Lo : (V > (T)Hi ? (T)Hi : V); }
	template<class T> static T Lerp(const T& A, const T& B, double Alpha) { return (T)(A + (B - A) * Alpha); }
	template<class T> static T Min(T A, T B) { return A < B ? A : B; }
	template<class T> static T Max(T A, T B) { return A > B ? A : B; }
	static double DegreesToRadians(double Deg) { return Deg * 3.14159265358979323846 / 180.0; }
};

struct FColor
{
	uint8 R, G, B, A;
	FColor(uint8 InR, uint8 InG, uint8 InB, uint8 InA = 255) : R(InR), G(InG), B(InB), A(InA) {}
};

struct FLinearColor
{
	float R, G, B, A;
	FLinearColor() : R(0), G(0), B(0), A(1) {}
	FLinearColor(float InR, float InG, float InB, float InA = 1.f) : R(InR), G(InG), B(InB), A(InA) {}
	static FLinearColor FromSRGBColor(const FColor& C)
	{
		auto Lin = [](uint8 V) { const float F = V / 255.f; return F <= 0.04045f ? F / 12.92f : std::pow((F + 0.055f) / 1.055f, 2.4f); };
		return FLinearColor(Lin(C.R), Lin(C.G), Lin(C.B), 1.f);
	}
};

class FRandomStream
{
public:
	int32 Seed;
	FRandomStream(int32 InSeed) : Seed(InSeed) {}
	float FRand()
	{
		Seed = (int32)((uint32)Seed * 196314165u + 907633515u);
		return (float)(((uint32)Seed >> 9) & 0x007FFFFFu) * (1.0f / 8388608.0f);
	}
};

struct FCrc
{
	static int32 StrCrc32(const TCHAR* Str)
	{
		uint32 Crc = 0xFFFFFFFFu;
		for (const TCHAR* P = Str; P && *P; ++P)
		{
			Crc ^= (uint8)(*P);
			for (int32 B = 0; B < 8; ++B) { Crc = (Crc >> 1) ^ (0xEDB88320u & (uint32)(-(int32)(Crc & 1))); }
		}
		return (int32)~Crc;
	}
};

// ---- objects
class UClass {};
class UWorld;
class UStaticMesh;
class UMaterialInterface;
class USceneComponent;
class UActorComponent;
class AActor;

class UObject
{
public:
	virtual ~UObject() {}
	virtual FString GetName() const { return FString(TEXT("")); }
};

class UMaterialInterface : public UObject {};

class UMaterialInstanceDynamic : public UMaterialInterface
{
public:
	static UMaterialInstanceDynamic* Create(UMaterialInterface* Parent, UObject* Outer) { (void)Parent; (void)Outer; return nullptr; }
	void SetVectorParameterValue(FName Name, FLinearColor Value) { (void)Name; (void)Value; }
	void SetScalarParameterValue(FName Name, float Value) { (void)Name; (void)Value; }
};

struct FStaticMaterial
{
	FName MaterialSlotName;
};

class UStaticMesh : public UObject
{
public:
	const TArray<FStaticMaterial>& GetStaticMaterials() const { static TArray<FStaticMaterial> Slots; return Slots; }
	FBoxSphereBounds GetBounds() const { return FBoxSphereBounds(); }
};

namespace EComponentMobility { enum Type { Static, Stationary, Movable }; }
namespace ECollisionEnabled { enum Type { NoCollision, QueryAndPhysics }; }
enum class ETeleportType : uint8 { None, TeleportPhysics };
enum class ESpawnActorCollisionHandlingMethod : uint8 { AlwaysSpawn };
struct FActorSpawnParameters
{
	ESpawnActorCollisionHandlingMethod SpawnCollisionHandlingOverride = ESpawnActorCollisionHandlingMethod::AlwaysSpawn;
};
struct FAttachmentTransformRules
{
	static constexpr int KeepWorldTransform = 0;
	FAttachmentTransformRules(int) {}
};

class UActorComponent : public UObject
{
public:
	void SetMobility(EComponentMobility::Type) {}
	void RegisterComponent() {}
	void SetCollisionEnabled(ECollisionEnabled::Type) {}
	void SetCastShadow(bool) {}
	void SetupAttachment(USceneComponent*) {}
	void SetWorldTransform(const FTransform&) {}
};

class USceneComponent : public UActorComponent {};

class UStaticMeshComponent : public USceneComponent
{
public:
	UStaticMesh* GetStaticMesh() const { return nullptr; }
	void SetStaticMesh(UStaticMesh*) {}
	int32 GetNumMaterials() const { return 0; }
	UMaterialInterface* GetMaterial(int32) const { return nullptr; }
	void SetMaterial(int32, UMaterialInterface*) {}
};

class UWorld : public UObject
{
public:
	template<class T>
	T* SpawnActor(UClass*, const FTransform&, const FActorSpawnParameters&) { return nullptr; }
};

class AActor : public UObject
{
public:
	TArray<FName> Tags;
	UWorld* GetWorld() const { return nullptr; }
	FTransform GetActorTransform() const { return FTransform(); }
	void SetActorLocationAndRotation(const FVector&, const FQuat&, bool, void*, ETeleportType) {}
	void AttachToActor(AActor*, const FAttachmentTransformRules&) {}
	void AddInstanceComponent(UActorComponent*) {}
	void SetRootComponent(USceneComponent*) {}
	static UClass* StaticClass() { static UClass C; return &C; }
};

class AStaticMeshActor : public AActor
{
public:
	UStaticMeshComponent* GetStaticMeshComponent() const { return nullptr; }
};

template<class T, class... Args>
T* LoadObject(Args&&...) { return nullptr; }

template<class T, class... Args>
T* NewObject(Args&&...) { static T Dummy; return &Dummy; }
