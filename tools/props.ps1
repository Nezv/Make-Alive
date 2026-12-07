# The room props (S107), in Blender without a window, one of the three Blender slots (tools\night\turn.py).
#   tools\props.ps1                          build every prop into assets\props\ (.glb and props.json), then check them
#   tools\props.ps1 -Only cabinet,armchair   just those (a group or an id)
#   tools\props.ps1 -Sheet                   and their pictures into renders\props\, the sheets into library\gated\S107\
param([string]$Only = "", [switch]$Sheet)
$root = Split-Path -Parent $PSScriptRoot
# library\ is not in git and the Blender slots are shared: both are the main folder's, from any tree
$main = Split-Path -Parent (git -C $root rev-parse --path-format=absolute --git-common-dir)
$turn = Join-Path $main 'tools\night\turn.py'
$blender = & (Join-Path $PSScriptRoot 'blender.ps1')
if (-not $blender) { exit 1 }
$rest = @()
if ($Only) { $rest = @('--', '--only', ($Only -replace ' ', ',')) }
python $turn -- $blender -b --factory-startup --python-exit-code 1 --python (Join-Path $root 'tools\props\make.py') @rest |
    Where-Object { $_ -match '^prop |Error|Traceback|^  File ' }
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
python (Join-Path $root 'tools\props\check.py')
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if ($Sheet) {
    python $turn -- $blender -b --factory-startup --python-exit-code 1 --python (Join-Path $root 'tools\props\pictures.py') |
        Where-Object { $_ -match '^rendered |Error|Traceback|^  File ' }
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    python $turn -- $blender -b --factory-startup --python-exit-code 1 --python (Join-Path $root 'tools\props\pictures.py') -- --close cabinet_closed,cabinet_open,shelf_full,armchair |
        Where-Object { $_ -match '^rendered |Error|Traceback|^  File ' }
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    python (Join-Path $root 'tools\props\sheet.py') (Join-Path $root 'renders\props') (Join-Path $main 'library\gated\S107\batch1_sheet.png')
}
exit $LASTEXITCODE
