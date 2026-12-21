// Carga del almacén: POST /api/carga con las fuentes marcadas, DELETE /api/almacen para vaciarlo.

const NOMBRES = { cv: "Comunitat Valenciana", cat: "Catalunya", canarias: "Canarias" };

const formulario = document.getElementById("formulario");
const todas = document.getElementById("todas");
const casillas = [...document.querySelectorAll('input[name="fuente"]')];
const botonCargar = document.getElementById("btn-cargar");
const botonBorrar = document.getElementById("btn-borrar");
const confirmarBorrado = document.getElementById("confirmar-borrado");
const resultados = document.getElementById("resultados");
const error = document.getElementById("error");
const estadoAlmacen = document.getElementById("estado-almacen");

const MENSAJE_INICIAL = resultados.innerHTML;
let ocupado = false;

// ---------- Estado del almacén ----------

// Entidades de cada fuente en el almacén ({cv: 9, cat: 0, canarias: 9}), según la última consulta
let cargadas = {};

async function actualizarEstado() {
  try {
    const { total, fuentes } = await pedirJSON(`${API_CARGA}/api/almacen`);
    estadoAlmacen.innerHTML = total === 0
      ? "El almacén está vacío."
      : `Ahora hay <strong>${total.toLocaleString("es")}</strong> ${total === 1 ? "entidad" : "entidades"} en el almacén.`;
    cargadas = fuentes || {};
    marcarCargadas();
  } catch (err) {
    estadoAlmacen.textContent = err.message;
  }
}

// Deja marcadas las fuentes que ya están en el almacén y pone a su lado cuántas entidades tienen.
// Volver a cargar una fuente marcada sustituye sus datos (no los duplica).
function marcarCargadas() {
  for (const c of casillas) {
    const n = cargadas[c.value] || 0;
    c.checked = n > 0;
    const etiqueta = document.querySelector(`.ya-cargada[data-fuente="${c.value}"]`);
    if (etiqueta) etiqueta.textContent = n > 0 ? `(cargada: ${n.toLocaleString("es")})` : "";
  }
  sincronizarTodas();
}

// ---------- "Seleccionar todas" ----------

function sincronizarTodas() {
  const marcadas = casillas.filter((c) => c.checked).length;
  todas.checked = marcadas === casillas.length;
  todas.indeterminate = marcadas > 0 && marcadas < casillas.length;
}

todas.addEventListener("change", () => {
  for (const c of casillas) c.checked = todas.checked;
});
for (const c of casillas) c.addEventListener("change", sincronizarTodas);

// ---------- Cargar ----------

function bloquear(si) {
  ocupado = si;
  botonCargar.disabled = si;
  botonBorrar.disabled = si;
  botonCargar.textContent = si ? "Cargando…" : "Cargar";
}

function mostrarError(mensaje) {
  error.textContent = mensaje;
  error.hidden = false;
}

async function cargar(evento) {
  evento.preventDefault();
  if (ocupado) return;
  cancelarConfirmacion();
  error.hidden = true;

  const fuentes = casillas.filter((c) => c.checked).map((c) => c.value);
  if (fuentes.length === 0) {
    mostrarError("Marca al menos una fuente para cargar.");
    return;
  }

  bloquear(true);
  const nombres = fuentes.map((f) => NOMBRES[f]).join(", ");
  const parar = mostrarCargando(nombres);
  try {
    const informe = await pedirJSON(`${API_CARGA}/api/carga`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ fuentes }),
    });
    pintarInforme(informe);
  } catch (err) {
    resultados.innerHTML = MENSAJE_INICIAL;
    mostrarError(err.message);
  } finally {
    parar();
    bloquear(false);
    actualizarEstado();
  }
}

// Indicador con el tiempo transcurrido: la carga puede tardar minutos (bot + IA)
function mostrarCargando(nombres) {
  const inicio = Date.now();
  resultados.innerHTML = `
    <div class="cargando">
      <span class="rueda" aria-hidden="true"></span>
      <p>Cargando ${esc(nombres)}… <span id="cronometro">0:00</span>
        <small>Puede tardar varios minutos: el bot busca coordenadas y códigos postales que faltan.</small>
      </p>
    </div>`;
  const cronometro = document.getElementById("cronometro");
  const intervalo = setInterval(() => {
    const s = Math.floor((Date.now() - inicio) / 1000);
    cronometro.textContent = `${Math.floor(s / 60)}:${String(s % 60).padStart(2, "0")}`;
  }, 1000);
  return () => clearInterval(intervalo);
}

// ---------- Informe ----------

function pintarInforme(informe) {
  resultados.replaceChildren();
  for (const f of informe.fuentes) resultados.append(tarjetaFuente(f));

  const total = document.createElement("p");
  total.className = "total-final";
  total.textContent = `Al terminar hay ${informe.total_en_bd.toLocaleString("es")} entidades en el almacén.`;
  resultados.append(total);
}

function tarjetaFuente(f) {
  const tarjeta = document.createElement("article");
  tarjeta.className = "fuente-informe" + (f.error ? " con-error" : "");

  if (f.error) {
    tarjeta.innerHTML = `
      <h3>${esc(f.comunidad)}</h3>
      <p class="aviso">No se ha podido cargar: ${esc(f.error)}</p>`;
    return tarjeta;
  }

  const anadidos = f.registros.filter((r) => r.estado === "anadido");
  const rechazados = f.registros.filter((r) => r.estado === "rechazado");

  tarjeta.innerHTML = `
    <h3>${esc(f.comunidad)}</h3>
    <p class="nota">Leídos ${f.leidos}, cargados ${f.cargados}, reparados ${f.reparados}, descartados ${f.descartados}.</p>
    ${bloqueRegistros(`Añadidos (${anadidos.length})`, anadidos, false)}
    ${bloqueRegistros(`Rechazados (${rechazados.length})`, rechazados, rechazados.length > 0 && rechazados.length <= 20)}`;
  return tarjeta;
}

function bloqueRegistros(titulo, registros, abierto) {
  if (registros.length === 0) return "";
  const items = registros.map((r) => {
    if (r.estado === "rechazado") {
      return `<li class="rechazado"><span class="marca-estado" aria-label="Rechazado">✗</span>
        <div>${esc(r.nombre)}<div class="motivo">${esc(r.motivo)}</div></div></li>`;
    }
    const reparaciones = r.reparaciones?.length
      ? `<ul>${r.reparaciones.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`
      : "";
    return `<li class="anadido"><span class="marca-estado" aria-label="Añadido">✓</span>
      <div>${esc(r.nombre)}${reparaciones}</div></li>`;
  }).join("");
  return `<details${abierto ? " open" : ""}><summary>${titulo}</summary><ul class="registros">${items}</ul></details>`;
}

// ---------- Cancelar ----------

formulario.addEventListener("reset", () => {
  if (ocupado) return;
  cancelarConfirmacion();
  error.hidden = true;
  resultados.innerHTML = MENSAJE_INICIAL;
  // El "reset" del navegador desmarca las casillas justo después de este evento: luego se vuelven
  // a marcar las fuentes que hay en el almacén
  setTimeout(marcarCargadas, 0);
});

// ---------- Borrar almacén (doble clic para confirmar) ----------

let temporizadorConfirmacion = null;

function cancelarConfirmacion() {
  clearTimeout(temporizadorConfirmacion);
  botonBorrar.classList.remove("confirmando");
  botonBorrar.textContent = "Borrar almacén de datos";
  confirmarBorrado.hidden = true;
}

botonBorrar.addEventListener("click", async () => {
  if (ocupado) return;
  if (!botonBorrar.classList.contains("confirmando")) {
    botonBorrar.classList.add("confirmando");
    botonBorrar.textContent = "Sí, borrar todo";
    confirmarBorrado.hidden = false;
    temporizadorConfirmacion = setTimeout(cancelarConfirmacion, 6000);
    return;
  }

  cancelarConfirmacion();
  error.hidden = true;
  bloquear(true);
  try {
    const { borradas } = await pedirJSON(`${API_CARGA}/api/almacen`, { method: "DELETE" });
    resultados.innerHTML = `<p class="nota">Almacén borrado: se han eliminado ${borradas.toLocaleString("es")} entidades.</p>`;
  } catch (err) {
    mostrarError(err.message);
  } finally {
    bloquear(false);
    actualizarEstado();
  }
});

formulario.addEventListener("submit", cargar);
actualizarEstado();
