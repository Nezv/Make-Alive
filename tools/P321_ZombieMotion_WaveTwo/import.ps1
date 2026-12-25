# The crawler's clips into /Game/Authored/Characters/SlowWalker/Crawler. Run through the Unreal slot:
#   python tools/night/turn.py --ue -- powershell -NoProfile -File tools/P321_ZombieMotion_WaveTwo/import.ps1
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
$packages = Join-Path $root 'unreal/Content/Authored/Characters/SlowWalker/Crawler'
$clips = 'CrawlerIdle','CrawlerCrawl','CrawlerGallop','CrawlerPounce','CrawlerGetUp','CrawlerDrop'
$engine = & python (Join-Path $PSScriptRoot '..\exe_paths.py') unreal
if ($LASTEXITCODE) { throw 'Unreal not found (tools\exe_paths.py)' }
$script = (Join-Path $PSScriptRoot 'import_ue.py').Replace('\','/')
$log = Join-Path $root 'work/gated/crawler_motion/import.log'
$exe = Join-Path $engine 'Engine/Binaries/Win64/UnrealEditor-Cmd.exe'
$proc = Start-Process -FilePath $exe -ArgumentList @("`"$root/unreal/MakeAlive.uproject`"",'-run=pythonscript',"-script=`"$script`"",'-nullrhi','-unattended','-nosplash','-nosound','-NoP4','-stdout','-FullStdOutLogOutput',"-abslog=`"$root/work/gated/crawler_motion/import-ue.log`"") -WindowStyle Hidden -PassThru -RedirectStandardOutput $log
$proc.WaitForExit()
Select-String -Path $log -Pattern 'CRAWL |LogPython: Error|Error:' | ForEach-Object { $_.Line }
if (!(Select-String -Quiet -Path $log -Pattern 'CRAWL IMPORT COMPLETE') -or $proc.ExitCode) {throw 'Crawler import failed'}
foreach ($c in $clips) {
    if (!(Test-Path (Join-Path $packages ('AS_' + $c + '.uasset')))) {throw "Missing package AS_$c"}
}
'CRAWL PACKAGES OK'
