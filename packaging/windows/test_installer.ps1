$ErrorActionPreference = "Stop"

$installer = (Get-ChildItem dist-installer\NerdStalker-Setup-*.exe | Select-Object -First 1).FullName
$dir = Join-Path $env:LOCALAPPDATA "Programs\Nerd Stalker"
$exe = Join-Path $dir "nerdstalker.exe"

Write-Host "Installing $installer"
$p = Start-Process -FilePath $installer -ArgumentList "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART", "/CURRENTUSER", "/LOG=$PWD\install.log" -Wait -PassThru
Write-Host "installer exit code: $($p.ExitCode)"
if ($p.ExitCode -ne 0) { Get-Content install.log -Tail 40; throw "install failed" }
if (-not (Test-Path $exe)) { Get-Content install.log -Tail 40; throw "exe not found at $exe" }

& ./packaging/windows/smoke.ps1 -Exe $exe
if ($LASTEXITCODE -ne 0) { throw "smoke test of the installed exe failed" }

Write-Host "Uninstalling"
$u = Start-Process -FilePath (Join-Path $dir "unins000.exe") -ArgumentList "/VERYSILENT", "/SUPPRESSMSGBOXES", "/NORESTART" -Wait -PassThru
Write-Host "uninstaller exit code: $($u.ExitCode)"
Start-Sleep -Seconds 3
if (Test-Path $exe) { throw "exe still present after uninstall" }
Write-Host "install, run and uninstall all OK"
