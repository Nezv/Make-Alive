# Headless checks (no window).
#   tools\check.ps1                    the whole game in Godot: menu, street, player, zombies, guns, walk, graphics
#   tools\check.ps1 -Filter walk       one group of it (always after the start: menu, mouse look, street)
#                                      street | zombies | settings | movement | guns | walk | graphics | materials | terrain | weather | combat | menu | survivors
#   tools\check.ps1 -Quick             every plain-Python check, no Godot, no Blender (tools\quick_check.py)
#   tools\check.ps1 -Quick -Full       those at their full number of seeds (minutes)
param(
    [switch]$Quick,
    [switch]$Full,
    [ValidateSet('', 'street', 'zombies', 'settings', 'movement', 'guns', 'walk', 'graphics', 'materials', 'terrain', 'weather', 'combat', 'menu', 'survivors')][string]$Filter = ''
)
$root = Split-Path -Parent $PSScriptRoot
if ($Quick) {
    $rest = @()
    if ($Full) { $rest = @('--full') }
    python (Join-Path $PSScriptRoot 'quick_check.py') @rest
    exit $LASTEXITCODE
}
$godot = & (Join-Path $PSScriptRoot 'godot.ps1')
if (-not $godot) { exit 1 }
& $godot --headless --path $root --import | Out-Null
# The checks play in plain sunny weather (Auto would bring rain or snow as the minutes pass); the weather group tests the rest.
$rest = @('--', '--weather=sunny')
if ($Filter) { $rest += "--only=$Filter" }
& $godot --headless --path $root --fixed-fps 60 --script res://tools/check.gd @rest
exit $LASTEXITCODE
