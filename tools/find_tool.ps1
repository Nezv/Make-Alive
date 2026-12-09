# Where Blender is, found once. Used by blender.ps1, not run alone.
#   1. $env:BLENDER, when it names a file that exists
#   2. the path remembered in .ws\tools.json, while that file exists
#   3. one search, whose result is remembered
param(
    [Parameter(Mandatory)][ValidateSet('blender')][string]$Tool
)
$ErrorActionPreference = 'Stop'
$memory = Join-Path (Split-Path -Parent $PSScriptRoot) '.ws\tools.json'

if ($env:BLENDER -and (Test-Path -LiteralPath $env:BLENDER -PathType Leaf)) { return $env:BLENDER }

$known = @{}
if (Test-Path $memory) {
    try { (Get-Content $memory -Raw | ConvertFrom-Json).PSObject.Properties | ForEach-Object { $known[$_.Name] = $_.Value } } catch {}
}
if ($known[$Tool] -and (Test-Path -LiteralPath $known[$Tool] -PathType Leaf)) { return $known[$Tool] }

$found = Get-ChildItem (Join-Path $env:LOCALAPPDATA 'Programs') -Directory -Filter 'blender*' -ErrorAction SilentlyContinue |
    Sort-Object Name -Descending | ForEach-Object { Join-Path $_.FullName 'blender.exe' } |
    Where-Object { Test-Path $_ } | Select-Object -First 1
if (-not $found) { $found = (Get-Command blender -CommandType Application -ErrorAction SilentlyContinue | Select-Object -First 1).Source }
if (-not $found) { throw "blender not found. Install it, or set `$env:BLENDER to the exe path." }
$known[$Tool] = $found
New-Item -ItemType Directory -Force (Split-Path -Parent $memory) | Out-Null
$known | ConvertTo-Json | Set-Content -Encoding ascii $memory
return $found
