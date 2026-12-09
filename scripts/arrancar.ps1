<#
Arranca todos los servicios locales de ONG Finder en ventanas de terminal separadas:
  - Wrapper CV       -> http://localhost:8001/docs
  - Wrapper CAT      -> http://localhost:8002/docs
  - Wrapper CAN      -> http://localhost:8003/docs
  - API de búsqueda  -> http://localhost:8000/docs
  - API de carga     -> http://localhost:8010/docs
  - Frontend (HTTP)  -> http://localhost:8080/busqueda.html  (si existe la carpeta frontend/)
#>

$ErrorActionPreference = "Stop"

$Root = Split-Path -Parent $PSScriptRoot
$VenvPython = Join-Path $Root ".venv\Scripts\python.exe"
$Python = if (Test-Path $VenvPython) { $VenvPython } else { "python" }

function Start-Servicio {
    param(
        [string]$Titulo,
        [string]$Comando,
        [string]$Directorio = $Root
    )
    $script = "`$Host.UI.RawUI.WindowTitle = '$Titulo'; Set-Location '$Directorio'; Write-Host '=== $Titulo ===' -ForegroundColor Cyan; $Comando"
    Start-Process powershell -ArgumentList "-NoExit", "-Command", $script
}

Write-Host "Arrancando ONG Finder desde: $Root" -ForegroundColor Green
Write-Host "Usando Python: $Python" -ForegroundColor DarkGray
Write-Host ""

# 1. Wrappers (APIs de las fuentes)
Start-Servicio -Titulo "Wrapper CV (8001)"  -Comando "& '$Python' -m uvicorn ongfinder.wrappers.wrapper_cv:app --port 8001 --app-dir src"
Start-Servicio -Titulo "Wrapper CAT (8002)" -Comando "& '$Python' -m uvicorn ongfinder.wrappers.wrapper_cat:app --port 8002 --app-dir src"
Start-Servicio -Titulo "Wrapper CAN (8003)" -Comando "& '$Python' -m uvicorn ongfinder.wrappers.wrapper_can:app --port 8003 --app-dir src"

# 2. APIs principales (búsqueda y carga)
Start-Servicio -Titulo "API Busqueda (8000)" -Comando "& '$Python' -m uvicorn ongfinder.apis.api_busqueda:app --port 8000 --app-dir src"
Start-Servicio -Titulo "API Carga (8010)"    -Comando "& '$Python' -m uvicorn ongfinder.apis.api_carga:app --port 8010 --app-dir src"

# 3. Servidor del frontend (solo si existe la carpeta frontend/)
$FrontendDir = Join-Path $Root "frontend"
$TieneFrontend = Test-Path $FrontendDir
if ($TieneFrontend) {
    Start-Servicio -Titulo "Frontend HTTP (8080)" -Comando "& '$Python' -m http.server 8080" -Directorio $FrontendDir
} else {
    Write-Host "[AVISO] No existe la carpeta 'frontend/' en esta rama; se omite el servidor HTTP del puerto 8080." -ForegroundColor Yellow
}

Write-Host ""
Write-Host "Servicios lanzados:" -ForegroundColor Green
Write-Host "  - API de búsqueda : http://localhost:8000/docs"
Write-Host "  - Wrapper CV      : http://localhost:8001/docs"
Write-Host "  - Wrapper CAT     : http://localhost:8002/docs"
Write-Host "  - Wrapper CAN     : http://localhost:8003/docs"
Write-Host "  - API de carga    : http://localhost:8010/docs"
if ($TieneFrontend) {
    Write-Host "  - Página web      : http://localhost:8080/busqueda.html"
}
