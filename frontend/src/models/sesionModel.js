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

// Accesos rápidos para el portafolio: un botón por perfil. Se puede
// sobreescribir con NEXT_PUBLIC_ACCESOS_DEMO; si no, se usan estos.
const ACCESOS_PORTAFOLIO = [
  { rol: "Administrador", email: "dueno@surtidora-yocoima.test", clave: "J-9rVXQdeuH3" },
  { rol: "Gerente", email: "gerente.norte@surtidora-yocoima.test", clave: "J-9rVXQdeuH3" },
  { rol: "Cajero", email: "cajero.norte@surtidora-yocoima.test", clave: "J-9rVXQdeuH3" },
  { rol: "Despacho", email: "despacho@surtidora-yocoima.test", clave: "J-9rVXQdeuH3" },
  {
    rol: "Cliente",
    email: "cliente@surtidora-yocoima.test",
    clave: "J-9rVXQdeuH3",
    tienda: "surtidora-yocoima",
  },
];

export function accesosDemo() {
  try {
    const desdeEnv = JSON.parse(process.env.NEXT_PUBLIC_ACCESOS_DEMO || "[]");
    if (desdeEnv.length) return desdeEnv;
  } catch {
    // JSON inválido en la env: se usan los de portafolio.
  }
  return ACCESOS_PORTAFOLIO;
}
