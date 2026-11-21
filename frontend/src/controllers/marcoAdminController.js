// Controlador del marco del panel de administración: quién está conectado,
// si puede entrar (administrador, gerente o encargado de despacho), la
// sección activa, el aviso de pedidos pendientes y salir.

import { usePathname, useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { contarPendientes } from "@/models/pedidosModel";
import { puedeGestionarPedidos, puedeUsarPanel, salir as cerrarSesion, usuarioActual } from "@/models/sesionModel";

// Cada cuánto se revisa si llegaron pedidos online nuevos.
const REVISAR_PEDIDOS_MS = 30000;

export function useMarcoAdminController() {
  const router = useRouter();
  const ruta = usePathname();
  const [usuario, setUsuario] = useState(null);
  const [error, setError] = useState(null);

  const irAlLogin = useCallback(() => router.replace("/login"), [router]);

  useEffect(() => {
    usuarioActual()
      .then((u) =>
        puedeUsarPanel(u) || puedeGestionarPedidos(u)
          ? setUsuario(u)
          : setError("El panel es solo para administradores, gerentes y encargados de despacho."),
      )
      .catch((e) => (e.sinSesion ? irAlLogin() : setError(e.message)));
  }, [irAlLogin]);

  // Aviso de pedidos online por aprobar en el menú (se revisa cada 30 s).
  const [pendientes, setPendientes] = useState(0);
  const verPedidos = puedeGestionarPedidos(usuario);
  useEffect(() => {
    if (!verPedidos) return undefined;
    const revisar = () =>
      contarPendientes()
        .then((r) => setPendientes(r.pendientes))
        .catch(() => {});
    revisar();
    const intervalo = setInterval(revisar, REVISAR_PEDIDOS_MS);
    return () => clearInterval(intervalo);
  }, [verPedidos]);

  async function salir() {
    await cerrarSesion().catch(() => {});
    irAlLogin();
  }

  return {
    usuario,
    error,
    cargando: !usuario && !error,
    // La sección activa: '/panel' exacto o la que empiece con su ruta.
    estaActiva: (destino) => (destino === "/panel" ? ruta === "/panel" : ruta.startsWith(destino)),
    pendientes,
    salir,
  };
}
