// URLs de las APIs. Se usa el mismo host desde el que se abre la página, para que funcione
// igual en local (localhost) que en la máquina virtual (IP de la VM) sin tocar nada.
// Si se abre el HTML como fichero (file://) no hay host, así que se usa localhost.
const HOST = window.location.hostname || "localhost";

const API_BUSQUEDA = `http://${HOST}:8000`;
const API_CARGA = `http://${HOST}:8010`;

// Escapa texto que viene de la BD antes de meterlo en HTML (evita inyectar etiquetas)
function esc(texto) {
  return String(texto ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

// Lanza la petición y devuelve el JSON; si falla, lanza un Error con un mensaje legible
async function pedirJSON(url, opciones = {}) {
  let respuesta;
  try {
    respuesta = await fetch(url, opciones);
  } catch {
    const base = new URL(url).origin;
    throw new Error(`No se puede conectar con ${base}. Comprueba que la API está arrancada.`);
  }
  const datos = await respuesta.json().catch(() => null);
  if (!respuesta.ok) {
    let detalle = datos?.detail;
    if (Array.isArray(detalle)) detalle = detalle.map((d) => d.msg).join("; ");
    throw new Error(detalle || `La API ha respondido con el error ${respuesta.status}.`);
  }
  return datos;
}
