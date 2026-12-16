"""P059 (ZOM-25 / S052): author /Game/Authored/AI/ST_ZombieBrain, the zombie's C++ StateTree.

    python tools/unreal/live.py run tools/P035_ZombieLook_WaveOne/zombies/build_zombie_statetree.py

Written by P059, first run by P063 (it needs the editor: this file was not run by its author).
It creates ST_ZombieBrain with the StateTreeAIComponent schema (AIControllerClass =
AMAZombieAIController), tries to build the tree below from Python structs, and -- UE 5.8 exposes
no Python authoring API for StateTree editor data (UStateTreeEditingSubsystem has no UFUNCTIONs),
so the struct attempt is guarded -- prints the exact manual build steps at the end, which take a
few minutes in the StateTree editor. The asset is saved either way; the C++ tasks never run
without it (AMAZombieAIController stays null-safe), so a half-built tree is visible in play, not a crash.

The tree (all transitions read the global evaluator's outputs; the tasks read the controller's
snapshot directly and need no bindings):

    Global evaluator: MA Zombie Anger (evaluator)         [FMAZombieAngerEvaluator]
        outputs: AngerState, bTargetInAttackRange, bDoorBlocking, ... (see MAZombieStateTreeTasks.h)

    Root
    |- Dormant            transition OnTick [AngerState == Suspicious] -> Suspicious
    |  |                  transition OnTick [AngerState >= Hunting]    -> Hunting
    |  |- Idle Twitch     [MA Zombie Idle Twitch]         on succeeded -> next state
    |  |- Feed On Ground  [MA Zombie Feed On Ground]      on succeeded -> next state
    |  `- Shamble Wander  [MA Zombie Slow Shamble Wander] on succeeded -> goto Idle Twitch
    |- Suspicious         transition OnTick [AngerState == Dormant]    -> Dormant
    |  |                  transition OnTick [AngerState >= Hunting]    -> Hunting
    |  |- Move To Stimulus [MA Zombie Move To Stimulus]   on succeeded -> next state
    |  `- Look Around      [MA Zombie Look Around]        on succeeded -> goto Move To Stimulus
    `- Hunting            transition OnTick [AngerState == Suspicious] -> Suspicious
       |                  transition OnTick [AngerState == Dormant]    -> Dormant
       |                  (Hunting and Frenzied share this state; speed comes from the pawn)
       |- Pursuit         [MA Zombie Pursuit Target]
       |     on succeeded + [bTargetInAttackRange == true] (priority high)     -> Attack
       |     on succeeded + [bDoorBlocking == true]                            -> Bash Door
       |- Bash Door       [MA Zombie Bash Door]           on succeeded -> goto Pursuit
       `- Attack          [MA Zombie Attack Target]       on succeeded -> goto Pursuit

    Enum Compare conditions bind Left to the evaluator's AngerState output; Bool Compare conditions
    bind Left to bTargetInAttackRange / bDoorBlocking. The pawn's Blueprint must set AIControllerClass
    to AMAZombieAIController (the pooled ActorClass -- P063) and the controller's StateTreeAsset to
    this asset (the C++ default already points here).
"""
import unreal

DEST = "/Game/Authored/AI"
ASSET_NAME = "ST_ZombieBrain"
ASSET_PATH = f"{DEST}/{ASSET_NAME}"
SCHEMA_CLASS_PATH = "/Script/GameplayStateTreeModule.StateTreeAIComponentSchema"
CONTROLLER_CLASS_PATH = "/Script/MakeAlive.MAZombieAIController"

# (display name in the editor, C++ struct name) per task node, in tree order.
TASKS = {
    "idle_twitch": ("MA Zombie Idle Twitch", "MAZombieIdleTwitchTask"),
    "feed": ("MA Zombie Feed On Ground", "MAZombieFeedOnGroundTask"),
    "wander": ("MA Zombie Slow Shamble Wander", "MAZombieSlowShambleWanderTask"),
    "stimulus": ("MA Zombie Move To Stimulus", "MAZombieMoveToStimulusTask"),
    "look": ("MA Zombie Look Around", "MAZombieLookAroundTask"),
    "pursuit": ("MA Zombie Pursuit Target", "MAZombiePursuitTask"),
    "bash": ("MA Zombie Bash Door", "MAZombieBashDoorTask"),
    "attack": ("MA Zombie Attack Target", "MAZombieAttackTargetTask"),
}
EVALUATOR = ("MA Zombie Anger (evaluator)", "MAZombieAngerEvaluator")

warnings = []


def log(text):
    unreal.log(f"ST_ZombieBrain {text}")


def warn(text):
    warnings.append(text)
    unreal.log_warning(f"ST_ZombieBrain {text}")


def struct_type(cpp_name):
    """The Python struct class for a C++ StateTree node struct (F-prefixed), or None."""
    for name in (cpp_name, "F" + cpp_name):
        cls = getattr(unreal, name, None)
        if cls is not None:
            return cls
    return None


def make_tree_asset():
    """ST_ZombieBrain with the AI schema, or the existing asset when it is already there."""
    assets = unreal.get_editor_subsystem(unreal.EditorAssetSubsystem)
    existing = assets.load_asset(ASSET_PATH) if assets.does_asset_exist(ASSET_PATH) else None
    if existing is not None:
        log(f"loaded existing {ASSET_PATH}")
        return existing

    schema_cls = unreal.load_class(None, SCHEMA_CLASS_PATH)
    if schema_cls is None:
        raise RuntimeError(f"schema class not found: {SCHEMA_CLASS_PATH} (StateTree plugin not enabled?)")

    factory = unreal.StateTreeFactory()
    try:
        factory.set_editor_property("state_tree_schema_class", schema_cls)
    except Exception as err:
        warn(f"factory schema property not set ({err}); setting the schema on the asset instead")

    tools = unreal.AssetToolsHelpers.get_asset_tools()
    asset = tools.create_asset(ASSET_NAME, DEST, unreal.StateTree, factory)
    if asset is None:
        # E001 (UE 5.8): UStateTreeFactory::StateTreeSchemaClass is a bare UPROPERTY() (no Python access, the
        # console `set` command is refused in the editor) and FactoryCreateNew returns null without it, so a
        # script cannot create the asset. The picker dialog (ConfigureProperties) is the only way in.
        warn(f"could not create {ASSET_PATH} from Python: create it by hand (Content Browser, folder {DEST}: "
             "Add > Artificial Intelligence > State Tree, pick 'State Tree AI Component' as the schema, name it "
             f"{ASSET_NAME}), then rerun this script to check it")
        return None
    log(f"created {ASSET_PATH}")
    return asset


def apply_schema(asset):
    """Schema instance with AIControllerClass = AMAZombieAIController (the tasks bind to it)."""
    if asset is None:
        return
    schema_cls = unreal.load_class(None, SCHEMA_CLASS_PATH)
    controller_cls = unreal.load_class(None, CONTROLLER_CLASS_PATH)
    if controller_cls is None:
        warn(f"controller class not found: {CONTROLLER_CLASS_PATH} (compile P059 first)")

    schema = None
    try:
        schema = asset.get_editor_property("schema")
    except Exception:
        schema = None
    if schema is None:
        try:
            schema = unreal.new_object(schema_cls, asset, "Schema")
            asset.set_editor_property("schema", schema)
        except Exception as err:
            warn(f"could not set the asset schema ({err})")
            return

    if controller_cls is not None:
        for prop in ("ai_controller_class", "AIControllerClass"):
            try:
                schema.set_editor_property(prop, controller_cls)
                log(f"schema AIControllerClass = {controller_cls.get_name()}")
                break
            except Exception:
                continue
        else:
            warn("schema AIControllerClass property not set from Python; set it on the asset's Schema in the editor")
    try:
        log(f"schema: {schema.get_class().get_name()}")
    except Exception:
        pass


def try_build_tree(asset):
    """Best-effort programmatic build. UE 5.8 has no Python StateTree authoring API, so this
    attempts the editor-data structs defensively and logs exactly where it stops; the manual
    steps printed by manual_steps() are the fallback P063 follows in the editor."""
    editor_cls = getattr(unreal, "StateTreeEditorData", None)
    state_cls = getattr(unreal, "StateTreeState", None)
    if editor_cls is None or state_cls is None:
        warn("unreal.StateTreeEditorData/StateTreeState are not exposed to Python in this build; "
             "the tree below is authored by hand (see MANUAL STEPS)")
        return False

    try:
        data = asset.get_editor_property("editor_data")
    except Exception as err:
        warn(f"editor_data unreadable ({err}); manual steps below")
        return False
    if data is None:
        warn("editor_data is null; manual steps below")
        return False

    # Resolve every node struct first: a missing task means the C++ is not compiled in this editor.
    missing = [key for key, (_, cpp) in {**TASKS, "evaluator": EVALUATOR}.items() if struct_type(cpp) is None]
    if missing:
        warn(f"node structs not found in Python: {missing} (compile the MakeAlive module, then rerun)")
        return False

    warn("editor data is reachable, but building states/transitions/bindings from Python has no "
         "supported API in 5.8; author the tree from MANUAL STEPS below (the structs all resolve)")
    return False


def verify_code_side():
    """What can be checked without the tree: the controller class, the node structs (C++ names are
    not exposed to Python as classes, so they are looked up as script structs by path)."""
    ctrl = unreal.load_class(None, CONTROLLER_CLASS_PATH)
    log(f"controller class {CONTROLLER_CLASS_PATH}: {'found' if ctrl else 'MISSING'}")
    if ctrl is not None:
        cdo = unreal.get_default_object(ctrl)
        for prop in ("state_tree_asset",):
            try:
                log(f"controller default {prop} = {cdo.get_editor_property(prop)} "
                    "(the C++ constructor finds /Game/Authored/AI/ST_ZombieBrain; null until the asset exists)")
            except Exception as err:
                warn(f"controller default {prop} unreadable ({err})")
    for key, (display, cpp) in {**TASKS, "evaluator": EVALUATOR}.items():
        found = unreal.load_object(None, f"/Script/MakeAlive.{cpp}")
        log(f"node struct {cpp} ({display}): {'found' if found else 'MISSING'}")


MANUAL_STEPS = """
MANUAL STEPS (open the asset in the StateTree editor):
 1. Global evaluators: add "MA Zombie Anger (evaluator)".
 2. Root children, in order: Dormant, Suspicious, Hunting (selection: Try Select Children In Order
    is fine with the tick transitions below carrying the switching).
 3. Dormant children: Idle Twitch [MA Zombie Idle Twitch] --(on succeeded, goto next state)-->
    Feed On Ground [MA Zombie Feed On Ground] --(on succeeded, goto next state)-->
    Shamble Wander [MA Zombie Slow Shamble Wander] --(on succeeded, goto Idle Twitch).
    Dormant transitions (On Tick): Enum Compare(AngerState == Suspicious) -> Suspicious;
    Enum Compare(AngerState >= Hunting) -> Hunting.
 4. Suspicious children: Move To Stimulus [MA Zombie Move To Stimulus] --(on succeeded, next)-->
    Look Around [MA Zombie Look Around] --(on succeeded, goto Move To Stimulus).
    Transitions (On Tick): AngerState == Dormant -> Dormant; AngerState >= Hunting -> Hunting.
 5. Hunting children: Pursuit [MA Zombie Pursuit Target]
    --(on succeeded + Bool Compare(bTargetInAttackRange == true), priority High)--> Attack
    --(on succeeded + Bool Compare(bDoorBlocking == true))--> Bash Door;
    Bash Door [MA Zombie Bash Door] --(on succeeded, goto Pursuit)--;
    Attack [MA Zombie Attack Target] --(on succeeded, goto Pursuit).
    Transitions (On Tick): AngerState == Suspicious -> Suspicious; AngerState == Dormant -> Dormant.
 6. Bind every condition's Left input to the global evaluator's matching output (AngerState,
    bTargetInAttackRange, bDoorBlocking). The tasks need no bindings.
 7. Set the zombie pawn Blueprint's AIControllerClass to AMAZombieAIController.
"""


def main():
    asset = make_tree_asset()
    verify_code_side()
    if asset is not None:
        apply_schema(asset)
        built = try_build_tree(asset)
        unreal.EditorAssetLibrary.save_loaded_asset(asset)
        log(f"saved {ASSET_PATH} (programmatic tree: {'built' if built else 'NOT built, manual steps below'})")
    for line in MANUAL_STEPS.strip().splitlines():
        log(line)
    if warnings:
        log(f"done with {len(warnings)} warning(s) above")
    else:
        log("done")


if __name__ == "__main__" or "LIVE" in globals():
    main()
