# Runs one editor script of this folder in the full editor, off screen (the MetaHuman export and captures need Slate and
# ticks, which a commandlet lacks). The script ends by quitting the editor. Run through the one Unreal slot:
#   python tools\night\turn.py --ue -- powershell -NoProfile -File tools\P035_ZombieLook_WaveThree\unreal_run.ps1 -Script mh_export.py -Proof "ZMH done"
param([Parameter(Mandatory)][string]$Script, [Parameter(Mandatory)][string]$Proof)
$ErrorActionPreference = 'Stop'
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$engine = & python (Join-Path $PSScriptRoot '..\exe_paths.py') unreal
if ($LASTEXITCODE) { throw 'Unreal not found (tools\exe_paths.py)' }
$editor = Join-Path $engine 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
$project = Join-Path $root 'unreal\MakeAlive.uproject'
$path = (Join-Path $PSScriptRoot $Script) -replace '\\', '/'
$out = Join-Path $root 'unreal\Saved\zombie_run.out'
$arguments = @("`"$project`"", "-ExecCmds=`"py '$path'`"", '-RenderOffScreen', '-NoMetaHumanAccountPortalLoginFallback',
    '-unattended', '-nosplash', '-nopause', '-NoSound', '-stdout', '-FullStdOutLogOutput')
$p = Start-Process -FilePath $editor -ArgumentList $arguments -NoNewWindow -PassThru -RedirectStandardOutput $out
$null = $p.Handle
$p.WaitForExit()
$lines = Get-Content $out
$lines | Where-Object { $_ -match 'ZMH |LogPython: Error|Fatal error|Assertion failed' } | ForEach-Object { $_ -replace '^\[[^\]]*\]\[[^\]]*\]', '' } | Select-Object -First 40
if (-not ($lines -match $Proof)) { Write-Output "Unreal run failed (exit $($p.ExitCode)); log: $out"; exit 1 }
