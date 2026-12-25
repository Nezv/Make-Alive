# Run via tools/night/turn.py --ue. Preserve any incomplete first import before retrying.
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$packages = Join-Path $root 'unreal/Content/Authored/Characters/SlowWalker'
if ((Test-Path (Join-Path $packages 'SK_SlowWalker.uasset')) -and !(Test-Path (Join-Path $packages 'SK_SlowWalker_Skeleton.uasset'))) {
    $backup = Join-Path $root ('work/slowtest/incomplete-' + (Get-Date -Format 'yyyyMMdd-HHmmss'))
    New-Item -ItemType Directory -Path $backup | Out-Null
    foreach ($asset in 'SK_SlowWalker','AS_Idle','AS_Roaming','AS_Chasing','AS_GettingUp','AS_GettingUpSit') {
        $file = Join-Path $packages ($asset + '.uasset')
        if (Test-Path -LiteralPath $file) { Move-Item -LiteralPath $file -Destination $backup }
    }
}
$engine = & python (Join-Path $PSScriptRoot '..\exe_paths.py') unreal
if ($LASTEXITCODE) { throw 'Unreal not found (tools\exe_paths.py)' }
$script = (Join-Path $PSScriptRoot 'import_ue.py').Replace('\','/')
$log = Join-Path $root 'work/slowtest/import-final.log'
$exe = Join-Path $engine 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$proc = Start-Process -FilePath $exe -ArgumentList @("`"$root/unreal/MakeAlive.uproject`"",'-run=pythonscript',"-script=`"$script`"",'-nullrhi','-unattended','-nosplash','-nosound','-NoP4','-stdout','-FullStdOutLogOutput') -WindowStyle Hidden -PassThru -RedirectStandardOutput $log
$proc.WaitForExit()
Select-String -Path $log -Pattern 'SLOW |LogPython: Error' | ForEach-Object { $_.Line }
if (!(Select-String -Quiet -Path $log -Pattern 'SLOW IMPORT COMPLETE') -or $proc.ExitCode) {throw 'Walker import failed'}
foreach ($asset in 'SK_SlowWalker','SK_SlowWalker_Skeleton','SK_SlowWalker_PhysicsAsset','AS_Idle','AS_Roaming','AS_Chasing','AS_GettingUp','AS_GettingUpSit') {
    if (!(Test-Path (Join-Path $packages ($asset + '.uasset')))) {throw "Missing package $asset"}
}
