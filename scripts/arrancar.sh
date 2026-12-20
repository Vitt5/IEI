#!/usr/bin/env bash
# Arranca todos los servicios de ONG Finder en Mac/Linux (equivalente a arrancar.ps1 de Windows):
#   - Wrapper CV       -> http://localhost:8001/docs
#   - Wrapper CAT      -> http://localhost:8002/docs
#   - Wrapper CAN      -> http://localhost:8003/docs
#   - API de búsqueda  -> http://localhost:8000/docs
#   - API de carga     -> http://localhost:8010/docs
#   - Frontend (HTTP)  -> http://localhost:8080/busqueda.html  (cambiable con PUERTO_WEB)
#
# Uso (desde cualquier carpeta):   ./scripts/arrancar.sh
# Todos los servicios corren en esta terminal; Ctrl+C los para todos.
# En la máquina virtual, para poder entrar desde otro ordenador:   HOST=0.0.0.0 ./scripts/arrancar.sh
# La salida de cada servicio se guarda en logs/<servicio>.log

set -u

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
LOGS="$ROOT/logs"
HOST="${HOST:-127.0.0.1}"   # 127.0.0.1 = solo este ordenador
PUERTO_WEB="${PUERTO_WEB:-8080}"   # si el 8080 está ocupado: PUERTO_WEB=8081 ./scripts/arrancar.sh
mkdir -p "$LOGS"

if [ -x "$ROOT/.venv/bin/python" ]; then
    PYTHON="$ROOT/.venv/bin/python"
else
    PYTHON="$(command -v python3 || command -v python)"
fi

# Servicios: nombre | puerto | comando
SERVICIOS=(
    "wrapper_cv|8001|$PYTHON -m uvicorn ongfinder.wrappers.wrapper_cv:app --port 8001 --app-dir src --host $HOST"
    "wrapper_cat|8002|$PYTHON -m uvicorn ongfinder.wrappers.wrapper_cat:app --port 8002 --app-dir src --host $HOST"
    "wrapper_can|8003|$PYTHON -m uvicorn ongfinder.wrappers.wrapper_can:app --port 8003 --app-dir src --host $HOST"
    "api_busqueda|8000|$PYTHON -m uvicorn ongfinder.apis.api_busqueda:app --port 8000 --app-dir src --host $HOST"
    "api_carga|8010|$PYTHON -m uvicorn ongfinder.apis.api_carga:app --port 8010 --app-dir src --host $HOST"
    "frontend|$PUERTO_WEB|$PYTHON -m http.server $PUERTO_WEB --directory frontend --bind $HOST"
)

puerto_ocupado() {
    # Se mira en IPv4 y en IPv6: otro programa puede estar solo en uno de los dos y el
    # navegador (que entra por "localhost") podría acabar en él.
    "$PYTHON" - "$1" <<'EOF'
import socket, sys
puerto = int(sys.argv[1])
for familia, direccion in ((socket.AF_INET, "127.0.0.1"), (socket.AF_INET6, "::1")):
    try:
        with socket.socket(familia) as s:
            s.settimeout(0.5)
            if s.connect_ex((direccion, puerto)) == 0:
                sys.exit(0)
    except OSError:
        pass
sys.exit(1)
EOF
}

# 1. Comprobar que ningún puerto está ocupado (no se mata nada que ya esté corriendo)
ocupados=()
for s in "${SERVICIOS[@]}"; do
    IFS="|" read -r nombre puerto _ <<< "$s"
    if puerto_ocupado "$puerto"; then
        ocupados+=("$puerto ($nombre)")
    fi
done
if [ ${#ocupados[@]} -gt 0 ]; then
    echo "[ERROR] Estos puertos ya están en uso:"
    for o in "${ocupados[@]}"; do echo "   - $o"; done
    echo "Cierra lo que los esté usando (puedes verlo con: lsof -i :PUERTO) y vuelve a ejecutar el script."
    exit 1
fi

# 2. Arrancar los servicios en segundo plano
PIDS=()
parar() {
    echo ""
    echo "Parando servicios..."
    kill "${PIDS[@]}" 2>/dev/null
    wait 2>/dev/null
    echo "Listo."
    exit 0
}
trap parar INT TERM

echo "Arrancando ONG Finder desde: $ROOT"
echo "Usando Python: $PYTHON"
echo ""

cd "$ROOT"
for s in "${SERVICIOS[@]}"; do
    IFS="|" read -r nombre puerto comando <<< "$s"
    $comando > "$LOGS/$nombre.log" 2>&1 &
    PIDS+=($!)
done

# 3. Esperar a que respondan (máx. 20 s) e informar
sleep 1
for _ in $(seq 1 20); do
    listos=0
    for s in "${SERVICIOS[@]}"; do
        IFS="|" read -r _ puerto _ <<< "$s"
        puerto_ocupado "$puerto" && listos=$((listos + 1))
    done
    [ "$listos" -eq ${#SERVICIOS[@]} ] && break
    sleep 1
done

i=0
for s in "${SERVICIOS[@]}"; do
    IFS="|" read -r nombre puerto _ <<< "$s"
    if kill -0 "${PIDS[$i]}" 2>/dev/null && puerto_ocupado "$puerto"; then
        echo "  [OK]    $nombre -> puerto $puerto"
    else
        echo "  [FALLO] $nombre -> mira logs/$nombre.log"
    fi
    i=$((i + 1))
done

echo ""
echo "  - Página de búsqueda : http://localhost:$PUERTO_WEB/busqueda.html"
echo "  - Página de carga    : http://localhost:$PUERTO_WEB/carga.html"
echo "  - API de búsqueda    : http://localhost:8000/docs"
echo "  - API de carga       : http://localhost:8010/docs"
echo "  - Wrappers           : http://localhost:8001/docs  8002/docs  8003/docs"
echo ""
echo "Ctrl+C para pararlo todo."

wait
