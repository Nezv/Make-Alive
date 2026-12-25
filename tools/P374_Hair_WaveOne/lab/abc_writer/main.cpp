// abc_writer <in.bin> <out.abc>: a groom as Alembic curves, with the attributes Unreal's importer reads.
// in.bin (little-endian): int32 curves, int32 points, int32 counts[C], float points[P*3] (cm, Unreal's axes),
// float width[P] (diameter, cm), int16 guide[C], int32 group[C], float root_uv[C*2]. Made by groom_abc.py.
#include <cstdio>
#include <vector>
#include <Alembic/Abc/All.h>
#include <Alembic/AbcCoreOgawa/All.h>
#include <Alembic/AbcGeom/All.h>

using namespace Alembic;

template <class T> static bool Get(FILE* F, std::vector<T>& To, size_t N)
{
	To.resize(N);
	return fread(To.data(), sizeof(T), N, F) == N;
}

int main(int Argc, char** Argv)
{
	FILE* F = Argc == 3 ? fopen(Argv[1], "rb") : nullptr;
	int32_t N[2];
	if (!F || fread(N, 4, 2, F) != 2)
	{
		fprintf(stderr, "usage: abc_writer <in.bin> <out.abc>\n");
		return 2;
	}
	const size_t C = N[0], P = N[1];
	std::vector<int32_t> Counts, Group;
	std::vector<Abc::V3f> Points;
	std::vector<float> Width;
	std::vector<int16_t> Guide;
	std::vector<Abc::V2f> Uv;
	if (!Get(F, Counts, C) || !Get(F, Points, P) || !Get(F, Width, P) || !Get(F, Guide, C) || !Get(F, Group, C) || !Get(F, Uv, C))
	{
		fprintf(stderr, "abc_writer: %s is too short\n", Argv[1]);
		return 3;
	}
	fclose(F);

	Abc::OArchive Out(AbcCoreOgawa::WriteArchive(), Argv[2]);
	AbcGeom::OXform Node(Abc::OObject(Out, Abc::kTop), "groom");
	Abc::OCompoundProperty About = Node.getSchema().getUserProperties();
	Abc::OInt16Property(About, "groom_version_major").set(1);
	Abc::OInt16Property(About, "groom_version_minor").set(5);
	Abc::OStringProperty(About, "groom_tool").set("MakeAlive P374");
	Node.getSchema().set(AbcGeom::XformSample());

	AbcGeom::OCurves Curves(Node, "strands");
	AbcGeom::OCurvesSchema& Schema = Curves.getSchema();
	Schema.set(AbcGeom::OCurvesSchema::Sample(Abc::P3fArraySample(Points.data(), P), Abc::Int32ArraySample(Counts.data(), C), AbcGeom::kLinear, AbcGeom::kNonPeriodic));
	Abc::OCompoundProperty Extra = Schema.getArbGeomParams();
	const auto PerCurve = AbcGeom::kUniformScope;
	AbcGeom::OFloatGeomParam(Extra, "groom_width", false, AbcGeom::kVertexScope, 1)
		.set(AbcGeom::OFloatGeomParam::Sample(Abc::FloatArraySample(Width.data(), P), AbcGeom::kVertexScope));
	AbcGeom::OInt16GeomParam(Extra, "groom_guide", false, PerCurve, 1).set(AbcGeom::OInt16GeomParam::Sample(Abc::Int16ArraySample(Guide.data(), C), PerCurve));
	AbcGeom::OInt32GeomParam(Extra, "groom_group_id", false, PerCurve, 1).set(AbcGeom::OInt32GeomParam::Sample(Abc::Int32ArraySample(Group.data(), C), PerCurve));
	AbcGeom::OV2fGeomParam(Extra, "groom_root_uv", false, PerCurve, 1).set(AbcGeom::OV2fGeomParam::Sample(Abc::V2fArraySample(Uv.data(), C), PerCurve));
	return 0;
}
