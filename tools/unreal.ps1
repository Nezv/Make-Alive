# The grey street in Unreal. No window opens.
#   tools\unreal.ps1 -Build    the OLD fixed street: prepare its building models, then regenerate Content\Street, its map and
#                              Survivors from models\street, adding the street's props. The seeded city's content is
#                              kept (it has its own build: tools\city.ps1), as are Authored, Characters and Dice
#              -CleanAll    with -Build: delete everything in unreal\Content except Authored first (Characters and Dice
#                              too: -Hero and -Dice make them again)
#   tools\unreal.ps1 -Render   pictures into work\gated\S039\
#              -City        with -Build, -Night, -Render, -Check or -Package: the city in models\city (Barkhead, S132;
#                              tools\buildings.ps1 -City makes it) instead of the one street in models\street. Both are
#                              built as /Game/Maps/Street, so keep passing -City while the city is the one built.
#                              Its pictures go into work\gated\new_city\
#   tools\unreal.ps1 -Survivors  rig the survivors and bring them into unreal\Content (also part of -Build)
#   tools\unreal.ps1 -Play     the game in a window, from the editor's files (Nez presses it; agents never run it)
#   tools\unreal.ps1 -Compile  the game's code, for the editor (needed before -Build, -Check, -Render)
#   tools\unreal.ps1 -Check    no window: Start, then walk through every front door and into a wall
#   tools\unreal.ps1 -Package  the standalone game into %LOCALAPPDATA%\Programs\MakeAlive, checked, and the
#                              Desktop shortcut "Make Alive". The old one is replaced only if everything passes
#   tools\unreal.ps1 -Dice     the new-game screen's content (S104): clothes sewn on the MetaHuman woman, hairstyles,
#                              dirt; the man's too (S117; -DiceWho male|female for one). After -Hero, in the editor kept open; about 15 min the first time
#   tools\unreal.ps1 -CityLib  the building library (P287) into /Game/CityLib from models\library and the UMACityLibrary
#                              data asset; needs -Compile first (tools\unreal\city_library.py)
# Unreal is $env:UNREAL (the engine's folder), else the version named in unreal\MakeAlive.uproject (tools\exe_paths.py).
#   tools\unreal.ps1 -Hero     the hero woman (S099) built from tools\P256_SurvivorBodies_WaveThree\characters\hero_female.json, no window. Needs the Epic sign-in below
#              -HeroRender  with -HeroScript pool_sheet.py: the pictures of S100's generated people (needs the editor's ticks)
#              -HeroScript <file>  runs another script of tools\P256_SurvivorBodies_WaveThree\characters instead (probe_presets.py, build_pool.py, pool_sheet.py); env HERO_SPECS / HERO_STAGES / POOL_* go to it
#   tools\unreal.ps1 -HeroSignIn  ONCE, Nez presses it: opens the editor and Epic's login page. MetaHuman's face rig and textures come from Epic's cloud
#   tools\unreal.ps1 -Night    the night's plugins' content (the guns, the gun sounds, the scope's material) and the lighting into the Street map (also part of -Build)
#   tools\unreal.ps1 -PluginContent  only the plugins' content, no street (tools\city.ps1 uses it)
param([switch]$Compile, [switch]$Build, [switch]$Check, [switch]$Render, [switch]$Package, [switch]$Play, [switch]$Survivors, [switch]$Night, [switch]$Hero, [switch]$HeroSignIn, [string]$HeroScript = 'build_hero.py', [switch]$HeroRender, [switch]$Dice, [string]$DiceWho = 'both', [switch]$CleanAll, [switch]$City, [switch]$CityLib, [switch]$PluginContent)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$project = Join-Path $root 'unreal\MakeAlive.uproject'
$engine = & python (Join-Path $PSScriptRoot 'exe_paths.py') unreal
if ($LASTEXITCODE) { throw 'Unreal not found (tools\exe_paths.py)' }
$editor = Join-Path $engine 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
if (-not (Test-Path $editor)) { throw "Unreal not found at $engine (set `$env:UNREAL)" }
$log = Join-Path $root 'unreal\Saved\Logs\MakeAlive.log'
if (-not $Play) {   # the editor kept open (tools\unreal\live.py) closes: one Unreal at a time
    & python (Join-Path $PSScriptRoot 'unreal\live.py') stop
    if ($LASTEXITCODE) { throw 'The editor kept open would not close' }
}

function Invoke-Unreal([string[]]$more, [string]$proof) {
    $p = Start-Process -FilePath $editor -ArgumentList (@("`"$project`"") + $more + @('-unattended', '-nosplash', '-nopause', '-NoSound')) -NoNewWindow -PassThru -RedirectStandardOutput (Join-Path $root 'unreal\Saved\run.out')
    $null = $p.Handle
    $p.WaitForExit() # not -Wait: that also waits for helpers Unreal leaves running (its cache server)
    $lines = Get-Content $log
    $lines | Where-Object { $_ -match 'PROPS |STREET |TREES |SURVIVOR |HERO |MANNY |SHOT |NG |GUNSOUND|MAPLACE|RAINASSETS|NGBUILD|GW assets|CITYLIB |LogPython: Error|Fatal error' } | ForEach-Object { $_ -replace '^\[[^\]]*\]\[[^\]]*\]', '' }
    if (-not ($lines -match $proof)) { throw "Unreal run failed (exit $($p.ExitCode)); log: $log" }
}

New-Item -ItemType Directory -Force (Join-Path $root 'unreal\Saved') | Out-Null
if ($Play) {
    if (-not (Test-Path (Join-Path $root 'unreal\Content\Maps\Street.umap'))) { throw 'No street yet: tools\unreal.ps1 -Build' }
    Start-Process -FilePath (Join-Path $engine 'Engine\Binaries\Win64\UnrealEditor.exe') -ArgumentList "`"$project`"", '-game', '-windowed', '-ResX=1600', '-ResY=900'
}
# P272: -Check, -Render, -Night or -Package without -City while the city is the one built walked the one street's doors
# through the city (12-14: "b2611080 door, walked 140 cm", "b2711001 wall, walked 660 cm"). Unless -Build makes a new
# map, the built one decides: its building assets are named after the layout they came from (c2611_a01, ... for the city).
if (-not $City -and -not $Build -and -not $Play) {
    $builtDir = Join-Path $root 'unreal\Content\Street\Buildings'
    $cityJson = Join-Path $root 'models\city\city.json'
    if ((Test-Path $builtDir) -and (Test-Path $cityJson)) {
        $cityId = & python -c "import json, sys; print(json.load(open(sys.argv[1], encoding='utf-8'))['buildings'][0]['id'].split('_')[0])" $cityJson
        if ($cityId -and (Get-ChildItem $builtDir -Filter "$($cityId)_*" -ErrorAction SilentlyContinue)) {
            "The built map is the city ($cityId): as with -City"
            $City = [switch]$true
        }
    }
}
$streetDir = Join-Path $root $(if ($City) { 'models\city' } else { 'models\street' })
$streetJson = Join-Path $streetDir $(if ($City) { 'city.json' } else { 'street.json' })
$env:MA_STREET = $streetDir   # build_street.py, place.py, rooms.py and render.py read it

function Invoke-Check([string]$exe, [string[]]$first, [string]$logFile, [switch]$Watched) {
    # The editor's check runs in a window to be watched (CLAUDE.md); the packaged game's, just built, without one.
    $how = if ($Watched) { @('-fullscreen', '-ResX=1920', '-ResY=1080', '-ForceRes') } else { @('-nullrhi', '-unattended') }
    $more = $first + @("-MakeAliveCheck=`"$streetJson`"") + $how + @('-MATime=noon', '-benchmark', '-fps=60', '-nosplash', '-NoSound', "-abslog=`"$logFile`"")
    $p = if ($Watched) { Start-Process -FilePath $exe -ArgumentList $more -PassThru } else { Start-Process -FilePath $exe -ArgumentList $more -PassThru -WindowStyle Hidden }
    $null = $p.Handle
    if ($Watched) { & python (Join-Path $PSScriptRoot 'unreal\window.py') $p.Id }
    if (-not $p.WaitForExit(1200000)) { $p.Kill(); throw "Check hung; log: $logFile" }
    $lines = Get-Content $logFile
    $lines | Where-Object { $_ -match 'CHECK |Fatal error' } | ForEach-Object { $_ -replace '^.*LogMakeAlive: (Display: )?', '' }
    if (-not ($lines -match 'CHECK DONE: 0 failed')) { throw "Check failed; log: $logFile" }
}

# P307: the packaged game builds a seeded city at New Game, so its check is the city's own walk (MACityProbe.cpp: a
# door, a stair, a fire escape, a car, paths). The walk above follows one layout's json, which is not the city this game
# makes (12-15: seed 7's city walked with city.json's 2611 doors and stairs, 61 of 104 failed).
function Invoke-CityCheck([string]$exe, [string]$logFile) {
    $out = Join-Path $root 'unreal\Saved\citycheck'
    if (Test-Path $out) { Remove-Item -Recurse -Force $out }
    $more = @('-MAProbeNewGame', "-MACityProbe=`"$out`"", '-MACityProbeQuit', '-MASeed=2611', '-RenderOffScreen', '-ResX=1920', '-ResY=1080', '-ForceRes', '-unattended', '-nosplash', '-NoSound', "-abslog=`"$logFile`"")
    $p = Start-Process -FilePath $exe -ArgumentList $more -PassThru
    $null = $p.Handle
    if (-not $p.WaitForExit(900000)) { $p.Kill(); throw "City check hung; log: $logFile" }
    $lines = Get-Content $logFile
    $lines | Where-Object { $_ -match 'CITYRUNTIME summary|CITYGAMEPLAY summary|CITYPROBE (spawn|door|stair|climb|loot|nav)' } | ForEach-Object { $_ -replace '^.*LogTemp: (Display: |Warning: )?', '' }
    $wanted = [ordered]@{
        'every building from the library' = 'CITYRUNTIME summary .*grey_box=0 '
        'trees'                           = 'CITYRUNTIME summary .*tree_fallback=0 '
        'furniture meshes'                = 'CITYGAMEPLAY summary .*mesh_missing=0 '
        'ground under the survivor'       = 'CITYPROBE spawn: .*ground_hit=yes'
        'a door opens'                    = 'CITYPROBE door: .*interact=accepted'
        'a stair climbs'                  = 'CITYPROBE stair: .*=> CLIMBED'
        'a fire escape climbs'            = 'CITYPROBE climb: .*=> REACHED THE ROOF'
        'a car is searched'               = 'CITYPROBE loot: .*search=done'
        'zombie paths'                    = 'CITYPROBE nav final: .*full paths [1-9]'
    }
    $failed = @($wanted.Keys | Where-Object { -not ($lines -match $wanted[$_]) })
    if ($lines -match 'Fatal error') { $failed += 'a fatal error' }
    if ($failed) { throw "City check failed ($($failed -join ', ')); log: $logFile" }
    "CITY CHECK: passed"
}

# A finished editor can stay half-closed until a restart, keeping Live Coding's lock and its build files. With no editor
# really running there is nothing to protect: its files are renamed out of the way (Windows allows that) and the compiler
# is told not to look for the lock.
function Clear-StaleEditor {
    if (Get-Process UnrealEditor -ErrorAction SilentlyContinue | Where-Object { -not $_.HasExited }) { return @() }
    $built = (Join-Path $root 'unreal\Binaries\Win64'), (Join-Path $root 'unreal\Plugins\*\Binaries\Win64')
    Get-ChildItem ($built | ForEach-Object { "$_\*.stale" }) -ErrorAction SilentlyContinue | ForEach-Object { try { Remove-Item $_.FullName -Force -ErrorAction Stop } catch {} }
    Get-ChildItem ($built | ForEach-Object { "$_\*.dll" }) -ErrorAction SilentlyContinue | ForEach-Object {
        $file = $_.FullName   # in a catch, $_ is the error
        try { [IO.File]::Open($file, 'Open', 'ReadWrite').Dispose() }
        catch { Move-Item $file "$file.$(Get-Date -Format HHmmssfff).stale" }
    }
    return @('-NoHotReloadFromIDE')
}

if ($Compile) {
    $lock = @(Clear-StaleEditor)
    & (Join-Path $engine 'Engine\Build\BatchFiles\Build.bat') MakeAliveEditor Win64 Development "-Project=$project" -WaitMutex -NoUBA @lock   # UBA opens a port to the network: Windows would ask
    if ($LASTEXITCODE) { throw "Compile failed ($LASTEXITCODE)" }
}
if ($CityLib) {
    # P287: the baked building library into /Game/CityLib (models\library); the folder is remade from scratch.
    $content = Join-Path $root 'unreal\Content\CityLib'
    if (Test-Path $content) { Remove-Item -LiteralPath $content -Recurse -Force }
    $script = (Join-Path $PSScriptRoot 'unreal\city_library.py') -replace '\\', '/'
    # P370: the full editor, not a commandlet: the levels of detail need its mesh editor subsystem
    Invoke-Unreal @("-ExecutePythonScript=`"$script`"", '-RenderOffScreen') 'CITYLIB built'
}
if (($Build -or $Night) -and $City) {
    # Validate furniture against exported rooms before replacing any existing map assets.
    python (Join-Path $PSScriptRoot 'P242_City_WaveFour\buildings/check_population.py') $streetJson (Join-Path $root 'unreal/Saved/CityFurniture.json') --generate --built (Join-Path $streetDir 'street_build.json')
    if ($LASTEXITCODE) { throw 'City furniture validation failed' }
}
if ($Build) {
    # checked before anything is deleted
    $remake = "tools\buildings.ps1 $(if ($City) { '-City' } else { '-Street' })"
    if (-not (Test-Path $streetJson)) { throw "No $streetJson yet: $remake" }
    & python -c "import json, sys; sys.exit(any('placed' not in b for b in json.load(open(sys.argv[1], encoding='utf-8'))['buildings']))" $streetJson
    if ($LASTEXITCODE) { throw "$streetJson is out of date: $remake, then -Build again" }
    $blender = & (Join-Path $PSScriptRoot 'blender.ps1')
    & $blender -b --factory-startup --python-exit-code 1 --python (Join-Path $PSScriptRoot 'unreal\prep.py') -- $streetDir (Join-Path $root 'unreal\Source_models') | Select-String '^PREP done|^ROUTES|Error'
    if ($LASTEXITCODE) { throw 'Preparing the building models failed' }
    $content = Join-Path $root 'unreal\Content'
    if (Test-Path $content) {
        # Authored is made by hand and no script remakes it: never deleted
        Get-ChildItem -LiteralPath $content -Force | Where-Object {
            if ($CleanAll) { $_.Name -ne 'Authored' } else { $_.PSIsContainer -and $_.Name -in 'Street', 'Survivors' }
        } | ForEach-Object { Remove-Item -LiteralPath $_.FullName -Recurse -Force }
        # only the street's own map: the menu and the seeded city's map stay (tools\city.ps1 makes them)
        Get-ChildItem -Path (Join-Path $content 'Maps\Street*') -ErrorAction SilentlyContinue | Remove-Item -Recurse -Force
    }
    $script = (Join-Path $PSScriptRoot 'unreal\build_street.py') -replace '\\', '/'
    Invoke-Unreal @('-run=pythonscript', "-script=`"$script`"") 'STREET built'
}
if ($Build -or $Survivors) {
    # The survivors on the engine's own mannequin skeleton and animations (they ship with Unreal, in its Templates).
    $mannequins = Join-Path $root 'unreal\Content\Characters\Mannequins'
    if (-not (Test-Path $mannequins)) {
        New-Item -ItemType Directory -Force (Split-Path $mannequins) | Out-Null
        Copy-Item -Recurse (Join-Path $engine 'Templates\TemplateResources\High\Characters\Content\Mannequins') $mannequins
    }
    $made = Join-Path $root 'unreal\Source_models\survivors'
    $manny = Join-Path $made 'manny.fbx'
    if (-not (Test-Path $manny)) {
        $script = (Join-Path $PSScriptRoot 'P256_SurvivorBodies_WaveTwo\survivors\export_manny.py') -replace '\\', '/'
        Invoke-Unreal @('-run=pythonscript', "-script=`"$script`"", '-AllowCommandletRendering') 'MANNY exported' # exporting a skinned mesh needs the renderer
    }
    $blender = & (Join-Path $PSScriptRoot 'blender.ps1')
    $ErrorActionPreference = 'Continue' # Blender writes its deprecation warnings to stderr; only its exit code counts
    $out = & $blender -b --factory-startup --python-exit-code 1 --python (Join-Path $PSScriptRoot 'P256_SurvivorBodies_WaveTwo\survivors\rig.py') -- $manny $made 2>&1
    $ErrorActionPreference = 'Stop'
    if ($LASTEXITCODE) { $out | Select-Object -Last 20; throw 'Rigging the survivors failed (their faces: assets\bodies)' }
    $out | Select-String '^RIG '
    $script = (Join-Path $PSScriptRoot 'P256_SurvivorBodies_WaveTwo\survivors\import_survivors.py') -replace '\\', '/'
    $old = Join-Path $root 'unreal\Content\Survivors'
    if (Test-Path $old) { Remove-Item -Recurse -Force $old }
    Invoke-Unreal @('-run=pythonscript', "-script=`"$script`"") 'SURVIVOR built'
}
if ($Build -or $Night -or $PluginContent) {
    # The night's plugins (unreal\Plugins): the guns' models and materials, the gun sounds, and the lighting rig
    # placed in the Street map (that needs the full editor, drawn off screen, and a start-up script).
    $env:NIGHTGUNS_ROOT = $root
    $plugins = Join-Path $root 'unreal\Plugins'
    if (Test-Path (Join-Path $plugins 'NightGuns')) {
        Remove-Item -Recurse -Force (Join-Path $plugins 'NightGuns\Content') -ErrorAction SilentlyContinue
        $script = (Join-Path $PSScriptRoot 'P253_Weapons_WaveTwo\S095\build_content.py') -replace '\\', '/'
        Invoke-Unreal @('-run=pythonscript', "-script=`"$script`"") 'NG CONTENT built'
    }
    if (Test-Path (Join-Path $plugins 'MakeAliveScope')) {
        # The scope's eyepiece material (S091), made in its scratch project by tools\P253_Weapons_WaveThree\S091\run.py content
        $scopeContent = Join-Path $plugins 'MakeAliveScope\Content'
        New-Item -ItemType Directory -Force $scopeContent | Out-Null
        Copy-Item (Join-Path $root 'assets\scope\M_Scope.uasset') $scopeContent -Force
    }
    if (Test-Path (Join-Path $plugins 'GunSounds')) {
        $script = (Join-Path $PSScriptRoot 'P253_Weapons_WaveThree\S096\import_sounds.py') -replace '\\', '/'
        Invoke-Unreal @('-run=pythonscript', "-script=`"$script`"") 'GUNSOUND IMPORT DONE'
    }
    if (Test-Path (Join-Path $plugins 'GroundWater')) {
        # Ground water (S093): the materials, the parameter collection and the two maps the water is written into
        Remove-Item -Recurse -Force (Join-Path $plugins 'GroundWater\Content') -ErrorAction SilentlyContinue
        New-Item -ItemType Directory -Force (Join-Path $plugins 'GroundWater\Content') | Out-Null # the plugin's content mounts only if the folder exists at start
        $script = (Join-Path $PSScriptRoot 'P246_RainAndGlass_WaveOne\S093\build_assets.py') -replace '\\', '/'
        Invoke-Unreal @('-run=pythonscript', "-script=`"$script`"", '-AllowCommandletRendering') 'GW assets built'
    }
    if (Test-Path (Join-Path $plugins 'NightRain')) {
        # Rain (S094): its materials, parameter collection and the cover map's render target
        Remove-Item -Recurse -Force (Join-Path $plugins 'NightRain\Content') -ErrorAction SilentlyContinue # a commandlet cannot see the old assets, and creating one over them fails
        New-Item -ItemType Directory -Force (Join-Path $plugins 'NightRain\Content') | Out-Null # the plugin's content mounts only if the folder exists at start
        $script = (Join-Path $PSScriptRoot 'P246_RainAndGlass_WaveOne\S094\assets.py') -replace '\\', '/'
        # (F006's "M_RainStreak does not compile" was the word Pass, reserved in HLSL, as a variable name: fixed, so this step is fatal again)
        Invoke-Unreal @('-run=pythonscript', "-script=`"$script`"", '-AllowCommandletRendering') 'RAINASSETS done'
    }
    if (Test-Path (Join-Path $plugins 'NightGlass')) {
        # Glass (S092): the panes of windows and shop fronts (its gun materials stay unused in the game: NightGlass.Guns 0)
        Remove-Item -Recurse -Force (Join-Path $plugins 'NightGlass\Content') -ErrorAction SilentlyContinue
        New-Item -ItemType Directory -Force (Join-Path $plugins 'NightGlass\Content') | Out-Null
        $script = (Join-Path $PSScriptRoot 'P246_RainAndGlass_WaveOne\S092\build_assets.py') -replace '\\', '/'
        Invoke-Unreal @("-ExecCmds=`"py '$script'`"", '-RenderOffScreen') 'NGBUILD done'
    }
    if (($Build -or $Night) -and (Test-Path (Join-Path $plugins 'MALighting')) -and (Test-Path (Join-Path $root 'unreal\Content\Maps\Street.umap'))) {
        $py = Join-Path $root 'unreal\Content\Python'
        New-Item -ItemType Directory -Force $py | Out-Null
        Copy-Item (Join-Path $PSScriptRoot 'P245_Lighting_WaveOne\S089\init_unreal.py') $py -Force
        $env:MA_JOB = Join-Path $PSScriptRoot 'P245_Lighting_WaveOne\S089\place.py'
        try { Invoke-Unreal @('-RenderOffScreen') 'MAPLACE done' } finally { Remove-Item Env:MA_JOB; Remove-Item -Recurse -Force $py }
        if ($City -and -not ((Get-Content $log) -match 'TREES placed')) { throw "The city has no forest; log: $log" }
    }
    if (($Build -or $Night) -and (Test-Path (Join-Path $root 'unreal\Content\Maps\Street.umap'))) {
        # The generated city manifest or the original demonstration flat.
        $blender = & (Join-Path $PSScriptRoot 'blender.ps1')
        & $blender -b --factory-startup --python-exit-code 1 --python (Join-Path $PSScriptRoot 'unreal\props_join.py') -- (Join-Path $root 'assets\props') (Join-Path $root 'unreal\Source_models\props') | Select-String '^JOIN |Error'
        $script = (Join-Path $PSScriptRoot 'unreal\rooms.py') -replace '\\', '/'
        Invoke-Unreal @('-run=pythonscript', "-script=`"$script`"") 'PROPS built'
    }
}
if ($Check) {
    Invoke-Check (Join-Path $engine 'Engine\Binaries\Win64\UnrealEditor.exe') @("`"$project`"", '-game') (Join-Path $root 'unreal\Saved\check.log') -Watched
}
if ($Render) {
    $script = (Join-Path $PSScriptRoot 'unreal\render.py') -replace '\\', '/'
    Invoke-Unreal @("-ExecCmds=`"py '$script'`"", '-RenderOffScreen') $(if ($City) { 'SHOT 6_overview' } else { 'SHOT 5_overview' })
}
if ($Package) {
    $home_ = Join-Path $env:LOCALAPPDATA 'Programs\MakeAlive'
    $next = "$home_.next"
    if (Test-Path $next) { Remove-Item -Recurse -Force $next }
    # The cook can die in Mutable's own task queue ("!HasWork()", Pipe.h; seen on 5.8 and 5.9): a matter of timing, and what is
    # cooked and compiled by then is kept, so it gets a second go.
    $uatArgs = @('BuildCookRun', "-project=$project", '-platform=Win64', '-clientconfig=Development', '-cook', '-stage', '-pak', '-archive', "-archivedirectory=$next", '-nodebuginfo', '-unattended', "-ubtargs=$((@('-NoUBA') + @(Clear-StaleEditor)) -join ' ')", '-utf8output')
    $uatLog = Join-Path $root 'unreal\Saved\package.log'
    foreach ($code in '-build', '-skipbuild') {
        $ErrorActionPreference = 'Continue'   # a line on stderr is not an error of this script
        & (Join-Path $engine 'Engine\Build\BatchFiles\RunUAT.bat') @uatArgs $code 2>&1 | ForEach-Object { "$_" } | Tee-Object -FilePath $uatLog
        $failed = $LASTEXITCODE
        $ErrorActionPreference = 'Stop'
        if (-not $failed -or -not (Select-String -Path $uatLog -SimpleMatch '!HasWork()' -Quiet)) { break }
        'MUTABLE COOK CRASH: cooking again'
    }
    if ($failed) { throw "Packaging failed ($failed)" }
    $exe = Join-Path $next 'Windows\MakeAlive\Binaries\Win64\MakeAlive.exe'
    $checkLog = Join-Path $root 'unreal\Saved\check_packaged.log'
    if (Select-String (Join-Path $root 'unreal\Config\DefaultGame.ini') -Pattern '^\s*bRuntimeCity\s*=\s*True' -Quiet) { Invoke-CityCheck $exe $checkLog }
    else { Invoke-Check $exe @() $checkLog }
    # The game as Nez will see it, drawn off screen: the menu and the first view.
    $shots = Join-Path $root 'work\gated\S038'
    New-Item -ItemType Directory -Force $shots | Out-Null
    $p = Start-Process -FilePath $exe -ArgumentList "-MakeAliveShots=`"$shots`"", '-MASeed=7', '-MACitySeed=2611', '-RenderOffScreen', '-ResX=1920', '-ResY=1080', '-ForceRes', '-unattended', '-nosplash', '-NoSound', "-abslog=`"$(Join-Path $root 'unreal\Saved\shots.log')`"" -PassThru
    if (-not $p.WaitForExit(600000)) { $p.Kill(); throw 'The pictures run hung' }
    # A cold machine can reach the shot timer with the loading screen still up.
    $loading = $false
    $timedOut = $false
    foreach ($line in (Get-Content (Join-Path $root 'unreal\Saved\shots.log'))) {
        if ($line -match 'LOADING waiting ') { $loading = $true }
        if ($line -match 'LOADING TIMEOUT ') { $timedOut = $true }
        if ($line -match 'LOADING done ') { $loading = $false }
        if ($line -match 'SHOT street,' -and ($loading -or $timedOut)) {
            Write-Warning 'Discard the street timing. Loading was unfinished or timed out.'
        } elseif ($line -match 'SHOT ') {
            $line -replace '^.*LogMakeAlive: (Display: )?', ''
        }
    }
    $close = Join-Path $root 'work\gated\S029\ingame'
    New-Item -ItemType Directory -Force $close | Out-Null
    Get-ChildItem $shots -Filter 'survivors_*.png' | Move-Item -Destination $close -Force
    $mine = Join-Path $root 'work\gated\S064'
    New-Item -ItemType Directory -Force $mine | Out-Null
    Get-ChildItem $shots -Filter 'player_*.png' | Move-Item -Destination $mine -Force
    $new = Join-Path $root 'work\gated\S104'
    New-Item -ItemType Directory -Force $new | Out-Null
    Get-ChildItem $shots -Filter 'dice.png' | Move-Item -Destination $new -Force
    if (Get-Process MakeAlive -ErrorAction SilentlyContinue) { throw "Make Alive is running: close it, then rename $next to $home_" }
    if (Test-Path $home_) { Remove-Item -Recurse -Force $home_ }
    # A just-closed game can hold its folder for a few seconds (12-15: access denied, no process left a moment later).
    for ($try = 1; ; $try++) {
        try { Rename-Item $next $home_ -ErrorAction Stop; break }
        catch { if ($try -ge 30) { throw }; Start-Sleep -Seconds 2 }
    }
    $shell = New-Object -ComObject WScript.Shell
    $link = $shell.CreateShortcut((Join-Path ([Environment]::GetFolderPath('Desktop')) 'Make Alive.lnk'))
    $link.TargetPath = Join-Path $home_ 'Windows\MakeAlive.exe'
    $link.WorkingDirectory = Join-Path $home_ 'Windows'
    $link.Save()
    "Packaged: $home_ and the Desktop shortcut"
}
if ($Dice) {
    # Her, then him (S117: DICE_WHO=male; his files are *_male / /Game/Dice/Male). `-DiceWho female` or `male` does one.
    $live = Join-Path $PSScriptRoot 'unreal\live.py'
    $scripts = Join-Path $PSScriptRoot 'P258_Clothes_WaveThree\characters\dice'
    $blender = & (Join-Path $PSScriptRoot 'blender.ps1')
    # S118: first the fabrics of wave 2's clothes, the same for both (tiles by script, then the material and its instances):
    # the wave 2 jeans' material (setup.py) is a child of M_Garment
    & python (Join-Path $PSScriptRoot 'P258_Clothes_WaveThree\characters\garments\fabric\make.py')
    if ($LASTEXITCODE) { throw 'The fabric tiles failed' }
    & python $live run (Join-Path $scripts 'fabrics.py')
    if ($LASTEXITCODE) { throw 'Putting the fabrics into the game failed' }
    foreach ($who in @('female', 'male')) {
        if ($DiceWho -ne 'both' -and $DiceWho -ne $who) { continue }
        $env:DICE_WHO = $who
        $made = if ($who -eq 'male') { 'models\dice_male' } else { 'models\dice' }
        $src = if ($who -eq 'male') { 'unreal\Source_models\dice_male' } else { 'unreal\Source_models\dice' }
        & python $live run (Join-Path $scripts 'export_hero.py') "DICE_WHO=$who"
        if ($LASTEXITCODE) { throw "Export failed for $who (is the character built: -Hero?)" }
        & python (Join-Path $scripts 'sew.py')
        if ($LASTEXITCODE) { throw "Sewing the $who's clothes failed" }
        # S118: wave 2's inner tops are shaped from the body, and dress.py takes them in place of the sewn ones
        $ErrorActionPreference = 'Continue'
        $out = & $blender -b --factory-startup --python-exit-code 1 --python (Join-Path $scripts 'tops.py') -- (Join-Path $root $made) 2>&1
        $ErrorActionPreference = 'Stop'
        if ($LASTEXITCODE) { $out | Select-Object -Last 20; throw "Shaping the $who's tops failed" }
        $out | Select-String '^TOPS '
        $ErrorActionPreference = 'Continue'
        $out = & $blender -b --factory-startup --python-exit-code 1 --python (Join-Path $scripts 'dress.py') -- (Join-Path $root $made) (Join-Path $root $src) 2>&1
        $ErrorActionPreference = 'Stop'
        if ($LASTEXITCODE) { $out | Select-Object -Last 20; throw "Weighting the $who's clothes failed" }
        $out | Select-String '^DRESS '
        & python $live run (Join-Path $scripts 'setup.py') "DICE_WHO=$who"
        if ($LASTEXITCODE) { throw "Putting the $who content into the game failed" }
    }
    Remove-Item Env:DICE_WHO -ErrorAction SilentlyContinue
}
if ($HeroSignIn) {
    $script = (Join-Path $PSScriptRoot 'P256_SurvivorBodies_WaveThree\characters\signin.py') -replace '\\', '/'
    $p = Start-Process -FilePath (Join-Path $engine 'Engine\Binaries\Win64\UnrealEditor.exe') -ArgumentList "`"$project`"", "-ExecutePythonScript=`"$script`"", '-nosplash' -PassThru
    $null = $p.Handle
    $p.WaitForExit()
    Get-Content $log | Where-Object { $_ -match 'LogMetaHumanAuth|HERO |Error: .*(Login|Auto-Rigging)' } | ForEach-Object { $_ -replace '^\[[^\]]*\]\[[^\]]*\]', '' }
}
if ($Hero) {
    # With no saved sign-in the run fails at once (-NoMetaHumanAccountPortalLoginFallback) instead of opening a browser page.
    $script = (Join-Path $PSScriptRoot "P256_SurvivorBodies_WaveThree\characters\$HeroScript") -replace '\\', '/'
    if ($HeroRender) {   # a script that draws (pool_sheet.py): needs the editor's ticks, not the commandlet's
        Invoke-Unreal @("-ExecCmds=`"py '$script'`"", '-RenderOffScreen', '-NoMetaHumanAccountPortalLoginFallback') 'SHEET done'
    } else {
    Invoke-Unreal @('-run=pythonscript', "-script=`"$script`"", '-AllowCommandletRendering', '-NoMetaHumanAccountPortalLoginFallback') 'HERO done'
    }
}
