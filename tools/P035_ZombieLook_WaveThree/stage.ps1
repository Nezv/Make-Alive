# Stage 0 pictures from the running game (P318): builds a throwaway stage (stage_ue.py), photographs it with -game and
# removes it. Run through the one Unreal slot:
#   python tools\night\turn.py --ue -- powershell -NoProfile -File tools\P035_ZombieLook_WaveThree\stage.ps1
$ErrorActionPreference = 'Stop'
$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent
$engine = & python (Join-Path $PSScriptRoot '..\exe_paths.py') unreal
if ($LASTEXITCODE) { throw 'Unreal not found (tools\exe_paths.py)' }
$editor = Join-Path $engine 'Engine\Binaries\Win64\UnrealEditor-Cmd.exe'
$project = Join-Path $root 'unreal\MakeAlive.uproject'
$temp = Join-Path $root 'unreal\Content\_ZombieMH'
$shots = Join-Path $root 'unreal\Saved\Screenshots'
$out = Join-Path $root 'work\gated\zombie_mh'
if (Get-CimInstance Win32_Process | Where-Object { $_.ProcessId -ne $PID -and $_.CommandLine -match 'BuildCookRun' }) {
    throw 'a -Package is running: nothing may change in unreal\ now'
}
try {
    & (Join-Path $PSScriptRoot 'unreal_run.ps1') -Script stage_ue.py -Proof 'ZMH stage ready'
    if (-not (Test-Path (Join-Path $temp 'L_Faces.umap'))) { throw 'no stage level' }
    foreach ($view in @(@('Torso', 2800, 1100), @('Figures', 2800, 1000))) {
        $name, $w, $h = $view
        $since = Get-Date
        $arguments = @("`"$project`"", "/Game/_ZombieMH/L_$name", '-game', '-windowed', "-ResX=$w", "-ResY=$h", '-ForceRes',
            '-RenderOffScreen', '-dumpmovie', '-benchmark', '-fps=30', '-seconds=12', '-unattended', '-nosplash', '-NoSound',
            '-ExecCmds="DisableAllScreenMessages"', '-stdout', '-FullStdOutLogOutput')
        $p = Start-Process -FilePath $editor -ArgumentList $arguments -NoNewWindow -PassThru -RedirectStandardOutput (Join-Path $root "unreal\Saved\zombie_$name.out")
        $null = $p.Handle
        if (-not $p.WaitForExit(600000)) { $p.Kill(); throw "game for $name did not end" }
        $frames = @(Get-ChildItem $shots -Recurse -Filter 'MovieFrame*' -ErrorAction SilentlyContinue | Where-Object LastWriteTime -ge $since | Sort-Object Name)
        if (-not $frames) { throw "no frames from the game for $name" }
        Copy-Item $frames[-1].FullName (Join-Path $out "game_$name$($frames[-1].Extension)") -Force
        Write-Output "game_$name from frame $($frames.Count)"
        $frames | Remove-Item -Force -Confirm:$false
    }
}
finally {
    if (Test-Path $temp) { Remove-Item $temp -Recurse -Force -Confirm:$false }
}
