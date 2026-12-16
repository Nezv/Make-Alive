# The one command for the procedural buildings (S011). No window opens: Blender runs in the background,
# a file check.
#
#   tools\buildings.ps1                        the sheet: 15 buildings across the categories on one block,
#                                              exported to models\buildings\, rendered to
#                                              work\gated\buildings\S011\, each .glb checked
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
#                                              every .glb checked for its collision. With -Seed:
#                                              that seed's street, else the one in models\street\street.json
#                                              A building whose spec and module code are unchanged comes from the
#                                              cache (.ws\cache\street, tools\P242_City_WaveFour\buildings\street_cache.py);
#                                              -Fresh builds all of them again. -Check never uses the cache.
#   tools\buildings.ps1 -Street -Only b2711001  build just that building (id or seed) of the street in
#                                              models\street\street.json; the others stay as they are
#   tools\buildings.ps1 -City -Seed 2611      the city (S132): writes models\city\city.json (city_layout.py) and its
#                                              plan (work\gated\new_city), then builds only the unique
#                                              archetypes into models\city\ (c2611_a01.glb ...), cached like -Street.
#                                              -Check and -Only work as with -Street (-City -Only c2611_a03)
#   tools\buildings.ps1 -Library              P285: writes models\library\library.json (library.py), bakes every
#                                              library entry into models\library\<id>.glb with its <id>.json sidecar
#                                              (collision, rooms, stairs, fire escape, furniture), cached like -Street.
#                                              -Check only checks what is there; -Fresh builds all again.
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
    [switch]$City,
    # -WorldCity -Seed 2611 builds a rolled settlement for tools/unreal.ps1 -Build -City.
    [switch]$WorldCity,
    # -Library builds models\library (P285).
    [switch]$Library,
    [string]$Only = '',
    [switch]$Fresh,
    [string[]]$Views = @()
)
$ErrorActionPreference = 'Stop'
if ($WorldCity) {
    if ($Only) { throw 'Use -City -Only to rebuild one archetype from the existing layout.' }
    if ($Check -and -not $PSBoundParameters.ContainsKey('Seed')) { throw 'Supply -Seed to check a new world city, or use -City -Check for the current layout.' }
    $City = $true
}
$root = Split-Path -Parent $PSScriptRoot
$build = Join-Path $PSScriptRoot 'P242_City_WaveFour\buildings\build.py'
$render = Join-Path $PSScriptRoot 'P242_City_WaveFour\buildings\render.py'
$blender = & (Join-Path $PSScriptRoot 'blender.ps1')
if ($Street -and $City) { throw '-Street and -City do not go together: one builds models\street, the other models\city.' }
if ($Only) {
    if ($Check) { throw '-Only and -Check do not go together.' }
    if (-not $City -and -not $Library) { $Street = $true }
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

# Reads every .glb and counts its nodes; with -Collision each must carry walls, slabs, stairs and steps.
function Test-GlbLoads([string[]]$Files, [switch]$Collision) {
    $ErrorActionPreference = 'Continue'
    $pre = @()
    if ($Collision) { $pre = @('--collision') }
    python (Join-Path $PSScriptRoot 'P242_City_WaveFour\buildings\glb_load.py') @pre @Files | ForEach-Object { Write-Host $_ }
    return ($LASTEXITCODE -eq 0)
}

if ($Library) {
    if ($Street -or $City) { throw '-Library builds models\library only: leave -Street and -City out.' }
    $libDir = Join-Path $root 'models\library'
    $libJson = Join-Path $libDir 'library.json'
    $libScript = Join-Path $PSScriptRoot 'P242_City_WaveFour\buildings\library.py'
    $turn = Join-Path $PSScriptRoot 'night\turn.py'
    python $libScript make --out $libJson
    if ($LASTEXITCODE -ne 0) { throw 'library make failed' }
    if ($Check) {
        python $libScript check --library $libJson
        exit $LASTEXITCODE
    }
    $stage = Join-Path $work 'library_stage'
    if (Test-Path $stage) { Remove-Item $stage -Force -Recurse }
    New-Item -ItemType Directory -Force $stage | Out-Null
    $specs = Join-Path $stage 'library_street.json'
    python $libScript specs --library $libJson --out $specs
    if ($LASTEXITCODE -ne 0) { throw 'library specs failed' }
    $cache = Join-Path $PSScriptRoot 'P242_City_WaveFour\buildings\street_cache.py'
    $plan = @('plan', '--street', $specs, '--work', $stage, '--blender', $blender)
    if ($Only) { $plan += @('--only', $Only) }
    if ($Fresh) { $plan += '--fresh' }
    python -B $cache @plan
    if ($LASTEXITCODE -ne 0) { exit 1 }
    $todo = "$(Get-Content (Join-Path $stage 'todo.txt') -Raw)".Trim()
    $built = 0
    if ($todo) {
        $built = @($todo -split ',').Count
        $largs = @('--street', $specs, '--seed', '0', '--only', $todo, '--export', $stage, '--tag', 'street_build',
                   '--hash', (Join-Path $stage 'hash.json'))
        $log = Join-Path $work 'library.log'
        $ErrorActionPreference = 'Continue'
        & python $turn -- $blender -b --factory-startup --python-exit-code 1 --python $build -- @largs |
            Tee-Object -FilePath $log |
            Where-Object { $_ -match '^(MODULES|BUILT|BUDGET|  NOTE|EXPORTED|HASHED|RENDERED|MODULE FAILURES|  \w+\.py on|DONE|!!|Traceback|  File |\w*Error)' } |
            ForEach-Object { Write-Host $_ }
        $ErrorActionPreference = 'Stop'
        if ($LASTEXITCODE -ne 0) { throw "Blender stopped with code $LASTEXITCODE. The whole log: $log" }
        if (Select-String -Path $log -Pattern '^!!') { throw "Blender reported failures. The whole log: $log" }
        $loads = Test-GlbLoads @($todo -split ',' | ForEach-Object { Join-Path $stage "$_.glb" }) -Collision
        if (-not $loads) { throw 'The library .glb files failed the check: models\library is left as it was.' }
    }
    python -B $libScript finish --work $stage --library $libJson --dest $libDir
    if ($LASTEXITCODE -ne 0) { exit 1 }
    $silog = Join-Path $work 'library_sidecars.log'
    $ErrorActionPreference = 'Continue'
    & python $turn -- $blender -b --factory-startup --python-exit-code 1 --python $libScript -- sidecars --library $libJson --dest $libDir |
        Tee-Object -FilePath $silog |
        Where-Object { $_ -match '^(SIDECAR|SIDECARS|!!|Traceback|  File |\w*Error)' } |
        ForEach-Object { Write-Host $_ }
    $ErrorActionPreference = 'Stop'
    if ($LASTEXITCODE -ne 0) { throw "Sidecars stopped with code $LASTEXITCODE. The whole log: $silog" }
    python $libScript check --library $libJson
    if ($LASTEXITCODE -ne 0) { exit 1 }
    Write-Host ("library: {0} built now, {1} entries checked" -f $built, @((Get-Content $libJson -Raw | ConvertFrom-Json).entries).Count)
    exit 0
}

$what = @('--seed', "$Seed")
if ($Count -gt 0) { $what += @('--count', "$Count") }
if ($Sector) { $what += @('--sector', $Sector) }
if ($Use) { $what += @('--use', $Use) }
if ($Size -gt 0) { $what += @('--size', "$Size") }
if ($Fixtures) { $what += '--fixtures' }

if ($Street -or $City) {
    # -City runs the same flow on models\city\city.json: only its unique archetypes are built
    $name = $(if ($City) { 'city' } else { 'street' })
    $streetDir = Join-Path $root "models\$name"
    $streetJson = Join-Path $streetDir "$name.json"
    if ($Check -and $PSBoundParameters.ContainsKey('Seed')) { $streetJson = Join-Path $work "${name}_seed$Seed.json" }
    elseif ($Check) { $Seed = (Get-Content $streetJson -Raw | ConvertFrom-Json).seed }
    elseif (-not $PSBoundParameters.ContainsKey('Seed')) { $Seed = 2611 }
    $keep = ($Check -and -not $PSBoundParameters.ContainsKey('Seed')) -or ($Only -and (Test-Path $streetJson))
    if ($keep -and $Only -and $PSBoundParameters.ContainsKey('Seed') -and $Seed -ne (Get-Content $streetJson -Raw | ConvertFrom-Json).seed) {
        throw "-Only builds a building of the street in $streetJson, which has another seed. Leave -Seed out, or build that street first."
    }
    if ($keep -and $Only) { $Seed = (Get-Content $streetJson -Raw | ConvertFrom-Json).seed }
    if (-not $keep -and $City) {
        New-Item -ItemType Directory -Force (Split-Path -Parent $streetJson) | Out-Null
        if ($WorldCity) {
            $candidate = Join-Path $work "rolled_city_$Seed.json"
            python (Join-Path $PSScriptRoot 'P242_City_WaveFour\world\city_gen.py') --seed $Seed --check --write $candidate
            if ($LASTEXITCODE -ne 0) { throw 'World city validation failed' }
            Copy-Item -LiteralPath $candidate -Destination $streetJson
        } else {
            python (Join-Path $PSScriptRoot 'P242_City_WaveFour\buildings\city_layout.py') --seed $Seed --write $streetJson
            if ($LASTEXITCODE -ne 0) { throw 'city_layout failed' }
        }
        python (Join-Path $PSScriptRoot 'P242_City_WaveFour\buildings\city_plan.py') --json $streetJson --out (Join-Path $root 'work\gated\new_city')
        if ($LASTEXITCODE -ne 0) { throw 'city_plan failed' }
    } elseif (-not $keep) {
        python (Join-Path $PSScriptRoot 'P242_City_WaveFour\buildings\spec.py') --street --seed $Seed --write $streetJson | Out-Null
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
        Write-Host "== first build ($name, seed $Seed)"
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
        Write-Host '== The .glb files'
        $loads = Test-GlbLoads @(Get-ChildItem $glbs -Filter '*.glb' | ForEach-Object FullName) -Collision
        if ($differ.Count -or -not $loads -or -not $budget -or $budget.Line -match 'OVER') { Write-Host 'CHECK FAILED'; exit 1 }
        Write-Host 'CHECK PASSED'
        exit 0
    }
    $started = Get-Date
    $cache = Join-Path $PSScriptRoot 'P242_City_WaveFour\buildings\street_cache.py'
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
        Write-Host '== The .glb files'
        # only what was just built: the cached ones loaded when they were made
        $loads = Test-GlbLoads @($todo -split ',' | ForEach-Object { Join-Path $stage "$_.glb" }) -Collision
        if (-not $loads) { Write-Host "They failed the check: models\$name is left as it was."; exit 1 }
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
    Write-Host '== The .glb files'
    $loads = Test-GlbLoads @(Get-ChildItem $glbs -Filter '*.glb' | ForEach-Object FullName)
    if ($differ.Count -or -not $loads) { Write-Host 'CHECK FAILED'; exit 1 }
    Write-Host 'CHECK PASSED'
    exit 0
}

$models = Join-Path $root 'models\buildings'
New-Item -ItemType Directory -Force $models | Out-Null
if ($tag -eq 'sheet') {
    $out = Join-Path $root 'work\gated\buildings\S011'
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
Write-Host '== The .glb files'
$index = Get-Content (Join-Path $models "$tag.json") -Raw | ConvertFrom-Json
$loads = Test-GlbLoads @($index.buildings | ForEach-Object { Join-Path $models $_.glb })
$fell = Select-String -Path (Join-Path $work "$tag.log") -Pattern '^MODULE FAILURES|import failed'
if ($fell) { Write-Host "WARNING: a module failed and a stand-in took its place. See $(Join-Path $work "$tag.log")" }
Write-Host ("{0} buildings in {1:N0} s. Models: {2}" -f @($index.buildings).Count, ((Get-Date) - $started).TotalSeconds, $models)
if (-not $NoRender) { Write-Host "Pictures: $out" }
if (-not $loads) { exit 1 }
