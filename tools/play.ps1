# Starts the game in a window (for Nez to play). Agents never run this themselves.
# The game is the packaged Unreal build (tools\unreal.ps1 -Package), the same one the Desktop shortcut opens (F005).
# -Clothes 2 shows the survivors' wave 2 clothes (S118, SPECS 5.22); without it they wear wave 1's, the default.
param([int]$Clothes = 1)
$game = Join-Path $env:LOCALAPPDATA 'Programs\MakeAlive\Windows\MakeAlive.exe'
if (-not (Test-Path $game)) {
    Write-Host "The Unreal game is not packaged yet: $game is missing. Run tools\unreal.ps1 -Package first."
    exit 1
}
if ($Clothes -ge 2) { Start-Process $game -ArgumentList "-MAClothes=$Clothes" } else { Start-Process $game }
