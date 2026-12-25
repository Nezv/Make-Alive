# The seeded city's own build (P312): everything the game needs to make a city at New Game. Nothing here reads or needs
# the old fixed street. The C++ must be compiled first (tools\unreal.ps1 -Compile).
#   tools\city.ps1                  every step, in order
#   tools\city.ps1 -Only kit,maps   only these (same order)
# Steps: library (models\library, Blender, cached), buildings (/Game/CityLib), lighting (the rig's materials), plugins
# (guns, sounds, scope, water, rain, glass), vehicles, props (/Game/Props), kit (/Game/CityKit: trees, cover, barricade
# materials, water, the photo ground and grass clumps of city_land.py: textures by tools\P320_Ground_WaveOne\fetch.py), flags (the city's materials allowed on instances; added by itself after a step that makes materials),
# survivors, maps (Menu, RuntimeCity and the generator's inputs), audit (is every model there?).
# Run it through the one Unreal slot: python tools\night\turn.py --ue --no-watch -- powershell -File tools\city.ps1
# Not made here: the MetaHuman people and their clothes (tools\unreal.ps1 -Hero, -Dice: they need Nez's Epic sign-in).
param([string[]]$Only)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$project = Join-Path $root 'unreal\MakeAlive.uproject'
$engine = & python (Join-Path $PSScriptRoot 'exe_paths.py') unreal
if ($LASTEXITCODE) { throw 'Unreal not found (tools\exe_paths.py)' }
$editor = Join-Path $engine 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
if (-not (Test-Path $editor)) { throw "Unreal not found at $engine (set `$env:UNREAL)" }
$log = Join-Path $root 'unreal\Saved\Logs\MakeAlive.log'

$steps = 'library', 'buildings', 'lighting', 'plugins', 'vehicles', 'props', 'kit', 'flags', 'survivors', 'maps', 'audit'
$want = @($Only | ForEach-Object { $_ -split ',' } | Where-Object { $_ })
$unknown = @($want | Where-Object { $_ -notin $steps })
if ($unknown) { throw "No such step: $($unknown -join ', ') (steps: $($steps -join ', '))" }
if (-not $want) { $want = $steps }
# a material without the instanced-draw flag shows as Unreal's default one, and the steps that make them leave it off
if ($want | Where-Object { $_ -in 'buildings', 'plugins', 'vehicles', 'props', 'kit' }) { $want += 'flags' }

& python (Join-Path $PSScriptRoot 'unreal\live.py') stop   # the editor kept open closes: one Unreal at a time
if ($LASTEXITCODE) { throw 'The editor kept open would not close' }
New-Item -ItemType Directory -Force (Join-Path $root 'unreal\Saved') | Out-Null

# A script in the editor. -Full: the whole editor, drawn off screen (mesh editing needs it); else the commandlet.
function Invoke-Script([string]$script, [string]$proof, [switch]$Full) {
    $path = (Join-Path $PSScriptRoot $script) -replace '\\', '/'
    $how = if ($Full) { @("-ExecutePythonScript=`"$path`"", '-RenderOffScreen') } else { @('-run=pythonscript', "-script=`"$path`"", '-AllowCommandletRendering') }
    if (Test-Path $log) { Remove-Item -Force $log -ErrorAction SilentlyContinue }   # the proof must be this run's
    $p = Start-Process -FilePath $editor -ArgumentList (@("`"$project`"") + $how + @('-unattended', '-nosplash', '-nopause', '-NoSound')) -NoNewWindow -PassThru -RedirectStandardOutput (Join-Path $root 'unreal\Saved\run.out')
    $null = $p.Handle
    $p.WaitForExit()   # not -Wait: that also waits for helpers Unreal leaves running (its cache server)
    $lines = Get-Content $log
    $lines | Where-Object { $_ -match "$proof|LogPython: Error|Fatal error" } | ForEach-Object { $_ -replace '^\[[^\]]*\]\[[^\]]*\]', '' }
    if (-not ($lines -match $proof)) { throw "Unreal run failed (exit $($p.ExitCode)): $script; log: $log" }
}

function Invoke-Step([string]$name) {
    switch ($name) {
        'library' {
            & (Join-Path $PSScriptRoot 'buildings.ps1') -Library
        }
        'buildings' { & (Join-Path $PSScriptRoot 'unreal.ps1') -CityLib }
        'lighting' {
            New-Item -ItemType Directory -Force (Join-Path $root 'unreal\Plugins\MALighting\Content') | Out-Null   # the plugin's content mounts only if the folder exists at start
            Invoke-Script 'unreal\city_lighting.py' 'CITYLIGHT built'
        }
        'plugins' {
            foreach ($plugin in 'NightGuns', 'GunSounds') {   # a clean tree has no Content folder, and a plugin without one does not mount
                New-Item -ItemType Directory -Force (Join-Path $root "unreal\Plugins\$plugin\Content") | Out-Null
            }
            & (Join-Path $PSScriptRoot 'unreal.ps1') -PluginContent
        }
        'vehicles' {   # their materials are in Content\Authored: the importer makes them only when one is missing
            foreach ($family in 'sedan', 'vans', 'heavy') {
                $env:FAMILY = $family
                try { Invoke-Script 'P202_Vehicles_WaveOne\vehicles_unreal\import_vehicles.py' "imported \d+ $family vehicles" -Full }
                finally { Remove-Item Env:FAMILY }
            }
        }
        'props' {
            $blender = & (Join-Path $PSScriptRoot 'blender.ps1')
            & $blender -b --factory-startup --python-exit-code 1 --python (Join-Path $PSScriptRoot 'unreal\props_join.py') -- (Join-Path $root 'assets\props') (Join-Path $root 'unreal\Source_models\props') | Select-String '^JOIN |Error' | Measure-Object | ForEach-Object { "JOIN $($_.Count) models" }
            if ($LASTEXITCODE) { throw 'Joining the props failed' }
            Invoke-Script 'unreal\city_props.py' 'CITYPROPS built'
        }
        'kit' { Invoke-Script 'unreal\city_kit.py' 'CITYKIT built' -Full }
        'flags' {
            $env:MA_CITYPROPS_USAGE_ONLY = '1'
            try { Invoke-Script 'unreal\city_props.py' 'CITYPROPS built' } finally { Remove-Item Env:MA_CITYPROPS_USAGE_ONLY }
        }
        'survivors' { & (Join-Path $PSScriptRoot 'unreal.ps1') -Survivors }
        'maps' { Invoke-Script 'unreal\make_runtime_city_map.py' 'RUNTIMECITYMAP done' }
        'audit' {
            & python (Join-Path $PSScriptRoot 'unreal\audit_runtime_city.py')
            if ($LASTEXITCODE) { throw 'The audit found something missing (above)' }
        }
    }
}

foreach ($name in $steps) {
    if ($name -notin $want) { continue }
    $from = Get-Date
    "CITY step $name"
    Invoke-Step $name
    "CITY step $name done in $([int]((Get-Date) - $from).TotalSeconds) s"
}
