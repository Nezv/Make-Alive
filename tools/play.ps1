# Starts the game in a window (for Nez to play). Agents never run this themselves.
# The game is the packaged Unreal build (tools\unreal.ps1 -Package), the same one the Desktop shortcut opens (F005).
$game = Join-Path $env:LOCALAPPDATA 'Programs\MakeAlive\Windows\MakeAlive.exe'
if (-not (Test-Path $game)) {
    Write-Host "The Unreal game is not packaged yet: $game is missing. Run tools\unreal.ps1 -Package first."
    exit 1
}
Start-Process $game
