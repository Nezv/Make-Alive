# The one command for the procedural buildings (S011). No window opens: Blender runs in the background,
# Godot headless.
#
#   tools\buildings.ps1                        the sheet: 15 buildings across the categories on one block,
#                                              exported to models\buildings\, rendered to
#                                              library\gated\buildings\S011\, each .glb loaded by Godot
#   tools\buildings.ps1 -Seed 7                the same sheet from another seed (pictures in renders\buildings\)
#   tools\buildings.ps1 -Seed 7 -Count 8       a block of 8 along one street
#   tools\buildings.ps1 -Seed 7 -Count 1 -Sector old_town -Use mixed -Size 3     one building
#   tools\buildings.ps1 -Check                 same seed twice gives identical meshes, and every .glb loads
#   tools\buildings.ps1 -Fixtures              the three hand-written specs
#   -NoRender: build and export only.   -Views aerial,street: only those pictures.
#   tools\buildings.ps1 -Street -Seed 2611    the game's street (S012/S013): writes models\street\street.json from
#                                              the seed, builds every building with its collision meshes and
#                                              exports one .glb each to models\street\ (no pictures)
#   tools\buildings.ps1 -Street -Check        the street built twice (same meshes?), the triangle budget, and
#                                              every .glb loaded by Godot with its collision shapes. With -Seed:
#                                              that seed's street, else the one in models\street\street.json
#                                              A building whose spec and module code are unchanged comes from the
#                                              cache (.ws\cache\street, tools\buildings\street_cache.py);
#                                              -Fresh builds all of them again. -Check never uses the cache.
#   tools\buildings.ps1 -Street -Only b2711001  build just that building (id or seed) of the street in
#                                              models\street\street.json; the others stay as they are
param(
    [int]$Seed = 1,
    [int]$Count = 0,
    [ValidateSet('', 'old_town', 'centre', 'modern', 'suburb', 'industrial')][string]$Sector = '',
    [ValidateSet('', 'residential', 'commercial', 'mixed')][string]$Use = '',
    [ValidateRange(0, 5)][int]$Size = 0,
    [switch]$Check,
    [switch]$Fixtures,
    [switch]$NoRender,
    [switch]$Street,
    [string]$Only = '',
    [switch]$Fresh,
    [string[]]$Views = @()
)
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$build = Join-Path $PSScriptRoot 'buildings\build.py'
$render = Join-Path $PSScriptRoot 'buildings\render.py'
$blender = & (Join-Path $PSScriptRoot 'blender.ps1')
if ($Only) {
    if ($Check) { throw '-Only and -Check do not go together.' }
    $Street = $true
}
$work = Join-Path $env:TEMP 'ma_buildings'
# each worktree has a scratch folder of its own, so two of them can build at once
if ((Split-Path -Leaf (Split-Path -Parent $root)) -eq '.worktrees') { $work += '_' + (Split-Path -Leaf $root) }
New-Item -ItemType Directory -Force $work | Out-Null

function Invoke-Blender([string]$Name, [string[]]$Rest) {
    $log = Join-Path $work "$Name.log"
    $ErrorActionPreference = 'Continue'
    & $blender -b --factory-startup --python-exit-code 1 --python $build -- @Rest |
        Tee-Object -FilePath $log |
        Where-Object { $_ -match '^(MODULES|BUILT|BUDGET|  NOTE|EXPORTED|HASHED|RENDERED|MODULE FAILURES|  \w+\.py on|DONE|!!|Traceback|  File |\w*Error)' } |
        ForEach-Object { Write-Host $_ }
    if ($LASTEXITCODE -ne 0) { throw "Blender stopped with code $LASTEXITCODE. The whole log: $log" }
}

# Opens every .glb in Godot with a script that only loads it and counts its nodes. A throwaway project,
# so the game's own import cache is never touched.
function Test-GlbLoads([string[]]$Files, [switch]$Collision) {
    $godot = & (Join-Path $PSScriptRoot 'godot.ps1')
    $project = Join-Path $work 'loadcheck'
    New-Item -ItemType Directory -Force $project | Out-Null
    Set-Content -Encoding ascii (Join-Path $project 'project.godot') "config_version=5`n`n[application]`nconfig/name=`"loadcheck`""
    Set-Content -Encoding ascii (Join-Path $project 'load.gd') @'
extends SceneTree

func _count(node: Node) -> int:
    var n := 1
    for child in node.get_children():
        n += _count(child)
    return n

func _colliders(node: Node, out: Array) -> void:
    if node is MeshInstance3D and String(node.name).ends_with("-colonly"):
        var shape: ConcavePolygonShape3D = node.mesh.create_trimesh_shape() if node.mesh else null
        if shape and shape.get_faces().size() > 0:
            out.append([String(node.name), shape.get_faces().size() / 3])
    for child in node.get_children():
        _colliders(child, out)

func _init() -> void:
    var failed := 0
    var files := OS.get_cmdline_user_args()
    var need := files.size() > 0 and files[0] == "--collision"
    if need:
        files = files.slice(1)
    for path in files:
        var doc := GLTFDocument.new()
        var state := GLTFState.new()
        var err := doc.append_from_file(path, state)
        var scene: Node = doc.generate_scene(state) if err == OK else null
        if scene == null:
            print("FAIL ", path.get_file(), " error ", err)
            failed += 1
            continue
        var cols := []
        _colliders(scene, cols)
        var groups := cols.map(func(c: Array) -> String: return c[0].get_slice("_col_", 1).get_slice("-", 0))
        var faces := 0
        for c in cols:
            faces += c[1]
        print("LOADED ", path.get_file(), " nodes=", _count(scene), " collision=", ",".join(groups), " (", faces, " triangles)")
        if need and not (groups.has("walls") and groups.has("slabs") and groups.has("stairs") and groups.has("steps")):
            print("FAIL ", path.get_file(), " has no full collision")
            failed += 1
        scene.free()
    print("GODOT loaded ", files.size() - failed, " of ", files.size())
    quit(1 if failed else 0)
'@
    $ErrorActionPreference = 'Continue'
    $pre = @()
    if ($Collision) { $pre = @('--collision') }
    & $godot --headless --path $project --script res://load.gd -- @pre @Files |
        Where-Object { $_ -match '^(LOADED|FAIL|GODOT|SCRIPT ERROR|ERROR)' } | ForEach-Object { Write-Host $_ }
    return ($LASTEXITCODE -eq 0)
}

$what = @('--seed', "$Seed")
if ($Count -gt 0) { $what += @('--count', "$Count") }
if ($Sector) { $what += @('--sector', $Sector) }
if ($Use) { $what += @('--use', $Use) }
if ($Size -gt 0) { $what += @('--size', "$Size") }
if ($Fixtures) { $what += '--fixtures' }

if ($Street) {
    $streetDir = Join-Path $root 'models\street'
    $streetJson = Join-Path $streetDir 'street.json'
    if ($Check -and $PSBoundParameters.ContainsKey('Seed')) { $streetJson = Join-Path $work "street_seed$Seed.json" }
    elseif ($Check) { $Seed = (Get-Content $streetJson -Raw | ConvertFrom-Json).seed }
    elseif (-not $PSBoundParameters.ContainsKey('Seed')) { $Seed = 2611 }
    $keep = ($Check -and -not $PSBoundParameters.ContainsKey('Seed')) -or ($Only -and (Test-Path $streetJson))
    if ($keep -and $Only -and $PSBoundParameters.ContainsKey('Seed') -and $Seed -ne (Get-Content $streetJson -Raw | ConvertFrom-Json).seed) {
        throw "-Only builds a building of the street in $streetJson, which has another seed. Leave -Seed out, or build that street first."
    }
    if ($keep -and $Only) { $Seed = (Get-Content $streetJson -Raw | ConvertFrom-Json).seed }
    if (-not $keep) {
        python (Join-Path $PSScriptRoot 'buildings\spec.py') --street --seed $Seed --write $streetJson | Out-Null
        if ($LASTEXITCODE -ne 0) { throw 'make_street failed' }
    }
    $what = @('--street', $streetJson, '--seed', "$Seed")
    $sargs = $what + @('--strict')
    if ($Check) {
        $first = Join-Path $work 'street_first.json'
        $second = Join-Path $work 'street_second.json'
        $glbs = Join-Path $work 'street_glb'
        if (Test-Path $glbs) { Remove-Item (Join-Path $glbs '*') -Force -Recurse }
        $frozen = Join-Path $work 'check_modules'
        if (Test-Path $frozen) { Remove-Item $frozen -Force -Recurse }
        Copy-Item (Join-Path $PSScriptRoot 'buildings') $frozen -Recurse
        $build = Join-Path $frozen 'build.py'
        Write-Host "== first build (street, seed $Seed)"
        Invoke-Blender 'street_check1' ($sargs + @('--hash', $first))
        Write-Host "== second build, a new Blender"
        Invoke-Blender 'street_check2' ($sargs + @('--hash', $second, '--export', $glbs, '--tag', 'street_build'))
        $a = Get-Content $first -Raw | ConvertFrom-Json
        $b = Get-Content $second -Raw | ConvertFrom-Json
        $ids = @($a.PSObject.Properties.Name)
        $differ = @($ids | Where-Object { $a.$_ -ne $b.$_ })
        if ($differ.Count) { Write-Host ("FAIL same seed, different meshes: " + ($differ -join ', ')) }
        else { Write-Host "SAME  $($ids.Count) buildings built twice from seed ${Seed}: identical meshes" }
        $budget = Select-String -Path (Join-Path $work 'street_check2.log') -Pattern '^BUDGET' | Select-Object -First 1
        Write-Host '== Godot, headless'
        $loads = Test-GlbLoads @(Get-ChildItem $glbs -Filter '*.glb' | ForEach-Object FullName) -Collision
        if ($differ.Count -or -not $loads -or -not $budget -or $budget.Line -match 'OVER') { Write-Host 'CHECK FAILED'; exit 1 }
        Write-Host 'CHECK PASSED'
        exit 0
    }
    $started = Get-Date
    $cache = Join-Path $PSScriptRoot 'buildings\street_cache.py'
    $stage = Join-Path $work 'street_stage'
    if (Test-Path $stage) { Remove-Item $stage -Force -Recurse }
    New-Item -ItemType Directory -Force $stage | Out-Null
    $plan = @('plan', '--street', $streetJson, '--work', $stage, '--blender', $blender)
    if ($Only) { $plan += @('--only', $Only) }
    if ($Fresh) { $plan += '--fresh' }
    python -B $cache @plan
    if ($LASTEXITCODE -ne 0) { exit 1 }
    $todo = "$(Get-Content (Join-Path $stage 'todo.txt') -Raw)".Trim()
    $built = 0
    if ($todo) {
        $built = @($todo -split ',').Count
        Invoke-Blender 'street' ($sargs + @('--only', $todo, '--export', $stage, '--tag', 'street_build', '--hash', (Join-Path $stage 'hash.json')))
        Write-Host '== Godot, headless'
        # only what was just built: the cached ones loaded when they were made
        $loads = Test-GlbLoads @($todo -split ',' | ForEach-Object { Join-Path $stage "$_.glb" }) -Collision
        if (-not $loads) { Write-Host 'Godot could not load them: models\street is left as it was.'; exit 1 }
    }
    python -B $cache finish --work $stage --dest $streetDir
    if ($LASTEXITCODE -ne 0) { exit 1 }
    Write-Host ("{0} built in {1:N1} s. Models: {2}" -f $built, ((Get-Date) - $started).TotalSeconds, $streetDir)
    exit 0
}

$custom = ($Count -gt 0) -or $Sector -or $Use -or ($Size -gt 0) -or $Fixtures
if ($Fixtures) { $tag = 'fixtures' }
elseif ($custom) { $tag = (@("seed$Seed", $(if ($Count -gt 1) { "x$Count" }), $Sector, $Use, $(if ($Size) { "size$Size" })) | Where-Object { $_ }) -join '_' }
elseif ($Seed -ne 1) { $tag = "sheet_seed$Seed" }
else { $tag = 'sheet' }

if ($Check) {
    $first = Join-Path $work 'first.json'
    $second = Join-Path $work 'second.json'
    $glbs = Join-Path $work 'check_glb'
    if (Test-Path $glbs) { Remove-Item (Join-Path $glbs '*') -Force -Recurse }
    # both builds from one frozen copy of the modules, so an edit made while this runs is not read as chance
    $frozen = Join-Path $work 'check_modules'
    if (Test-Path $frozen) { Remove-Item $frozen -Force -Recurse }
    Copy-Item (Join-Path $PSScriptRoot 'buildings') $frozen -Recurse
    $build = Join-Path $frozen 'build.py'
    Write-Host "== first build ($tag)"
    Invoke-Blender 'check1' ($what + @('--strict', '--hash', $first))
    Write-Host "== second build, a new Blender"
    Invoke-Blender 'check2' ($what + @('--strict', '--hash', $second, '--export', $glbs))
    $a = Get-Content $first -Raw | ConvertFrom-Json
    $b = Get-Content $second -Raw | ConvertFrom-Json
    $ids = @($a.PSObject.Properties.Name)
    $differ = @($ids | Where-Object { $a.$_ -ne $b.$_ })
    if ($ids.Count -ne @($b.PSObject.Properties.Name).Count) { $differ += 'the number of buildings' }
    if ($differ.Count) { Write-Host ("FAIL same seed, different meshes: " + ($differ -join ', ')) }
    else { Write-Host "SAME  $($ids.Count) buildings built twice from seed ${Seed}: identical meshes" }
    Write-Host '== Godot, headless'
    $loads = Test-GlbLoads @(Get-ChildItem $glbs -Filter '*.glb' | ForEach-Object FullName)
    if ($differ.Count -or -not $loads) { Write-Host 'CHECK FAILED'; exit 1 }
    Write-Host 'CHECK PASSED'
    exit 0
}

$models = Join-Path $root 'models\buildings'
New-Item -ItemType Directory -Force $models | Out-Null
if ($tag -eq 'sheet') {
    $out = Join-Path $root 'library\gated\buildings\S011'
    # the folder holds exactly the sheet's buildings: older exports go first
    Get-ChildItem $models -File | Where-Object { $_.Extension -in '.glb', '.json' } | Remove-Item -Force
} else {
    $out = Join-Path $root "renders\buildings\$tag"
}
$arguments = $what + @('--export', $models, '--tag', $tag)
if (-not $NoRender) {
    New-Item -ItemType Directory -Force $out | Out-Null
    $arguments += @('--render', $out)
    if ($Views.Count) { $arguments += @('--views', ($Views -join ',')) }
}
$started = Get-Date
Invoke-Blender $tag $arguments
if (-not $NoRender) {
    python $render --compose $out
    if ($LASTEXITCODE -ne 0) { throw 'The sheet could not be put together (python with Pillow).' }
}
Write-Host '== Godot, headless'
$index = Get-Content (Join-Path $models "$tag.json") -Raw | ConvertFrom-Json
$loads = Test-GlbLoads @($index.buildings | ForEach-Object { Join-Path $models $_.glb })
$fell = Select-String -Path (Join-Path $work "$tag.log") -Pattern '^MODULE FAILURES|import failed'
if ($fell) { Write-Host "WARNING: a module failed and a stand-in took its place. See $(Join-Path $work "$tag.log")" }
Write-Host ("{0} buildings in {1:N0} s. Models: {2}" -f @($index.buildings).Count, ((Get-Date) - $started).TotalSeconds, $models)
if (-not $NoRender) { Write-Host "Pictures: $out" }
if (-not $loads) { exit 1 }
