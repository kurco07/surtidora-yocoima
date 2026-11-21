// Sesión del usuario (login con cookie de Django).

import { api } from "./api";

export function entrar(email, clave) {
  return api("auth/entrar", { metodo: "POST", datos: { email, clave } });
}

export function salir() {
  return api("auth/salir", { metodo: "POST" });
}

// Usuario conectado; falla con ErrorApi.sinSesion si no hay sesión.
export function usuarioActual() {
  return api("auth/yo");
}

// Administrador y gerente de sede entran al panel; lo decide el backend.
export function puedeUsarPanel(usuario) {
  return Boolean(usuario?.puede_usar_panel);
}

// La bandeja de pedidos: administrador, gerente y encargado de despacho.
export function puedeGestionarPedidos(usuario) {
  return Boolean(usuario?.puede_gestionar_pedidos);
}

// Pantalla de entrada según el rol: administrador y gerente al panel, el
// encargado de despacho a la bandeja de pedidos, el resto al POS.
export function rutaDeInicio(usuario) {
  if (puedeUsarPanel(usuario)) return "/panel";
  if (puedeGestionarPedidos(usuario)) return "/panel/pedidos";
  return "/pos";
}

// Accesos rápidos de prueba (solo con `next dev`): vienen de
// .env.development.local, que no entra en el build de producción.
export function accesosDemo() {
  try {
    return JSON.parse(process.env.NEXT_PUBLIC_ACCESOS_DEMO || "[]");
  } catch {
    return [];
  }
}
