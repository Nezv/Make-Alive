# The vehicles (P202a kit): the atlases, then every model and state in Blender without a window (one of the Blender
# slots, tools\night\turn.py), then the checks.
#   tools\vehicles.ps1                            the sedan family: textures, 9 models x 3 LODs, check
#   tools\vehicles.ps1 -Family sedan -Only taxi   just those
#   tools\vehicles.ps1 -Preview                   and quick EEVEE pictures into renders\vehicles\ (Nez's come from Unreal:
#                                                 python tools\unreal\live.py run tools\P202_Vehicles_WaveOne\vehicles_unreal\shots.py)
# Then into Unreal: python tools\unreal\live.py run tools\P202_Vehicles_WaveOne\vehicles_unreal\import_vehicles.py FAMILY=sedan
param([string]$Family = "sedan", [string]$Only = "", [string]$States = "", [switch]$Preview)
$root = Split-Path -Parent $PSScriptRoot
$turn = Join-Path $root 'tools\night\turn.py'
$blender = & (Join-Path $PSScriptRoot 'blender.ps1')
if (-not $blender) { exit 1 }
python (Join-Path $root 'tools\P202_Vehicles_WaveOne\vehicles\atlas.py')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$rest = @('--', '--family', $Family)
if ($Only) { $rest += @('--only', ($Only -replace ' ', ',')) }
if ($States) { $rest += @('--states', ($States -replace ' ', ',')) }
if ($Preview) { $rest += @('--preview', (Join-Path $root 'renders\vehicles')) }
python $turn -- $blender -b --factory-startup --gpu-backend opengl --python-exit-code 1 `
    --python (Join-Path $root 'tools\P202_Vehicles_WaveOne\vehicles\build_vehicles.py') @rest |
    Where-Object { $_ -match '^vehicle .*tris|^preview |Error|Traceback|^  File ' }
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$mine = @('--family', $Family)
if ($Only) { $mine += @('--only', ($Only -replace ' ', ',')) }
python (Join-Path $root 'tools\P202_Vehicles_WaveOne\vehicles\check.py') @mine
exit $LASTEXITCODE
