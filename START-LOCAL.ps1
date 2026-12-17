$ErrorActionPreference = 'Stop'
$previewRoot = $PSScriptRoot
$previewPython = Join-Path (Split-Path (Split-Path $previewRoot)) 'work\venv\Scripts\python.exe'
if (-not (Test-Path -LiteralPath $previewPython)) {
    $previewPython = Join-Path $previewRoot '.venv\Scripts\python.exe'
    if (-not (Test-Path -LiteralPath $previewPython)) {
        py -3.12 -m venv (Join-Path $previewRoot '.venv')
        if ($LASTEXITCODE -ne 0) { throw 'Python 3.12 is required.' }
    }
    & $previewPython -m pip install --no-binary=SQLAlchemy -r (Join-Path $previewRoot 'requirements-local.txt')
    if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed.' }
}
if (-not (Get-NetTCPConnection -LocalPort 8010 -State Listen -ErrorAction SilentlyContinue)) {
    $previewArgs = @('-X','utf8',('"' + (Join-Path $previewRoot 'local_server.py') + '"'))
    $previewProcess = Start-Process -FilePath $previewPython -ArgumentList $previewArgs -WorkingDirectory $previewRoot -WindowStyle Hidden -RedirectStandardOutput (Join-Path $previewRoot 'server.stdout.log') -RedirectStandardError (Join-Path $previewRoot 'server.stderr.log') -PassThru
    $previewProcess.Id | Set-Content -LiteralPath (Join-Path $previewRoot 'server.pid')
    Write-Output "Started Sylva Twin, PID $($previewProcess.Id)"
}
Write-Output 'ML preview: http://127.0.0.1:8010/ml/'
Write-Output 'Original application: http://127.0.0.1:8010/'
