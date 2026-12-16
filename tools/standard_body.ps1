# The standard male body (S029), without a head: Blender Studio's realistic male base mesh (CC0) fitted
# to Nez's references and cut into planes, 15,000 triangles. Blender runs without a window.
#   tools\standard_body.ps1           build into models\standard_body\ and check
#   tools\standard_body.ps1 -Sheet    also the pictures and the model into work\gated\S029\standard\
# The base mesh bundle (CC0) is not in git: see tools\P256_SurvivorBodies_WaveOne\standard_body\base_dump.py.
param([switch]$Sheet)
$root = Split-Path -Parent $PSScriptRoot
$code = Join-Path $PSScriptRoot 'P256_SurvivorBodies_WaveOne\standard_body'
$made = Join-Path $root 'models\standard_body'
$gated = Join-Path $root 'work\gated\S029\standard'
$raw = Join-Path $made 'base_raw.npz'
$shaped = Join-Path $made 'base_shaped.npz'
$dense = Join-Path $made 'male_dense.npz'

function Invoke-Blender([string]$script, [string[]]$rest, [string]$show) {
    & $blender -b --factory-startup --disable-autoexec --python-exit-code 1 --python (Join-Path $code $script) -- @rest 2>&1 |
        Where-Object { $_ -match $show -or $_ -match 'Error:|Traceback|  File "' }
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

$blender = & (Join-Path $PSScriptRoot 'blender.ps1')
if (-not $blender) { exit 1 }
if (-not (Test-Path $raw)) {
    $bundle = 'blender_base\extracted\human-base-meshes-bundle-v1.4.1\human_base_meshes_bundle.blend'
    $blend = @((Join-Path $root ".worktrees\_downloads\$bundle"), (Join-Path $root "..\_downloads\$bundle")) |
        Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $blend) { Write-Host 'The base mesh bundle is not here: see tools\P256_SurvivorBodies_WaveOne\standard_body\base_dump.py'; exit 1 }
    Invoke-Blender 'base_dump.py' @('--blend', $blend, '--out', $raw) '^base dumped'
}
python (Join-Path $code 'base_shape.py') --in $raw --out $shaped
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
Invoke-Blender 'base_cut.py' @('--in', $shaped, '--out', $dense) '^base cut'
Invoke-Blender 'finish.py' @('--in', $dense, '--out', $made) '^finished'
python (Join-Path $code 'check.py') (Join-Path $made 'standard_male_body.npz')
$checked = $LASTEXITCODE

if ($Sheet) {
    $renders = Join-Path $made 'renders'
    Invoke-Blender 'render.py' @('--mesh', (Join-Path $made 'standard_male_body.glb'), '--out', $renders, '--samples', '32') '^rendered'
    python (Join-Path $code 'sheet.py') --renders $renders --out $gated --stats (Join-Path $made 'standard_male_body.json')
    Copy-Item (Join-Path $made 'standard_male_body.glb') $gated
}
exit $checked
