"""Writes the one-line stub headers that forward to UEStub.h (run once; kept for reproducibility)."""
from pathlib import Path

base = Path(__file__).resolve().parent / "ue"
text = '#pragma once\n#include "UEStub.h"\n'
for h in ["CoreMinimal.h", "Components/SceneComponent.h", "Components/StaticMeshComponent.h", "Engine/StaticMesh.h",
          "Engine/StaticMeshActor.h", "Engine/World.h", "GameFramework/Actor.h", "Materials/MaterialInstanceDynamic.h",
          "Materials/MaterialInterface.h", "Math/RandomStream.h", "Misc/Crc.h"]:
    p = base / h
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(text, encoding="ascii")
print("stub headers written")
