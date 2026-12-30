# Runs Setup the way winget does (no questions), checks the installed app, and uninstalls it the same way.
$ErrorActionPreference = "Stop"
$key = "HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\{6F0D2C7A-5B1E-4C39-9A6E-2D8B7A41C5F3}_is1"
$quiet = "/SP-", "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART"

function Wait-For($process, $what) {
  if (-not $process.WaitForExit(180000)) { $process.Kill(); throw "$what is still waiting for something" }
  if ($process.ExitCode -ne 0) { throw "$what exited with $($process.ExitCode)" }
}

$setup = Get-Item installer\Output\Synvox-Invoice-Extractor-Setup-*.exe
Wait-For (Start-Process $setup -ArgumentList $quiet -PassThru) "Setup"
$entry = Get-ItemProperty $key
$dir = $entry.InstallLocation.TrimEnd("\")
"Installed $($entry.DisplayName) $($entry.DisplayVersion) in $dir"

$app = Start-Process "$dir\SynvoxInvoiceExtractor.exe" -PassThru
Start-Sleep -Seconds 20
if ($app.HasExited) { throw "the app closed by itself with code $($app.ExitCode)" }
"The app started and stayed up"
$app | Stop-Process -Force
Start-Sleep -Seconds 2

Wait-For (Start-Process "$dir\unins000.exe" -ArgumentList $quiet[1..3] -PassThru) "Uninstall"
foreach ($i in 1..30) { if (-not (Test-Path $key)) { break }; Start-Sleep -Seconds 1 }
if (Test-Path $key) { throw "the uninstall entry is still there" }
if (Test-Path "$dir\SynvoxInvoiceExtractor.exe") { throw "the app is still there" }
"Uninstalled cleanly"
