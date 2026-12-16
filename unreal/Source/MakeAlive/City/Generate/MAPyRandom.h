// P284: CPython 3.12's random.Random in plain C++ (no UObject), bit-exact.
//
// Every method mirrors the CPython 3.12 implementation in Lib/random.py and
// Modules/_randommodule.c: MT19937 with init_by_array, int seeds as the
// little-endian bytes of abs(seed), str seeds (version 2) as the bytes of
// int.from_bytes(utf8 + sha512(utf8), 'big') converted back to little-endian
// bytes.  The city generator (P289) draws from FMAPyRandom in the same order
// as the Python reference, so the same seed gives the same city.
//
// Covered: Random(), GetRandBits(), RandBelow() (getrandbits method),
// RandRange(), RandInt(), Choice(), Shuffle(), Uniform(), Gauss() with the
// cached GaussNext, ChoicesEqual/Weighted/Cumulative() and Sample().
#pragma once

#include "CoreMinimal.h"
#include <cmath>

/** Python's random.Random (CPython 3.12), plain C++ and double throughout. */
struct MAKEALIVE_API FMAPyRandom
{
	/** Default seeds with int 0 (deterministic; Python's default would seed from the OS). */
	FMAPyRandom();
	explicit FMAPyRandom(int64 Seed);
	explicit FMAPyRandom(const FString& Seed);

	/** Python Random(int): abs(seed) as little-endian bytes, init_by_array. */
	void SeedInt(int64 Seed);
	/** Python Random(str), version 2: UTF-8 bytes + SHA-512, big-endian int, then its little-endian bytes. */
	void SeedString(const FString& Seed);

	/** random(): 53-bit double in [0, 1). */
	double Random();

	/** getrandbits(k): k in [0, 64] (0 draws nothing and returns 0). */
	uint64 GetRandBits(int32 K);

	/** _randbelow(n): n > 0, getrandbits(bit_length(n)) until below n. */
	int64 RandBelow(int64 N);

	/** randrange(stop) and randrange(start, stop[, step]). */
	int64 RandRange(int64 Stop);
	int64 RandRange(int64 Start, int64 Stop, int64 Step = 1);

	/** randint(a, b): inclusive. */
	int64 RandInt(int64 A, int64 B);

	/** choice(seq): the index _randbelow(len(seq)). */
	int32 ChoiceIndex(int32 N);

	/** choice(seq) over any array. */
	template <typename T>
	T Choice(const TArray<T>& Seq)
	{
		return Seq[ChoiceIndex(Seq.Num())];
	}

	/** shuffle(x): in place, reversed(range(1, len(x))). */
	template <typename T>
	void Shuffle(TArray<T>& X)
	{
		for (int32 I = X.Num() - 1; I >= 1; --I)
		{
			const int32 J = (int32)RandBelow((int64)I + 1);
			Swap(X[I], X[J]);
		}
	}

	/** uniform(a, b): a + (b - a) * random(). */
	double Uniform(double A, double B);

	/** gauss(mu, sigma) with Python's cached second deviate (GaussNext). */
	double Gauss(double Mu = 0.0, double Sigma = 1.0);

	/** choices(population, k=k), equal weights: floor(random() * n). */
	TArray<int32> ChoicesEqual(int32 N, int32 K);
	/** choices(population, weights=..., k=k): accumulate, then bisect_right. */
	TArray<int32> ChoicesWeighted(int32 N, const TArray<double>& Weights, int32 K);
	/** choices(population, cum_weights=..., k=k). */
	TArray<int32> ChoicesCumulative(int32 N, const TArray<double>& CumWeights, int32 K);

	/** sample(population, k): pool swap for small n, selected flags for large n (CPython setsize rule). */
	template <typename T>
	TArray<T> Sample(const TArray<T>& Population, int32 K)
	{
		const int32 N = Population.Num();
		check(K >= 0 && K <= N);
		TArray<T> Result;
		Result.SetNum(K);
		if (K == 0)
		{
			return Result;
		}
		int64 SetSize = 21;
		if (K > 5)
		{
			const double LogVal = std::log((double)(K * 3)) / std::log(4.0);
			const int64 Exp = (int64)std::ceil(LogVal);
			int64 Pow = 1;
			for (int64 E = 0; E < Exp; ++E)
			{
				Pow *= 4;
			}
			SetSize += Pow;
		}
		if ((int64)N <= SetSize)
		{
			TArray<T> Pool = Population;
			for (int32 I = 0; I < K; ++I)
			{
				const int32 J = (int32)RandBelow((int64)(N - I));
				Result[I] = Pool[J];
				Pool[J] = Pool[N - I - 1];
			}
		}
		else
		{
			TArray<bool> Selected;
			Selected.Init(false, N);
			for (int32 I = 0; I < K; ++I)
			{
				int32 J = (int32)RandBelow((int64)N);
				while (Selected[J])
				{
					J = (int32)RandBelow((int64)N);
				}
				Selected[J] = true;
				Result[I] = Population[J];
			}
		}
		return Result;
	}

	/** sample(range(n), k). */
	TArray<int32> SampleRange(int32 N, int32 K);

	/** GetState()/SetState() are not exposed yet; only seeding resets everything. */
	bool bHasGaussNext = false;
	double GaussNext = 0.0;

private:
	static constexpr int32 MtN = 624;
	static constexpr int32 MtM = 397;

	void InitGenRand(uint32 Seed);
	void InitByArray(const uint32* Key, int32 KeyLen);
	uint32 GenRandUint32();

	uint32 Mt[MtN];
	int32 Mti = MtN;
};
