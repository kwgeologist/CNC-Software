$ErrorActionPreference = "Stop"
Set-Location (Join-Path $PSScriptRoot "..")
if (!(Test-Path ".venv\Scripts\python.exe")) {
    py -3.12 -m venv .venv
    if ($LASTEXITCODE -ne 0) { throw "Could not create the Python environment." }
}
$Python = ".\.venv\Scripts\python.exe"
& $Python -c "import struct, platform; assert struct.calcsize('P') == 8 and platform.machine() == 'AMD64', 'Use Windows AMD64 Python 3.12'"
if ($LASTEXITCODE -ne 0) { throw "The build requires an AMD64 Python runtime." }
& $Python -m pip install -r packaging/requirements-windows-x64.txt
if ($LASTEXITCODE -ne 0) { throw "Dependency installation failed." }
& $Python -m pytest -q
if ($LASTEXITCODE -ne 0) { throw "Tests failed." }
& $Python -m PyInstaller --noconfirm --clean --onedir --windowed --name CncLathe --icon packaging/lathe.ico --version-file packaging/windows-version.txt --paths . --add-data "cnc_lathe/art:cnc_lathe/art" cnc_lathe/desktop.py
if ($LASTEXITCODE -ne 0) { throw "Executable build failed." }
$Bundle = (Resolve-Path "dist\CncLathe").Path
$App = Start-Process "$Bundle\CncLathe.exe" -ArgumentList "--smoke-test" -PassThru -Wait
if ($App.ExitCode -ne 0) { throw "Frozen application smoke test failed." }
$Compiler = Get-Command makensis.exe -ErrorAction SilentlyContinue
if ($Compiler) {
    $CompilerPath = $Compiler.Source
} else {
    $CompilerPath = Join-Path ${env:ProgramFiles(x86)} "NSIS\makensis.exe"
    if (!(Test-Path $CompilerPath)) { throw "Install NSIS 3.11 or later." }
}
$Version = & $Python -c "from cnc_lathe import __version__; print(__version__)"
$Setup = Join-Path (Resolve-Path "dist").Path "CNC-Lathe-v$Version-Setup-x64.exe"
& $CompilerPath "/DAPP_DIR=$Bundle" "/DSETUP_FILE=$Setup" "packaging\portable-installer.nsi"
if ($LASTEXITCODE -ne 0) { throw "Installer build failed." }
& $Python tools/audit_windows_bundle.py $Bundle "dist\Windows-PE-Audit.csv" $Setup
if ($LASTEXITCODE -ne 0) { throw "Windows bundle architecture audit failed." }
