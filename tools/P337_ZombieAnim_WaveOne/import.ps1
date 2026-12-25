# The zombie's attack/hit/death clips into /Game/Authored/Characters/SlowWalker (AS_<Clip>). Run through the Unreal slot:
#   python tools/night/turn.py --ue -- powershell -NoProfile -File tools/P337_ZombieAnim_WaveOne/import.ps1
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$packages = Join-Path $root 'unreal/Content/Authored/Characters/SlowWalker'
$clips = 'AttackJab','AttackLunge','AttackSwipe','Death','GetUp','HitFront','HitHead','Notice'
$engine = & python (Join-Path $PSScriptRoot '..\exe_paths.py') unreal
if ($LASTEXITCODE) { throw 'Unreal not found (tools\exe_paths.py)' }
$script = (Join-Path $PSScriptRoot 'import_ue.py').Replace('\','/')
$log = Join-Path $root 'work/gated/P337/import.log'
$exe = Join-Path $engine 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$proc = Start-Process -FilePath $exe -ArgumentList @("`"$root/unreal/MakeAlive.uproject`"",'-run=pythonscript',"-script=`"$script`"",'-nullrhi','-unattended','-nosplash','-nosound','-NoP4','-stdout','-FullStdOutLogOutput',"-abslog=`"$root/work/gated/P337/import-ue.log`"") -WindowStyle Hidden -PassThru -RedirectStandardOutput $log
$proc.WaitForExit()
Select-String -Path $log -Pattern 'ZOMBIE |LogPython: Error|Error:' | ForEach-Object { $_.Line }
if (!(Select-String -Quiet -Path $log -Pattern 'ZOMBIE IMPORT COMPLETE') -or $proc.ExitCode) {throw 'Zombie animation import failed'}
foreach ($c in $clips) {
    if (!(Test-Path (Join-Path $packages ('AS_' + $c + '.uasset')))) {throw "Missing package AS_$c"}
}
'ZOMBIE PACKAGES OK'
