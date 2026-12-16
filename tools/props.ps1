# The room props (S107), in Blender without a window, one of the three Blender slots (tools\night\turn.py).
#   tools\props.ps1                          build every prop into assets\props\ (.glb and props.json), then check them
#   tools\props.ps1 -Only cabinet,armchair   just those (a group or an id)
#   tools\props.ps1 -Sheet                   and the latest batch's pictures into renders\props\, its sheets into
#                                            work\gated\S107\ (-Batch 1 for an earlier batch)
param([string]$Only = "", [switch]$Sheet, [ValidateRange(1, 99)][int]$Batch = 3)
$root = Split-Path -Parent $PSScriptRoot
# library\ is not in git and the Blender slots are shared: both are the main folder's, from any tree
$main = Split-Path -Parent (git -C $root rev-parse --path-format=absolute --git-common-dir)
$turn = Join-Path $main 'tools\night\turn.py'
$blender = & (Join-Path $PSScriptRoot 'blender.ps1')
if (-not $blender) { exit 1 }
$rest = @()
if ($Only) { $rest = @('--', '--only', ($Only -replace ' ', ',')) }
python $turn -- $blender -b --factory-startup --python-exit-code 1 --python (Join-Path $root 'tools\P168_Props_WaveThree\props\make.py') @rest |
    Where-Object { $_ -match '^prop |Error|Traceback|^  File ' }
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
$mine = @()
if ($Only) { $mine = @('--only', ($Only -replace ' ', ',')) }
python (Join-Path $root 'tools\P168_Props_WaveThree\props\check.py') @mine
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
if ($Sheet) {
    $close = @{ 1 = 'cabinet_closed,cabinet_open,shelf_full,armchair'
                2 = 'drawers_closed,drawers_open,desk_closed,desk_open,office_chair'
                3 = 'sideboard_closed,sideboard_open,sofa,coffee_table'
                4 = 'fridge_closed,fridge_open,stove_closed,stove_open,kitchen_base_closed,kitchen_base_open'
                5 = 'kitchen_wall_closed,kitchen_wall_open,dining_table,dining_chair'
                6 = 'bed,wardrobe_closed,wardrobe_open,nightstand_closed,nightstand_open'
                7 = 'toilet,washbasin_closed,washbasin_open,bathtub'
                8 = 'floor_lamp,tv,cardboard_box_closed,cardboard_box_open'
                9 = 'kitchen_sink_closed,kitchen_sink_open,washing_machine_closed,washing_machine_open,' + 'filing_cabinet_closed,filing_cabinet_open' }[$Batch]
    if (-not $close) { $close = python (Join-Path $root 'tools\P168_Props_WaveThree\props\batches.py') $Batch }
    python $turn -- $blender -b --factory-startup --python-exit-code 1 --python (Join-Path $root 'tools\P168_Props_WaveThree\props\pictures.py') -- --batch $Batch |
        Where-Object { $_ -match '^rendered |Error|Traceback|^  File ' }
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    python $turn -- $blender -b --factory-startup --python-exit-code 1 --python (Join-Path $root 'tools\P168_Props_WaveThree\props\pictures.py') -- --close $close |
        Where-Object { $_ -match '^rendered |Error|Traceback|^  File ' }
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
    python (Join-Path $root 'tools\P168_Props_WaveThree\props\sheet.py') (Join-Path $root 'renders\props') (Join-Path $main "work\gated\S107\batch${Batch}_sheet.png")
}
exit $LASTEXITCODE
