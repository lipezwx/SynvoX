<#
  Builds the Windows installer for Synvox Invoice Extractor.

  Usage (PowerShell, from anywhere):
      .\installer\build_installer.ps1              # version read from src\synvox_invoice\__init__.py
      .\installer\build_installer.ps1 -SkipTests   # faster
      .\installer\build_installer.ps1 -Clean       # rebuild the virtual environment from scratch

  Needs: Python 3.15 (3.10-3.14 also work; those bundle RapidOCR, 3.15 uses Windows OCR)
         Inno Setup 6.3+  (winget install JRSoftware.InnoSetup)
  Output: installer\Output\Synvox-Invoice-Extractor-Setup-<version>.exe
#>
param([string]$Version = "", [switch]$SkipTests, [switch]$Clean)
$ErrorActionPreference = "Stop"
$root = Resolve-Path (Join-Path $PSScriptRoot "..")
Set-Location $root

function Step($n, $text) { Write-Host "`n[$n] $text" -ForegroundColor Cyan }
function Fail($text) { Write-Host "`nERROR: $text" -ForegroundColor Red; exit 1 }
function Run($what) {
    # run a native command given as a script block; stop on a non-zero exit code
    & $what
    if ($LASTEXITCODE -ne 0) { Fail "command failed (exit $LASTEXITCODE): $what" }
}

# ---------- version ----------
if (-not $Version) {
    $init = Get-Content "src\synvox_invoice\__init__.py" -Raw
    if ($init -match '__version__\s*=\s*"([^"]+)"') { $Version = $Matches[1] } else { Fail "can't read __version__" }
}
Write-Host "Synvox Invoice Extractor $Version" -ForegroundColor Green

# ---------- 1. Python (newest first) ----------
$supported = "3.15", "3.14", "3.13", "3.12", "3.11", "3.10"
Step 1 "Finding Python 3.15"
$py = $null
foreach ($v in $supported) {
    try {
        $exe = & py "-$v" -c "import sys; print(sys.executable)" 2>$null
        if ($LASTEXITCODE -eq 0 -and $exe) { $py = $exe.Trim(); break }
    } catch {}
}
if (-not $py) {
    foreach ($p in "$env:LOCALAPPDATA\Programs\Python\Python315\python.exe", "$env:ProgramFiles\Python315\python.exe",
                   "$env:LOCALAPPDATA\Programs\Python\Python314\python.exe", "$env:ProgramFiles\Python314\python.exe") {
        if (Test-Path $p) { $py = $p; break }
    }
}
if (-not $py) { Fail "Python 3.15 not found. Install it with:  winget install Python.Python.3.15" }
Write-Host "    $py"

# ---------- 2. virtual environment ----------
Step 2 "Preparing the build environment (.venv-build)"
$venv = Join-Path $root ".venv-build"
$vpy = Join-Path $venv "Scripts\python.exe"
if ($Clean -and (Test-Path $venv)) { Remove-Item $venv -Recurse -Force }
if (Test-Path $vpy) {
    $ver = & $vpy -c "import sys; print('%d.%d' % sys.version_info[:2])"
    $want = & $py -c "import sys; print('%d.%d' % sys.version_info[:2])"
    if ($ver -ne $want) { Write-Host "    venv uses Python $ver, rebuilding with $want"; Remove-Item $venv -Recurse -Force }
}
if (-not (Test-Path $vpy)) { Run { & $py -m venv $venv } }
Run { & $vpy -m pip install --upgrade pip --quiet --disable-pip-version-check }
Run { & $vpy -m pip install -r requirements-dev.txt --quiet --disable-pip-version-check }

# ---------- 3. tests ----------
if ($SkipTests) { Step 3 "Skipping tests" }
else { Step 3 "Running tests"; Run { & $vpy -m pytest -q } }

# ---------- 4. assets ----------
Step 4 "Generating icons and installer artwork"
Run { & $vpy scripts\make_assets.py }

# ---------- 5. app bundle ----------
Step 5 "Bundling the app with PyInstaller (a few minutes)"
foreach ($d in "build", "dist") { if (Test-Path $d) { Remove-Item $d -Recurse -Force } }
Run { & $vpy -m PyInstaller installer\synvox.spec --noconfirm --clean --log-level WARN }
$appExe = "dist\SynvoxInvoiceExtractor\SynvoxInvoiceExtractor.exe"
if (-not (Test-Path $appExe)) { Fail "PyInstaller did not produce $appExe" }

# ---------- 6. smoke test the bundle ----------
Step 6 "Smoke-testing the built app"
$report = "dist\SynvoxInvoiceExtractor\selftest.txt"
if (Test-Path $report) { Remove-Item $report }
$proc = Start-Process -FilePath $appExe -ArgumentList "--selftest" -PassThru
$done = $proc.WaitForExit(180000)
$result = if (Test-Path $report) { (Get-Content $report -Raw).Trim() } else { "(no report written)" }
if (-not $done) { $proc.Kill(); Fail "the app did not finish its self-test in 3 minutes. Last stages:`n$result" }
Remove-Item $report -ErrorAction SilentlyContinue
$last = ($result -split "`n")[-1]
if (-not $last.StartsWith("OK")) { Fail "self-test failed:`n$result" }
Write-Host "    $last"

# ---------- 7. installer ----------
Step 7 "Compiling the installer with Inno Setup"
$iscc = (Get-Command iscc -ErrorAction SilentlyContinue).Source
if (-not $iscc) {
    $iscc = @("${env:ProgramFiles(x86)}\Inno Setup 6\ISCC.exe", "$env:ProgramFiles\Inno Setup 6\ISCC.exe",
              "$env:LOCALAPPDATA\Programs\Inno Setup 6\ISCC.exe") | Where-Object { Test-Path $_ } | Select-Object -First 1
}
if (-not $iscc) { Fail "Inno Setup 6 not found. Install it with:  winget install JRSoftware.InnoSetup" }
Run { & $iscc /Q "/DAppVersion=$Version" installer\synvox.iss }

$out = Resolve-Path "installer\Output\Synvox-Invoice-Extractor-Setup-$Version.exe"
$mb = [math]::Round((Get-Item $out).Length / 1MB, 1)
Write-Host "`nDone: $out ($mb MB)" -ForegroundColor Green
