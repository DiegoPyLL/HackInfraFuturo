<#
Publica chile-law (servidor MCP) en internet: lo levanta en HTTP y abre el túnel de ngrok con el dominio fijo.

    powershell -ExecutionPolicy Bypass -File scripts\publicar_mcp.ps1
    powershell -ExecutionPolicy Bypass -File scripts\publicar_mcp.ps1 -Dominio tu-nombre.ngrok-free.app -Puerto 8000

Requisitos (una sola vez, ver docs/PUBLICAR_MCP.md): ngrok instalado, `ngrok config add-authtoken <token>` y el
dominio estático en NGROK_DOMINIO (en .env) o en -Dominio. Ctrl+C cierra el túnel y el servidor.
#>
param(
    [string]$Dominio = "",
    [int]$Puerto = 8000
)
$ErrorActionPreference = "Stop"
$raiz = Split-Path -Parent $PSScriptRoot
Set-Location $raiz

if (-not $Dominio -and (Test-Path ".env")) {
    $linea = Get-Content ".env" | Where-Object { $_ -match '^\s*NGROK_DOMINIO\s*=\s*(\S+)' } | Select-Object -First 1
    if ($linea) { $Dominio = ($linea -replace '^\s*NGROK_DOMINIO\s*=\s*', '').Trim() }
}
if (-not $Dominio) { throw "Falta el dominio: agrega NGROK_DOMINIO=tu-nombre.ngrok-free.app al .env o usa -Dominio." }

$ngrok = (Get-Command ngrok -ErrorAction SilentlyContinue).Source
if (-not $ngrok) {
    $ngrok = Get-ChildItem "$env:LOCALAPPDATA\Microsoft\WinGet\Packages" -Recurse -Filter ngrok.exe -ErrorAction SilentlyContinue |
        Select-Object -First 1 -ExpandProperty FullName
}
if (-not $ngrok) { throw "No encuentro ngrok. Instálalo con: winget install Ngrok.Ngrok" }
& $ngrok config check *> $null
if ($LASTEXITCODE -ne 0) { throw "ngrok no tiene authtoken. Corre una vez: ngrok config add-authtoken <tu token>" }

New-Item -ItemType Directory -Force "out" | Out-Null
Write-Host "Levantando chile-law en http://127.0.0.1:$Puerto/mcp ..."
$servidor = Start-Process -FilePath "uv" -ArgumentList @("run", "python", "-m", "hif.servidor_mcp", "--http", "--port", "$Puerto") `
    -PassThru -NoNewWindow -RedirectStandardError "out\servidor_mcp.log"
try {
    $listo = $false
    for ($i = 0; $i -lt 40 -and -not $listo; $i++) {
        Start-Sleep -Milliseconds 500
        $listo = (Test-NetConnection 127.0.0.1 -Port $Puerto -InformationLevel Quiet -WarningAction SilentlyContinue)
    }
    if (-not $listo) { throw "El servidor no arrancó. Revisa out\servidor_mcp.log" }
    Write-Host ""
    Write-Host "  URL para claude.ai:  https://$Dominio/mcp" -ForegroundColor Green
    Write-Host "  Probar desde otra terminal:  uv run python scripts\probar_mcp_publico.py https://$Dominio/mcp"
    Write-Host ""
    & $ngrok http "--url=https://$Dominio" $Puerto
}
finally {
    if ($servidor -and -not $servidor.HasExited) { Stop-Process -Id $servidor.Id -Force }
    Write-Host "Servidor y túnel cerrados."
}
