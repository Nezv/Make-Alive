#include "City/Generate/MAPyRandom.h"

#include "Containers/StringConv.h"

namespace
{
	// ---- SHA-512 (FIPS 180-4), local so the RNG has no engine hash dependency ----

	const uint64 Sha512K[80] = {
		0x428a2f98d728ae22ULL, 0x7137449123ef65cdULL, 0xb5c0fbcfec4d3b2fULL, 0xe9b5dba58189dbbcULL,
		0x3956c25bf348b538ULL, 0x59f111f1b605d019ULL, 0x923f82a4af194f9bULL, 0xab1c5ed5da6d8118ULL,
		0xd807aa98a3030242ULL, 0x12835b0145706fbeULL, 0x243185be4ee4b28cULL, 0x550c7dc3d5ffb4e2ULL,
		0x72be5d74f27b896fULL, 0x80deb1fe3b1696b1ULL, 0x9bdc06a725c71235ULL, 0xc19bf174cf692694ULL,
		0xe49b69c19ef14ad2ULL, 0xefbe4786384f25e3ULL, 0x0fc19dc68b8cd5b5ULL, 0x240ca1cc77ac9c65ULL,
		0x2de92c6f592b0275ULL, 0x4a7484aa6ea6e483ULL, 0x5cb0a9dcbd41fbd4ULL, 0x76f988da831153b5ULL,
		0x983e5152ee66dfabULL, 0xa831c66d2db43210ULL, 0xb00327c898fb213fULL, 0xbf597fc7beef0ee4ULL,
		0xc6e00bf33da88fc2ULL, 0xd5a79147930aa725ULL, 0x06ca6351e003826fULL, 0x142929670a0e6e70ULL,
		0x27b70a8546d22ffcULL, 0x2e1b21385c26c926ULL, 0x4d2c6dfc5ac42aedULL, 0x53380d139d95b3dfULL,
		0x650a73548baf63deULL, 0x766a0abb3c77b2a8ULL, 0x81c2c92e47edaee6ULL, 0x92722c851482353bULL,
		0xa2bfe8a14cf10364ULL, 0xa81a664bbc423001ULL, 0xc24b8b70d0f89791ULL, 0xc76c51a30654be30ULL,
		0xd192e819d6ef5218ULL, 0xd69906245565a910ULL, 0xf40e35855771202aULL, 0x106aa07032bbd1b8ULL,
		0x19a4c116b8d2d0c8ULL, 0x1e376c085141ab53ULL, 0x2748774cdf8eeb99ULL, 0x34b0bcb5e19b48a8ULL,
		0x391c0cb3c5c95a63ULL, 0x4ed8aa4ae3418acbULL, 0x5b9cca4f7763e373ULL, 0x682e6ff3d6b2b8a3ULL,
		0x748f82ee5defb2fcULL, 0x78a5636f43172f60ULL, 0x84c87814a1f0ab72ULL, 0x8cc702081a6439ecULL,
		0x90befffa23631e28ULL, 0xa4506cebde82bde9ULL, 0xbef9a3f7b2c67915ULL, 0xc67178f2e372532bULL,
		0xca273eceea26619cULL, 0xd186b8c721c0c207ULL, 0xeada7dd6cde0eb1eULL, 0xf57d4f7fee6ed178ULL,
		0x06f067aa72176fbaULL, 0x0a637dc5a2c898a6ULL, 0x113f9804bef90daeULL, 0x1b710b35131c471bULL,
		0x28db77f523047d84ULL, 0x32caab7b40c72493ULL, 0x3c9ebe0a15c9bebcULL, 0x431d67c49c100d4cULL,
		0x4cc5d4becb3e42b6ULL, 0x597f299cfc657e2aULL, 0x5fcb6fab3ad6faecULL, 0x6c44198c4a475817ULL,
	};

	uint64 RotR64(uint64 X, int32 N)
	{
		return (X >> N) | (X << (64 - N));
	}

	void Sha512(const uint8* Data, int32 Len, uint8 Out[64])
	{
		uint64 H[8] = {
			0x6a09e667f3bcc908ULL, 0xbb67ae8584caa73bULL, 0x3c6ef372fe94f82bULL, 0xa54ff53a5f1d36f1ULL,
			0x510e527fade682d1ULL, 0x9b05688c2b3e6c1fULL, 0x1f83d9abfb41bd6bULL, 0x5be0cd19137e2179ULL,
		};
		TArray<uint8> Msg;
		Msg.Reserve(Len + 128);
		for (int32 I = 0; I < Len; ++I)
		{
			Msg.Add(Data[I]);
		}
		Msg.Add(0x80);
		while ((Msg.Num() % 128) != 112)
		{
			Msg.Add(0);
		}
		const uint64 BitLen = (uint64)Len * 8ULL;
		for (int32 I = 0; I < 8; ++I)
		{
			Msg.Add(0);
		}
		for (int32 I = 7; I >= 0; --I)
		{
			Msg.Add((uint8)(BitLen >> (I * 8)));
		}
		for (int32 Block = 0; Block < Msg.Num(); Block += 128)
		{
			uint64 W[80];
			for (int32 I = 0; I < 16; ++I)
			{
				uint64 V = 0;
				for (int32 B = 0; B < 8; ++B)
				{
					V = (V << 8) | (uint64)Msg[Block + I * 8 + B];
				}
				W[I] = V;
			}
			for (int32 I = 16; I < 80; ++I)
			{
				const uint64 S0 = RotR64(W[I - 15], 1) ^ RotR64(W[I - 15], 8) ^ (W[I - 15] >> 7);
				const uint64 S1 = RotR64(W[I - 2], 19) ^ RotR64(W[I - 2], 61) ^ (W[I - 2] >> 6);
				W[I] = W[I - 16] + S0 + W[I - 7] + S1;
			}
			uint64 A = H[0];
			uint64 B = H[1];
			uint64 C = H[2];
			uint64 D = H[3];
			uint64 E = H[4];
			uint64 F = H[5];
			uint64 G = H[6];
			uint64 Hh = H[7];
			for (int32 I = 0; I < 80; ++I)
			{
				const uint64 S1 = RotR64(E, 14) ^ RotR64(E, 18) ^ RotR64(E, 41);
				const uint64 Ch = (E & F) ^ (~E & G);
				const uint64 Temp1 = Hh + S1 + Ch + Sha512K[I] + W[I];
				const uint64 S0 = RotR64(A, 28) ^ RotR64(A, 34) ^ RotR64(A, 39);
				const uint64 Maj = (A & B) ^ (A & C) ^ (B & C);
				const uint64 Temp2 = S0 + Maj;
				Hh = G;
				G = F;
				F = E;
				E = D + Temp1;
				D = C;
				C = B;
				B = A;
				A = Temp1 + Temp2;
			}
			H[0] += A;
			H[1] += B;
			H[2] += C;
			H[3] += D;
			H[4] += E;
			H[5] += F;
			H[6] += G;
			H[7] += Hh;
		}
		for (int32 I = 0; I < 8; ++I)
		{
			for (int32 B = 0; B < 8; ++B)
			{
				Out[I * 8 + B] = (uint8)(H[I] >> ((7 - B) * 8));
			}
		}
	}

	int64 FloorDiv(int64 A, int64 B)
	{
		const int64 Q = A / B;
		const int64 R = A % B;
		if (R != 0 && ((R < 0) != (B < 0)))
		{
			return Q - 1;
		}
		return Q;
	}

	int32 BisectRight(const TArray<double>& A, double X, int32 Lo, int32 Hi)
	{
		while (Lo < Hi)
		{
			const int32 Mid = (Lo + Hi) / 2;
			if (X < A[Mid])
			{
				Hi = Mid;
			}
			else
			{
				Lo = Mid + 1;
			}
		}
		return Lo;
	}
}

FMAPyRandom::FMAPyRandom()
{
	SeedInt(0);
}

FMAPyRandom::FMAPyRandom(int64 Seed)
{
	SeedInt(Seed);
}

FMAPyRandom::FMAPyRandom(const FString& Seed)
{
	SeedString(Seed);
}

void FMAPyRandom::SeedInt(int64 Seed)
{
	const uint64 Mag = Seed < 0 ? (uint64)(-(Seed + 1)) + 1ULL : (uint64)Seed;
	TArray<uint32> Key;
	if (Mag == 0)
	{
		Key.Add(0);
	}
	else
	{
		// CPython: keyused = (bits - 1) / 32 + 1 32-bit words, little-endian.
		uint64 Rest = Mag;
		while (Rest > 0)
		{
			Key.Add((uint32)(Rest & 0xFFFFFFFFULL));
			Rest >>= 32;
		}
	}
	InitByArray(Key.GetData(), Key.Num());
	bHasGaussNext = false;
	GaussNext = 0.0;
}

void FMAPyRandom::SeedString(const FString& Seed)
{
	FTCHARToUTF8 Utf8(*Seed);
	TArray<uint8> Bytes;
	Bytes.Reserve(Utf8.Length());
	for (int32 I = 0; I < Utf8.Length(); ++I)
	{
		Bytes.Add((uint8)Utf8.Get()[I]);
	}
	uint8 Digest[64];
	Sha512(Bytes.GetData(), Bytes.Num(), Digest);
	TArray<uint8> Combined = Bytes;
	Combined.Append(Digest, 64);

	int32 First = 0;
	while (First < Combined.Num() && Combined[First] == 0)
	{
		++First;
	}
	TArray<uint32> Key;
	if (First == Combined.Num())
	{
		Key.Add(0);
	}
	else
	{
		const int32 Significant = Combined.Num() - First;
		const int32 Words = (Significant - 1) / 4 + 1;
		Key.SetNumZeroed(Words);
		for (int32 W = 0; W < Words; ++W)
		{
			uint32 Word = 0;
			for (int32 B = 0; B < 4; ++B)
			{
				const int32 Index = Combined.Num() - 1 - (W * 4 + B);
				if (Index >= First)
				{
					Word |= (uint32)Combined[Index] << (B * 8);
				}
			}
			Key[W] = Word;
		}
	}
	InitByArray(Key.GetData(), Key.Num());
	bHasGaussNext = false;
	GaussNext = 0.0;
}

void FMAPyRandom::InitGenRand(uint32 Seed)
{
	Mt[0] = Seed;
	for (int32 I = 1; I < MtN; ++I)
	{
		Mt[I] = 1812433253u * (Mt[I - 1] ^ (Mt[I - 1] >> 30)) + (uint32)I;
	}
	Mti = MtN;
}

void FMAPyRandom::InitByArray(const uint32* Key, int32 KeyLen)
{
	InitGenRand(19650218u);
	int32 I = 1;
	int32 J = 0;
	int32 K = FMath::Max(MtN, KeyLen);
	for (; K > 0; --K)
	{
		const uint32 Prev = Mt[I - 1];
		Mt[I] = (Mt[I] ^ ((Prev ^ (Prev >> 30)) * 1664525u)) + Key[J] + (uint32)J;
		++I;
		++J;
		if (I >= MtN)
		{
			Mt[0] = Mt[MtN - 1];
			I = 1;
		}
		if (J >= KeyLen)
		{
			J = 0;
		}
	}
	for (K = MtN - 1; K > 0; --K)
	{
		const uint32 Prev = Mt[I - 1];
		Mt[I] = (Mt[I] ^ ((Prev ^ (Prev >> 30)) * 1566083941u)) - (uint32)I;
		++I;
		if (I >= MtN)
		{
			Mt[0] = Mt[MtN - 1];
			I = 1;
		}
	}
	Mt[0] = 0x80000000u;
	Mti = MtN;
}

uint32 FMAPyRandom::GenRandUint32()
{
	static const uint32 Mag01[2] = {0x0u, 0x9908b0dfu};
	if (Mti >= MtN)
	{
		int32 Kk = 0;
		for (; Kk < MtN - MtM; ++Kk)
		{
			const uint32 Y = (Mt[Kk] & 0x80000000u) | (Mt[Kk + 1] & 0x7fffffffu);
			Mt[Kk] = Mt[Kk + MtM] ^ (Y >> 1) ^ Mag01[Y & 1u];
		}
		for (; Kk < MtN - 1; ++Kk)
		{
			const uint32 Y = (Mt[Kk] & 0x80000000u) | (Mt[Kk + 1] & 0x7fffffffu);
			Mt[Kk] = Mt[Kk + (MtM - MtN)] ^ (Y >> 1) ^ Mag01[Y & 1u];
		}
		const uint32 Y = (Mt[MtN - 1] & 0x80000000u) | (Mt[0] & 0x7fffffffu);
		Mt[MtN - 1] = Mt[MtM - 1] ^ (Y >> 1) ^ Mag01[Y & 1u];
		Mti = 0;
	}
	uint32 Y = Mt[Mti++];
	Y ^= (Y >> 11);
	Y ^= (Y << 7) & 0x9d2c5680u;
	Y ^= (Y << 15) & 0xefc60000u;
	Y ^= (Y >> 18);
	return Y;
}

double FMAPyRandom::Random()
{
	const uint32 A = GenRandUint32() >> 5;
	const uint32 B = GenRandUint32() >> 6;
	return ((double)A * 67108864.0 + (double)B) * (1.0 / 9007199254740992.0);
}

uint64 FMAPyRandom::GetRandBits(int32 K)
{
	if (K <= 0)
	{
		return 0;
	}
	check(K <= 64);
	const int32 Words = (K - 1) / 32 + 1;
	uint32 WordArr[2] = {0, 0};
	for (int32 I = 0; I < Words; ++I)
	{
		uint32 R = GenRandUint32();
		const int32 Remaining = K - I * 32;
		if (Remaining < 32)
		{
			R >>= (32 - Remaining);
		}
		WordArr[I] = R;
	}
	if (Words == 1)
	{
		return (uint64)WordArr[0];
	}
	return (uint64)WordArr[0] | ((uint64)WordArr[1] << 32);
}

int64 FMAPyRandom::RandBelow(int64 N)
{
	check(N > 0);
	int32 K = 0;
	uint64 Bits = (uint64)N;
	while (Bits != 0)
	{
		++K;
		Bits >>= 1;
	}
	uint64 R = GetRandBits(K);
	while (R >= (uint64)N)
	{
		R = GetRandBits(K);
	}
	return (int64)R;
}

int64 FMAPyRandom::RandRange(int64 Stop)
{
	check(Stop > 0);
	return RandBelow(Stop);
}

int64 FMAPyRandom::RandRange(int64 Start, int64 Stop, int64 Step)
{
	const int64 Width = Stop - Start;
	if (Step == 1)
	{
		check(Width > 0);
		return Start + RandBelow(Width);
	}
	check(Step != 0);
	int64 NCount = 1;
	if (Step > 0)
	{
		NCount = FloorDiv(Width + Step - 1, Step);
	}
	else
	{
		NCount = FloorDiv(Width + Step + 1, Step);
	}
	check(NCount > 0);
	return Start + Step * RandBelow(NCount);
}

int64 FMAPyRandom::RandInt(int64 A, int64 B)
{
	return RandRange(A, B + 1);
}

int32 FMAPyRandom::ChoiceIndex(int32 N)
{
	check(N > 0);
	return (int32)RandBelow(N);
}

double FMAPyRandom::Uniform(double A, double B)
{
	return A + (B - A) * Random();
}

double FMAPyRandom::Gauss(double Mu, double Sigma)
{
	double Z = 0.0;
	if (bHasGaussNext)
	{
		Z = GaussNext;
		bHasGaussNext = false;
	}
	else
	{
		const double X2pi = Random() * 6.283185307179586;
		const double G2rad = std::sqrt(-2.0 * std::log(1.0 - Random()));
		Z = std::cos(X2pi) * G2rad;
		GaussNext = std::sin(X2pi) * G2rad;
		bHasGaussNext = true;
	}
	return Mu + Z * Sigma;
}

TArray<int32> FMAPyRandom::ChoicesEqual(int32 N, int32 K)
{
	check(N > 0 && K >= 0);
	TArray<int32> Result;
	Result.SetNum(K);
	const double Nf = (double)N;
	for (int32 I = 0; I < K; ++I)
	{
		Result[I] = (int32)std::floor(Random() * Nf);
	}
	return Result;
}

TArray<int32> FMAPyRandom::ChoicesWeighted(int32 N, const TArray<double>& Weights, int32 K)
{
	check(N > 0 && Weights.Num() == N);
	TArray<double> Cum;
	Cum.SetNum(N);
	double Acc = Weights[0];
	Cum[0] = Acc;
	for (int32 I = 1; I < N; ++I)
	{
		Acc += Weights[I];
		Cum[I] = Acc;
	}
	return ChoicesCumulative(N, Cum, K);
}

TArray<int32> FMAPyRandom::ChoicesCumulative(int32 N, const TArray<double>& CumWeights, int32 K)
{
	check(N > 0 && CumWeights.Num() == N && K >= 0);
	const double Total = CumWeights[N - 1] + 0.0;
	check(Total > 0.0 && std::isfinite(Total));
	TArray<int32> Result;
	Result.SetNum(K);
	const int32 Hi = N - 1;
	for (int32 I = 0; I < K; ++I)
	{
		const double X = Random() * Total;
		Result[I] = BisectRight(CumWeights, X, 0, Hi);
	}
	return Result;
}

TArray<int32> FMAPyRandom::SampleRange(int32 N, int32 K)
{
	check(N >= 0 && K >= 0 && K <= N);
	TArray<int32> Population;
	Population.Reserve(N);
	for (int32 I = 0; I < N; ++I)
	{
		Population.Add(I);
	}
	return Sample(Population, K);
}
