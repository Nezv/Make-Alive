# Where Godot and Blender are, found once. Used by godot.ps1 and blender.ps1, not run alone.
#   1. $env:GODOT / $env:BLENDER, when it names a file that exists
#   2. the path remembered in .ws\tools.json, while that file exists
#   3. one search, whose result is remembered
param(
    [Parameter(Mandatory)][ValidateSet('godot_console', 'godot', 'blender')][string]$Tool
)
$ErrorActionPreference = 'Stop'
$memory = Join-Path (Split-Path -Parent $PSScriptRoot) '.ws\tools.json'

$set = if ($Tool -eq 'blender') { $env:BLENDER } else { $env:GODOT }
if ($set -and (Test-Path -LiteralPath $set -PathType Leaf)) {
    # one Godot variable serves both: take the sibling exe when it is there
    if ($Tool -eq 'godot') { $other = $set -replace '_console\.exe$', '.exe' }
    elseif ($Tool -eq 'godot_console' -and $set -notmatch '_console\.exe$') { $other = $set -replace '\.exe$', '_console.exe' }
    else { $other = $set }
    if (Test-Path -LiteralPath $other -PathType Leaf) { return $other }
    return $set
}

$known = @{}
if (Test-Path $memory) {
    try { (Get-Content $memory -Raw | ConvertFrom-Json).PSObject.Properties | ForEach-Object { $known[$_.Name] = $_.Value } } catch {}
}
if ($known[$Tool] -and (Test-Path -LiteralPath $known[$Tool] -PathType Leaf)) { return $known[$Tool] }

if ($Tool -eq 'blender') {
    $found = Get-ChildItem (Join-Path $env:LOCALAPPDATA 'Programs') -Directory -Filter 'blender*' -ErrorAction SilentlyContinue |
        Sort-Object Name -Descending | ForEach-Object { Join-Path $_.FullName 'blender.exe' } |
        Where-Object { Test-Path $_ } | Select-Object -First 1
    if (-not $found) { $found = (Get-Command blender -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1).Source }
} else {
    # only Godot's own package folders are looked into, not the whole WinGet folder
    $exes = Get-ChildItem (Join-Path $env:LOCALAPPDATA 'Microsoft\WinGet\Packages') -Directory -Filter 'GodotEngine*' -ErrorAction SilentlyContinue |
        ForEach-Object { Get-ChildItem $_.FullName -Recurse -File -Filter 'Godot*.exe' } |
        Where-Object { ($_.Name -match '_console\.exe$') -eq ($Tool -eq 'godot_console') } | Sort-Object Name -Descending
    $found = ($exes | Select-Object -First 1).FullName
    if (-not $found) { $found = (Get-Command godot -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1).Source }
}
if (-not $found) {
    $variable = if ($Tool -eq 'blender') { 'BLENDER' } else { 'GODOT' }
    throw "$Tool not found. Install it, or set `$env:$variable to the exe path."
}
$known[$Tool] = $found
New-Item -ItemType Directory -Force (Split-Path -Parent $memory) | Out-Null
$known | ConvertTo-Json | Set-Content -Encoding ascii $memory
return $found
