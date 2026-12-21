# Compiles the real MAVehicleWeathering.cpp against the UE stub headers and runs the selection-logic checks.
# Usage: powershell -ExecutionPolicy Bypass -File tools\P342_VehicleLook_WaveOne\stub_check\run_stub_check.ps1
$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..\..\..")
$out = Join-Path $root "work\gated\P342\stub_check"
New-Item -ItemType Directory -Force -Path $out | Out-Null
$vcvars = Join-Path ${env:ProgramFiles(x86)} "Microsoft Visual Studio\2022\BuildTools\VC\Auxiliary\Build\vcvars64.bat"
if (-not (Test-Path $vcvars)) {
    $vcvars = Get-ChildItem "${env:ProgramFiles(x86)}\Microsoft Visual Studio", "$env:ProgramFiles\Microsoft Visual Studio" -Recurse -Filter vcvars64.bat -ErrorAction SilentlyContinue | Select-Object -First 1 -ExpandProperty FullName
}
if (-not $vcvars) { throw "vcvars64.bat not found (Visual Studio BuildTools needed)" }
$src = Join-Path $root "tools\P342_VehicleLook_WaveOne\stub_check\test_main.cpp"
$cmd = "call `"$vcvars`" >nul && cl /nologo /std:c++17 /EHsc /W3 /I `"$root\tools\P342_VehicleLook_WaveOne\stub_check\ue`" /I `"$root\unreal\Source\MakeAlive`" /Fe:`"$out\stub_test.exe`" /Fo:`"$out\\`" `"$src`""
cmd /c $cmd
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
& "$out\stub_test.exe"
exit $LASTEXITCODE
