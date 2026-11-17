param(
    [Parameter(Mandatory = $true)][string]$Exe,
    [int]$TimeoutSeconds = 150
)

$out = Join-Path $env:TEMP "nerdstalker_smoke.txt"
Remove-Item $out -ErrorAction SilentlyContinue
$env:NERDSTALKER_SMOKE_TEST = "1"
$env:NERDSTALKER_SMOKE_OUT = $out

$p = Start-Process -FilePath $Exe -PassThru
$null = $p.Handle
if (-not $p.WaitForExit($TimeoutSeconds * 1000)) {
    $p.Kill()
    Write-Host "TIMEOUT after $TimeoutSeconds seconds"
    if (Test-Path $out) { Get-Content $out }
    exit 1
}
if (Test-Path $out) { Get-Content $out } else { Write-Host "no smoke output file" }
Write-Host "exit code: $($p.ExitCode)"
exit $p.ExitCode
