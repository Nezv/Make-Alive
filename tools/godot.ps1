# The Godot exe's path. The console exe (for headless runs); -Window gives the normal one (play.ps1).
#   $godot = & tools\godot.ps1
param([switch]$Window)
& (Join-Path $PSScriptRoot 'find_tool.ps1') -Tool $(if ($Window) { 'godot' } else { 'godot_console' })
