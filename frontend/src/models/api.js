// Cliente HTTP de la API de Django. Las rutas /api/* llegan a Django a
// través del proxy de Next (next.config.mjs), así la cookie de sesión
// funciona sola.

export class ErrorApi extends Error {
  constructor(mensaje, estado, sinSesion, campos = {}) {
    super(mensaje);
    this.estado = estado;
    // Django REST Framework responde { detail } cuando no hay sesión.
    this.sinSesion = sinSesion;
    // Errores de un formulario, por campo: { nombre: "Este campo es obligatorio." }
    this.campos = campos;
  }
}

function leerCookie(nombre) {
  const fila = document.cookie.split("; ").find((c) => c.startsWith(`${nombre}=`));
  return fila ? decodeURIComponent(fila.split("=")[1]) : null;
}

async function asegurarCsrf() {
  if (!leerCookie("csrftoken")) {
    await fetch("/api/auth/csrf", { credentials: "same-origin" });
  }
  return leerCookie("csrftoken");
}

// `datos` puede ser un objeto (se envía como JSON) o un FormData (archivos:
// el navegador pone solo el Content-Type multipart con su separador).
export async function api(ruta, { metodo = "GET", datos } = {}) {
  const cabeceras = { Accept: "application/json" };
  const esFormulario = datos instanceof FormData;
  if (metodo !== "GET") {
    if (!esFormulario) cabeceras["Content-Type"] = "application/json";
    cabeceras["X-CSRFToken"] = await asegurarCsrf();
  }
  let cuerpo;
  if (datos !== undefined) cuerpo = esFormulario ? datos : JSON.stringify(datos);
  const respuesta = await fetch(`/api/${ruta}`, {
    method: metodo,
    headers: cabeceras,
    body: cuerpo,
    credentials: "same-origin",
  });
  // 204 (por ejemplo al eliminar) no trae cuerpo.
  const json = respuesta.status === 204 ? {} : await respuesta.json().catch(() => ({}));
  if (!respuesta.ok) {
    const sinSesion = respuesta.status === 403 && "detail" in json && !("detalle" in json);
    throw new ErrorApi(
      json.detalle || json.detail || `Error ${respuesta.status} del servidor.`,
      respuesta.status,
      sinSesion,
      json.campos || {},
    );
  }
  return json;
}
