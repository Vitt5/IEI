// Búsqueda de ONGD: formulario (POST /api/busqueda) + mapa con TODAS las entidades (GET /api/entidades).
// El mapa siempre muestra todas; la búsqueda solo cambia el color de las que coinciden.

const ESTILO_NORMAL = { radius: 5, color: "#ffffff", weight: 1, fillColor: "#2b7bb9", fillOpacity: 0.8 };
const ESTILO_RESALTADO = { radius: 7, color: "#22272b", weight: 1.5, fillColor: "#f08c00", fillOpacity: 1 };

// Encuadre inicial: península, Baleares y Canarias
const LIMITES_ESPANA = [[27.4, -18.4], [43.9, 4.4]];

const formulario = document.getElementById("formulario");
const selectAmbito = document.getElementById("ambito");
const botonBuscar = document.getElementById("btn-buscar");
const lista = document.getElementById("lista");
const resumen = document.getElementById("resumen");
const error = document.getElementById("error");
const estadoMapa = document.getElementById("estado-mapa");
const campoProvincia = document.getElementById("provincia");

// ---------- Mapa ----------

const mapa = L.map("mapa", { preferCanvas: true });
L.tileLayer("https://tile.openstreetmap.org/{z}/{x}/{y}.png", {
  attribution: '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a>',
  maxZoom: 19,
}).addTo(mapa);
mapa.fitBounds(LIMITES_ESPANA);

const marcadores = new Map(); // id de entidad -> marcador
let resaltados = new Set();

function htmlPopup(e) {
  const lugar = [e.codigo_postal, e.localidad].filter(Boolean).join(" ");
  const web = e.url
    ? `<p><a href="${esc(e.url)}" target="_blank" rel="noopener">Visitar la web</a></p>`
    : "";
  const descripcion = e.descripcion
    ? `<p class="popup-descripcion">${esc(recortar(e.descripcion, 220))}</p>`
    : "";
  return `
    <div class="popup">
      <p class="popup-nombre">${esc(e.nombre)}</p>
      <p>${esc(e.ambito_texto)}</p>
      <p>${esc(e.direccion || "Sin dirección")}<br>${esc(lugar)} (${esc(e.provincia)})</p>
      ${e.contacto ? `<p>${esc(e.contacto)}</p>` : ""}
      ${descripcion}
      ${web}
    </div>`;
}

function recortar(texto, max) {
  return texto.length > max ? texto.slice(0, max).trimEnd() + "…" : texto;
}

async function cargarMapa() {
  try {
    const entidades = await pedirJSON(`${API_BUSQUEDA}/api/entidades`);
    prepararSugerencias(entidades);
    let conCoordenadas = 0;
    for (const e of entidades) {
      if (e.latitud == null || e.longitud == null) continue;
      const m = L.circleMarker([e.latitud, e.longitud], ESTILO_NORMAL)
        .bindPopup(htmlPopup(e), { maxWidth: 300 })
        .addTo(mapa);
      m.on("click", () => marcarActivo(e.id));
      marcadores.set(e.id, m);
      conCoordenadas++;
    }
    if (entidades.length === 0) {
      estadoMapa.textContent = "El almacén está vacío. Carga datos desde la página Carga.";
    } else {
      totalEnMapa = conCoordenadas;
      actualizarZona();
      mapa.on("moveend", () => {
        clearTimeout(temporizadorZona);
        temporizadorZona = setTimeout(actualizarZona, 300);
      });
    }
  } catch (err) {
    estadoMapa.textContent = err.message;
  }
}

// ---------- Zona visible (GET /api/entidades/zona) ----------

let totalEnMapa = 0;
let temporizadorZona = null;
let peticionZona = 0;

// Pregunta a la API qué entidades hay en el rectángulo que se ve y lo indica bajo el mapa
async function actualizarZona() {
  const b = mapa.getBounds();
  const params = new URLSearchParams({
    min_lat: Math.max(b.getSouth(), -90).toFixed(5), min_lon: Math.max(b.getWest(), -180).toFixed(5),
    max_lat: Math.min(b.getNorth(), 90).toFixed(5), max_lon: Math.min(b.getEast(), 180).toFixed(5),
  });
  const estaPeticion = ++peticionZona;
  try {
    const enZona = await pedirJSON(`${API_BUSQUEDA}/api/entidades/zona?${params}`);
    if (estaPeticion !== peticionZona) return; // ya hay una petición más reciente
    const n = enZona.length.toLocaleString("es");
    estadoMapa.textContent = `${n} ${enZona.length === 1 ? "entidad" : "entidades"} en la zona visible `
      + `(${totalEnMapa.toLocaleString("es")} en total en el mapa).`;
  } catch {
    if (estaPeticion === peticionZona) {
      estadoMapa.textContent = `${totalEnMapa.toLocaleString("es")} entidades en el mapa.`;
    }
  }
}

function resaltar(ids) {
  // Devuelve los que estaban resaltados a su estilo normal y resalta los nuevos
  for (const id of resaltados) marcadores.get(id)?.setStyle(ESTILO_NORMAL);
  resaltados = new Set(ids);
  const puntos = [];
  for (const id of resaltados) {
    const m = marcadores.get(id);
    if (!m) continue;
    m.setStyle(ESTILO_RESALTADO).bringToFront();
    puntos.push(m.getLatLng());
  }
  // Encuadra el mapa sobre los resultados
  if (puntos.length > 0) {
    mapa.flyToBounds(L.latLngBounds(puntos).pad(0.2), { maxZoom: 13, duration: 0.8 });
  }
}

// ---------- Sugerencias al escribir (localidad y provincia) ----------
// Con las entidades que ya se piden para el mapa se sacan las localidades y provincias que hay en
// el almacén. Al escribir se despliega una lista con las que contienen lo escrito, sin importar
// mayúsculas ni tildes ("giro" -> "Girona"), y se puede elegir con el ratón o con las flechas y
// Enter. Si hay una provincia escrita, en localidad solo se sugieren las de esa provincia.
// (No se usa <datalist> porque Firefox no lo muestra en campos con autocomplete="off".)

let localidadesPorProvincia = new Map(); // provincia -> Set de localidades
const MAX_SUGERENCIAS = 8;

function sinTildes(texto) {
  return texto.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();
}

function prepararSugerencias(entidades) {
  localidadesPorProvincia = new Map();
  for (const e of entidades) {
    if (!e.provincia || !e.localidad) continue;
    if (!localidadesPorProvincia.has(e.provincia)) localidadesPorProvincia.set(e.provincia, new Set());
    localidadesPorProvincia.get(e.provincia).add(e.localidad);
  }
}

function opcionesProvincia() {
  return [...localidadesPorProvincia.keys()];
}

function opcionesLocalidad() {
  const escrita = sinTildes(campoProvincia.value.trim());
  const localidades = new Set();
  for (const [provincia, locs] of localidadesPorProvincia) {
    if (!escrita || sinTildes(provincia).includes(escrita)) locs.forEach((l) => localidades.add(l));
  }
  return [...localidades];
}

function autocompletar(campo, obtenerOpciones) {
  const listaSug = document.getElementById(campo.getAttribute("aria-controls"));
  let activa = -1;

  function cerrar() {
    listaSug.hidden = true;
    campo.setAttribute("aria-expanded", "false");
    activa = -1;
  }

  function elegir(valor) {
    campo.value = valor;
    cerrar();
    campo.dispatchEvent(new Event("input"));   // p. ej. al elegir provincia se filtran las localidades
    cerrar();
  }

  function mostrar() {
    const escrito = sinTildes(campo.value.trim());
    const coinciden = obtenerOpciones()
      .filter((o) => sinTildes(o).includes(escrito) && sinTildes(o) !== escrito)
      .sort((a, b) => a.localeCompare(b, "es"))
      .slice(0, MAX_SUGERENCIAS);
    listaSug.replaceChildren(...coinciden.map((valor) => {
      const li = document.createElement("li");
      li.textContent = valor;
      li.setAttribute("role", "option");
      // mousedown y no click: si no, el campo pierde el foco y la lista se cierra antes de elegir
      li.addEventListener("mousedown", (ev) => { ev.preventDefault(); elegir(valor); });
      return li;
    }));
    activa = -1;
    listaSug.hidden = coinciden.length === 0;
    campo.setAttribute("aria-expanded", String(!listaSug.hidden));
  }

  function marcar(nueva) {
    const items = listaSug.children;
    if (!items.length) return;
    activa = (nueva + items.length) % items.length;
    [...items].forEach((li, i) => li.classList.toggle("activa", i === activa));
  }

  campo.addEventListener("input", mostrar);
  campo.addEventListener("focus", mostrar);
  campo.addEventListener("blur", cerrar);
  campo.addEventListener("keydown", (ev) => {
    if (listaSug.hidden) return;
    if (ev.key === "ArrowDown") { ev.preventDefault(); marcar(activa + 1); }
    else if (ev.key === "ArrowUp") { ev.preventDefault(); marcar(activa - 1); }
    else if (ev.key === "Enter" && activa >= 0) { ev.preventDefault(); elegir(listaSug.children[activa].textContent); }
    else if (ev.key === "Escape") cerrar();
  });
}

autocompletar(document.getElementById("localidad"), opcionesLocalidad);
autocompletar(campoProvincia, opcionesProvincia);

// ---------- Desplegable de tipos ----------

async function cargarAmbitos() {
  try {
    const ambitos = await pedirJSON(`${API_BUSQUEDA}/api/ambitos`);
    for (const a of ambitos) selectAmbito.add(new Option(a.texto, a.valor));
  } catch {
    // Si la API no responde ya lo indica el mapa; el desplegable se queda con "Todos los tipos"
  }
}

// ---------- Búsqueda ----------

function filtros() {
  const datos = {};
  for (const campo of ["localidad", "codigo_postal", "provincia", "ambito"]) {
    const valor = formulario.elements[campo].value.trim();
    datos[campo] = valor || null;
  }
  return datos;
}

async function buscar(evento) {
  evento.preventDefault();
  error.hidden = true;
  botonBuscar.disabled = true;
  botonBuscar.textContent = "Buscando…";
  try {
    const resultados = await pedirJSON(`${API_BUSQUEDA}/api/busqueda`, {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(filtros()),
    });
    pintarResultados(resultados);
    resaltar(resultados.map((r) => r.id));
  } catch (err) {
    error.textContent = err.message;
    error.hidden = false;
  } finally {
    botonBuscar.disabled = false;
    botonBuscar.textContent = "Buscar";
  }
}

function pintarResultados(resultados) {
  lista.replaceChildren();
  if (resultados.length === 0) {
    resumen.textContent = "Ninguna entidad cumple esos filtros.";
    return;
  }
  const n = resultados.length.toLocaleString("es");
  resumen.textContent = resultados.length === 1 ? "1 entidad encontrada" : `${n} entidades encontradas`;

  for (const e of resultados) {
    const li = document.createElement("li");
    const tieneMapa = marcadores.has(e.id);
    li.innerHTML = `
      <button type="button" class="resultado" data-id="${e.id}">
        <strong>${esc(e.nombre)}</strong>
        <span>${esc(e.localidad)} (${esc(e.provincia)}), ${esc(e.ambito_texto)}${tieneMapa ? "" : ". Sin ubicación en el mapa"}</span>
      </button>`;
    lista.append(li);
  }
}

// Clic en un resultado: centra el mapa en su pin y abre el pop-up
lista.addEventListener("click", (evento) => {
  const boton = evento.target.closest(".resultado");
  if (!boton) return;
  const id = Number(boton.dataset.id);
  marcarActivo(id);
  const m = marcadores.get(id);
  if (m) {
    mapa.flyTo(m.getLatLng(), Math.max(mapa.getZoom(), 14), { duration: 0.8 });
    mapa.once("moveend", () => m.openPopup());
  }
});

function marcarActivo(id) {
  for (const b of lista.querySelectorAll(".resultado.activo")) b.classList.remove("activo");
  const boton = lista.querySelector(`.resultado[data-id="${id}"]`);
  if (boton) {
    boton.classList.add("activo");
    boton.scrollIntoView({ block: "nearest" });
  }
}

// Cancelar: limpia el formulario, los resultados y el resaltado del mapa
formulario.addEventListener("reset", () => {
  lista.replaceChildren();
  error.hidden = true;
  resumen.textContent = "Rellena algún campo y pulsa Buscar.";
  resaltar([]);
  mapa.closePopup();
  mapa.flyToBounds(LIMITES_ESPANA, { duration: 0.8 });
});

formulario.addEventListener("submit", buscar);

cargarAmbitos();
cargarMapa();
