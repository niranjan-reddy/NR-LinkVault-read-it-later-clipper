$ErrorActionPreference = "Stop"

$DesktopWeb = (Resolve-Path (Join-Path $PSScriptRoot "..\..")).Path
$RepositoryRoot = Split-Path $DesktopWeb -Parent
$PythonEnvironment = Join-Path $DesktopWeb ".venv-packaging"
$Python = $env:PYTHON
$Spec = Join-Path $PSScriptRoot "LinkVault.spec"
$EulaSource = Join-Path $RepositoryRoot "EULA.md"
$EulaText = Join-Path $PSScriptRoot "EULA.txt"

if (-not $Python) {
    $Python = Join-Path $PythonEnvironment "Scripts\python.exe"
    if (-not (Test-Path $Python)) {
        & python -m venv $PythonEnvironment
        if ($LASTEXITCODE -ne 0) { throw "Could not create the packaging virtual environment." }
    }
}

& $Python -m pip install --upgrade pip
if ($LASTEXITCODE -ne 0) { throw "Could not upgrade pip." }
& $Python -m pip install -r (Join-Path $DesktopWeb "requirements.txt")
if ($LASTEXITCODE -ne 0) { throw "Could not install LinkVault packaging requirements." }
& $Python (Join-Path $DesktopWeb "build\make_icon.py")
if ($LASTEXITCODE -ne 0) { throw "Could not generate LinkVault icons." }

[System.IO.File]::WriteAllText(
    $EulaText,
    [System.IO.File]::ReadAllText($EulaSource),
    [System.Text.UTF8Encoding]::new($false)
)

& $Python -m PyInstaller --noconfirm --clean `
    --distpath (Join-Path $PSScriptRoot "dist") `
    --workpath (Join-Path $PSScriptRoot "work") `
    $Spec
if ($LASTEXITCODE -ne 0) { throw "PyInstaller failed." }

$Compiler = if ($env:INNO_SETUP_COMPILER) {
    $env:INNO_SETUP_COMPILER
} else {
    (Get-Command "ISCC.exe" -ErrorAction Stop).Source
}
& $Compiler (Join-Path $PSScriptRoot "installer.iss")
if ($LASTEXITCODE -ne 0) { throw "Inno Setup compilation failed." }

Write-Host "Installer created under $(Join-Path $PSScriptRoot 'Output')."