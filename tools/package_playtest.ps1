# One command: the zombie playtest build (Development, Win64) into work\playtest\build, and the path to the .exe.
#
#   tools\package_playtest.ps1                 build, cook, stage, pak, archive; writes PlayZombieTest.cmd next to the exe
#   tools\package_playtest.ps1 -Run            ... and starts the test map when done
#   tools\package_playtest.ps1 -Archive <dir>  another output folder (default work\playtest\build)
#   tools\package_playtest.ps1 -SkipBuild      cook and stage only (no C++ build: the last build is used)
#   tools\package_playtest.ps1 -Install        the build Nez plays: archives into a new %LOCALAPPDATA%\Programs\MakeAlive.<date>
#                                             (old builds are kept) and points the Desktop shortcut "Make Alive" at it; the old
#                                             shortcut is copied to work\gated\package_latest\ with its target written down
#
# The cook can die in Mutable's task pipe (Assertion failed: !HasWork() Pipe.h:42, AutomationTool exit 25, 12-20): the script
# then cooks once more with -SkipBuild (the C++ is already built) and says so.
#
# It never touches the installed game (tools\unreal.ps1 -Package is the one that replaces %LOCALAPPDATA%\Programs\MakeAlive),
# never closes or kills an Unreal process, and commits nothing. A running UnrealEditor can hold the editor DLLs the cook step
# needs: the script lists them and goes on; if the build then fails to write a DLL it says so. Close those editors (not
# this script's job) and run it again.
#
# Logs: work\gated\playtest\package_<time>.log (everything) and package_<time>.issues.txt (the errors and warnings that
# mention zombies, the test map or the cook, one per line).
param([string]$Archive, [switch]$SkipBuild, [switch]$Run, [switch]$Install)
$ErrorActionPreference = 'Stop'
$root = Split-Path $PSScriptRoot -Parent
$project = Join-Path $root 'unreal\MakeAlive.uproject'
$engine = & python (Join-Path $PSScriptRoot 'exe_paths.py') unreal
if ($LASTEXITCODE) { throw 'Unreal not found (tools\exe_paths.py)' }
$uat = Join-Path $engine 'Engine\Build\BatchFiles\RunUAT.bat'
if (-not (Test-Path $uat)) { throw "Unreal not found at $engine (set `$env:UNREAL)" }
if (-not $Archive) { $Archive = if ($Install) { Join-Path $env:LOCALAPPDATA "Programs\MakeAlive.$(Get-Date -Format yyyyMMdd_HHmm)" } else { Join-Path $root 'work\playtest\build' } }
$Archive = [IO.Path]::GetFullPath($Archive)
$logDir = Join-Path $root 'work\gated\playtest'
New-Item -ItemType Directory -Force $logDir, (Split-Path $Archive -Parent) | Out-Null
$stamp = Get-Date -Format 'MMdd_HHmmss'
$log = Join-Path $logDir "package_$stamp.log"
$issues = Join-Path $logDir "package_$stamp.issues.txt"
$exe = Join-Path $Archive 'Windows\MakeAlive\Binaries\Win64\MakeAlive.exe'
$map = '/Game/Maps/Test/ZombieTest'

$map_file = Join-Path $root 'unreal\Content\Maps\Test\ZombieTest.umap'
if (-not (Test-Path $map_file)) { throw "No test map yet ($map_file): python tools\night\turn.py --ue -- <UnrealEditor-Cmd.exe> <uproject> -run=pythonscript -script=tools/zombie_playtest/make_test_map.py (see Zombie.md, Playtest & Packaging)" }

# What can get in the way (listed, never touched).
$editors = @(Get-Process UnrealEditor, 'UnrealEditor-Cmd' -ErrorAction SilentlyContinue)
foreach ($p in $editors) { Write-Warning "UnrealEditor PID $($p.Id) is running (started $($p.StartTime)): it may lock UnrealEditor-MakeAlive.dll; not touched." }
$game = @(Get-Process MakeAlive -ErrorAction SilentlyContinue | Where-Object { $_.Path -like "$Archive*" })
if ($game) { throw "The playtest build is running (PID $($game[0].Id)): close it, then run again." }

$staleArg = @()
if (-not $editors) {
    # No editor open: a DLL still locked by a dead process is moved aside, as tools\unreal.ps1 does.
    $built = (Join-Path $root 'unreal\Binaries\Win64'), (Join-Path $root 'unreal\Plugins\*\Binaries\Win64')
    Get-ChildItem ($built | ForEach-Object { "$_\*.dll" }) -ErrorAction SilentlyContinue | ForEach-Object {
        $file = $_.FullName
        try { [IO.File]::Open($file, 'Open', 'ReadWrite').Dispose() } catch { Move-Item $file "$file.$(Get-Date -Format HHmmssfff).stale" }
    }
    $staleArg = @('-NoHotReloadFromIDE')
}

$ubtargs = (@('-NoUBA', '-WaitMutex') + $staleArg) -join ' '   # UBA opens a port to the network: Windows would ask
function Invoke-Package([switch]$NoBuild, [string]$logFile) {
    [string[]]$build = if ($NoBuild) { @() } else { @('-build') }
    $ErrorActionPreference = 'Continue'   # stderr lines of the native build are not errors of this script
    & $uat BuildCookRun "-project=$project" -platform=Win64 -clientconfig=Development @build -cook -stage -pak -archive "-archivedirectory=$Archive" -nodebuginfo -unattended "-ubtargs=$ubtargs" -utf8output *>&1 | ForEach-Object {
        $line = "$_"
        Add-Content -Path $logFile -Value $line -Encoding utf8
        if ($line -match 'error|Error:|BUILD SUCCESSFUL|BUILD FAILED|Cook(ing)? .*complete|Warning: .*(Zombie|ZombieTest)') { Write-Host $line }
    }
    return $LASTEXITCODE
}
Write-Host "Packaging (Development, Win64) -> $Archive`nLog: $log"
$sw = [Diagnostics.Stopwatch]::StartNew()
$code = Invoke-Package -NoBuild:$SkipBuild $log
if ($code -eq 25 -and (Select-String -Path $log -Pattern '!HasWork\(\)' -Quiet)) {
    $retry = $log -replace '\.log$', '_retry.log'
    Write-Host "MUTABLE COOK CRASH (!HasWork() Pipe.h:42, exit 25) in $log; cooking again with -SkipBuild. Log: $retry"
    $code = Invoke-Package -NoBuild $retry
    Add-Content -Path $log -Value "MUTABLE COOK CRASH: retried with -SkipBuild, exit $code, log $retry" -Encoding utf8
    $log = $retry
}
$ErrorActionPreference = 'Stop'
$sw.Stop()

# The issues that matter for the zombies and the test map.
$pattern = 'Zombie|ZombieTest|Maps/Test|Mutable|SlowWalker|MassEntity|LogCook.*(Error|Warning)|LogCook: (Error|Warning)|Error: |error C\d+|LNK\d+|cannot open|being used by another process|UnrealEditor-MakeAlive'
Select-String -Path $log -Pattern $pattern | Where-Object { $_.Line -match 'Error|Warning|error C|LNK|cannot|another process' } |
    ForEach-Object { $_.Line.Trim() } | Select-Object -Unique | Out-File -Encoding utf8 $issues
if (-not (Test-Path $issues)) { '' | Out-File -Encoding utf8 $issues }
$count = @(Get-Content $issues).Count

if ($code -or -not (Test-Path $exe)) {
    Write-Host "PACKAGING FAILED (exit $code, $([int]$sw.Elapsed.TotalSeconds) s). Log: $log; issues ($count): $issues"
    if ($editors) { Write-Host "Unreal editors were running ($($editors.Id -join ', ')): if the log says a file is in use, close them and run again." }
    exit $(if ($code) { $code } else { 1 })
}

# A one-click launcher next to the exe.
$launcher = Join-Path $Archive 'PlayZombieTest.cmd'
@"
@echo off
rem Zombie playtest: the test map, windowed. Console: ~ (or Tab): MA.SpawnZombies 10 hunt, MA.KillAllZombies, MA.ZombieList
start "" "$exe" $map -windowed -ResX=1600 -ResY=900 -nosplash
"@ | Set-Content -Encoding ascii $launcher

Write-Host ""
Write-Host "PACKAGED in $([int]$sw.Elapsed.TotalSeconds) s ($count cook/package issue lines in $issues)"
Write-Host "EXE:      $exe"
Write-Host "LAUNCHER: $launcher   (opens $map)"
if ($Install) {
    # The Desktop shortcut "Make Alive" to this build; the old shortcut and its target are kept in work\gated\package_latest.
    $evidence = Join-Path $root 'work\gated\package_latest'
    New-Item -ItemType Directory -Force $evidence | Out-Null
    $shell = New-Object -ComObject WScript.Shell
    $lnk = Join-Path ([Environment]::GetFolderPath('Desktop')) 'Make Alive.lnk'
    if (Test-Path $lnk) {
        $old = $shell.CreateShortcut($lnk)
        Copy-Item $lnk (Join-Path $evidence "Make Alive.$stamp.lnk.bak") -Force
        "$stamp old shortcut: Target=$($old.TargetPath) Args=$($old.Arguments) WorkingDirectory=$($old.WorkingDirectory)" | Add-Content -Encoding utf8 (Join-Path $evidence 'shortcut_backup.txt')
    }
    $link = $shell.CreateShortcut($lnk)
    $link.TargetPath = Join-Path $Archive 'Windows\MakeAlive.exe'
    $link.WorkingDirectory = Join-Path $Archive 'Windows'
    $link.Arguments = ''
    $link.Save()
    "$stamp new shortcut: Target=$($link.TargetPath)" | Add-Content -Encoding utf8 (Join-Path $evidence 'shortcut_backup.txt')
    Write-Host "SHORTCUT: $lnk -> $($link.TargetPath) (old one backed up in $evidence)"
}
if ($Run) { Start-Process $launcher }
