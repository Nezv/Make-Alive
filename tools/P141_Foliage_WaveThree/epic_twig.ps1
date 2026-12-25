# P325: Epic's sample conifer (Procedural Vegetation Editor plugin) into work\gated\P325\epic\: twig FBX, textures, epic.json.
# The plugin is enabled for this run only (-EnablePlugins), not in MakeAlive.uproject. Waits for the one Unreal slot.
param([switch]$Inner)
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$out = Join-Path $root 'work\gated\P325\epic'
$log = Join-Path $out 'run.log'
if (-not $Inner) {
    & python (Join-Path $root 'tools\unreal\live.py') stop
    & python (Join-Path $root 'tools\night\turn.py') --ue --no-watch -- powershell -NoProfile -File $PSCommandPath -Inner
    Select-String -Path $log -Pattern 'P325EPIC|LogPython: Error|Fatal error' | ForEach-Object { $_.Line -replace '^\[[^\]]*\]\[[^\]]*\]', '' }
    exit
}
$engine = & python (Join-Path $PSScriptRoot '..\exe_paths.py') unreal
if ($LASTEXITCODE) { throw 'Unreal not found (tools\exe_paths.py)' }
$editor = Join-Path $engine 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
$script = (Join-Path $PSScriptRoot 'epic_twig_export.py') -replace '\\', '/'
New-Item -ItemType Directory -Force $out | Out-Null
$args = @("`"$root\unreal\MakeAlive.uproject`"", '-run=pythonscript', "-script=`"$script`"", '-EnablePlugins=ProceduralVegetationEditor',
          '-unattended', '-nosplash', '-nopause', '-NoSound', '-AllowCommandletRendering', "-abslog=`"$log`"")
$p = Start-Process -FilePath $editor -ArgumentList $args -NoNewWindow -PassThru -RedirectStandardOutput (Join-Path $out 'run.out')
$null = $p.Handle
$p.WaitForExit()
exit $p.ExitCode
