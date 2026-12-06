$ErrorActionPreference = 'Stop'
Set-Location -LiteralPath $PSScriptRoot
$projectPython = Join-Path $PSScriptRoot '.venv/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $projectPython)) {
    $runtimeRoot = Join-Path $env:LOCALAPPDATA 'Python'
    $runtime = Get-ChildItem -LiteralPath $runtimeRoot -Directory -Filter 'pythoncore-*' -ErrorAction SilentlyContinue |
        Sort-Object Name -Descending | ForEach-Object { Join-Path $_.FullName 'python.exe' } |
        Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
    if ($runtime) { & $runtime -m venv .venv }
    else { py -3 -m venv .venv }
    if ($LASTEXITCODE -ne 0) { throw 'Install Python 3.11 or newer, then run this launcher again.' }
}
& $projectPython -m pip install -r requirements.txt
if ($LASTEXITCODE -ne 0) { throw 'Dependencies could not be installed. Check your connection.' }
& $projectPython -m unittest discover -s tests -v
if ($LASTEXITCODE -ne 0) { throw 'Tests failed. Review the output before starting the app.' }
Write-Host 'Coop Ledger: http://127.0.0.1:5001' -ForegroundColor Green
Write-Host 'Sign in manually. Local admin account: instance/admin-credentials.txt. Press Ctrl+C to stop.'
& $projectPython app.py
