"""Flash QA: zombie / survivor spawn edge checks (plain Python, no Unreal).

Run:  python -m unittest discover -s tools/tests -p "test_flash_*.py" -v
"""
from __future__ import annotations

import re
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SOURCE = ROOT / "unreal/Source/MakeAlive"


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def function_body(text: str, signature: str, next_signature: str | None = None) -> str:
    start = text.find(signature)
    if start < 0:
        return ""
    if next_signature is not None:
        end = text.find(next_signature, start + len(signature))
        return text[start:end if end >= 0 else len(text)]
    depth = 0
    seen = False
    for i in range(start, len(text)):
        if text[i] == "{":
            depth += 1
            seen = True
        elif text[i] == "}" and seen:
            depth -= 1
            if depth == 0:
                return text[start:i + 1]
    return text[start:]


class FlashSpawnContracts(unittest.TestCase):
    def test_reanimation_waits_for_pool_ready(self):
        """Regression guard: a not-yet-ready pool keeps the pending rising and the gear on the corpse."""
        cpp = read(SOURCE / "Survivor/Condition/MAPlagueReanimationSubsystem.cpp")
        body = function_body(cpp, "bool UMAPlagueReanimationSubsystem::RisePending", "// ---- turned zombies")
        self.assertIn("IsActorPoolReady", body)
        self.assertRegex(body, r"return false\s*;")
        self.assertIn("DueTimeSeconds", body)

    def test_reanimation_retries_when_actor_pool_is_empty(self):
        """FLASH-04: AcquireZombie() returns null on an exhausted actor pool; the header says retry in 1 s.

        RisePending must keep the pending rise and the gear on the corpse instead of treating the empty
        pool result as a non-zombie actor class.
        """
        cpp = read(SOURCE / "Survivor/Condition/MAPlagueReanimationSubsystem.cpp")
        body = function_body(cpp, "bool UMAPlagueReanimationSubsystem::RisePending", "// ---- turned zombies")
        self.assertRegex(
            body,
            r"if\s*\(\s*!\s*Acquired\s*\)|if\s*\(\s*Acquired\s*==\s*nullptr\s*\)",
            "RisePending does not separately handle an empty pool (Acquired == nullptr)",
        )

    def test_turned_survivors_enter_the_ai_loop(self):
        """FLASH-03: a risen survivor must be able to hear/see, not be a standalone Anger=0 pawn.

        RisePending builds a Mass entity with the zombie fragments/tag and promotes it through the
        representation processor, so the normal anger processor, perception and State Tree brain run it.
        """
        rise_cpp = read(SOURCE / "Survivor/Condition/MAPlagueReanimationSubsystem.cpp")
        rise = function_body(rise_cpp, "bool UMAPlagueReanimationSubsystem::RisePending", "// ---- turned zombies")
        ai = read(SOURCE / "Zombies/AI/MAZombieAIController.cpp")
        mass_path = any(token in rise for token in ("FMAZombieMassTag", "MakeEntityBuilder", "PromoteEntity", "AddFragment"))
        standalone_fallback = any(token in ai for token in ("MAAcousticSubsystem", "UMAAcousticSubsystem", "ComputeAudibility"))
        self.assertTrue(mass_path or standalone_fallback, "risen survivor is never registered with Mass nor given standalone hearing/sight")

    def test_dev_zombies_off_unlinks_representation_before_parking(self):
        """FLASH-05 (fixed): DespawnZombiesNow parks pooled actors while UMAZombieRepresentationProcessor still links them.

        The next representation pass SyncEntityFromActor reads the parked actor's reset masks/health/anger
        and park transform into the entity, stranding/resetting the horde entity.
        """
        cpp = read(SOURCE / "Dev/DevSpace.cpp")
        body = function_body(cpp, "int32 DespawnZombiesNow(UWorld* World)")
        self.assertTrue(
            any(token in body for token in ("Representation", "DemoteEntity", "Unlink", "ReleaseActor", "OnZombieDespawned")),
            "DespawnZombiesNow does not clear the representation processor's entity link before ReturnToPool/ReleaseZombie",
        )

    def test_mesh_pool_completes_even_if_one_variant_fails(self):
        """FLASH-06 (fixed): one failed Mutable variant leaves IsMeshPoolReady()/OnMeshPoolReady stuck false.

        CheckMeshPoolDone gates QueueSeverPrewarm/RefreshActiveActorMeshes/OnMeshPoolReady behind
        `if (bMeshPoolReady)`, and bMeshPoolReady is BaseFailures == 0. ApplyVariantMesh also returns
        early on a null variant mesh, leaving the previous body on a reused pool actor.
        """
        cpp = read(SOURCE / "Zombies/Body/MAZombiePoolSubsystem.cpp")
        body = function_body(cpp, "void UMAZombiePoolSubsystem::CheckMeshPoolDone()", "void UMAZombiePoolSubsystem::QueueSeverPrewarm()")
        self.assertNotRegex(
            body,
            r"if\s*\(\s*bMeshPoolReady\s*\)\s*\{[^{}]*OnMeshPoolReady\.Broadcast\s*\(",
            "OnMeshPoolReady.Broadcast is gated behind all variants succeeding; a partial failure leaves the pool stuck",
        )
        self.assertIn("FillFallbackMeshes", body, "failed variants must borrow a fallback body")
        self.assertIn("OnMeshPoolReady.Broadcast", body)
        self.assertNotRegex(body, r"bMeshPoolReady\s*=\s*BaseFailures\s*==\s*0")

    def test_failed_variant_never_keeps_a_stale_body(self):
        """FLASH-06: ApplyVariantMesh must not return early on a null mesh once the pool has settled."""
        cpp = read(SOURCE / "Zombies/Body/MAZombiePoolSubsystem.cpp")
        body = function_body(cpp, "void UMAZombiePoolSubsystem::ApplyVariantMesh", "void UMAZombiePoolSubsystem::RefreshActiveActorMeshes")
        self.assertRegex(body, r"if\s*\(\s*!Mesh\s*&&\s*\(\s*!bMeshPoolReady", "a null mesh may only be skipped while the pool is not ready")
        sever = function_body(cpp, "void UMAZombiePoolSubsystem::QueueSeverPrewarm()", "USkeletalMesh* UMAZombiePoolSubsystem::GetSeveredVariantMesh")
        self.assertIn("bMeshFallback", sever, "no cut-mesh builds for variants whose own build failed")


if __name__ == "__main__":
    unittest.main(verbosity=2)
