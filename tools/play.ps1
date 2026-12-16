# Starts the game in a window (for Nez to play). Agents never run this themselves.
# The game is the packaged Unreal build (tools\unreal.ps1 -Package), the same one the Desktop shortcut opens (F005).
# -Clothes 2 shows the survivors' wave 2 clothes (S118, SPECS 5.22); without it they wear wave 1's, the default.
# -World is the terrain routine (P315): no survivors, zombies or buildings, a fly camera (WASD and mouse, E up,
# Q down, Shift fast, Esc quits). -Seed 7 picks the map; -Buildings draws the buildings too.
param([int]$Clothes = 1, [switch]$World, [int]$Seed = 0, [switch]$Buildings)
$game = Join-Path $env:LOCALAPPDATA 'Programs\MakeAlive\Windows\MakeAlive.exe'
if (-not (Test-Path $game)) {
    Write-Host "The Unreal game is not packaged yet: $game is missing. Run tools\unreal.ps1 -Package first."
    exit 1
}
$options = @()
if ($Clothes -ge 2) { $options += "-MAClothes=$Clothes" }
if ($World) { $options += "-MAWorld" }
if ($Seed -gt 0) { $options += "-MACitySeed=$Seed" }
if ($Buildings) { $options += "-MABuildings=1" }
if ($options) { Start-Process $game -ArgumentList $options } else { Start-Process $game }
