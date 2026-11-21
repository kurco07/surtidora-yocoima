// Controlador del marco del POS: carga el estado (¿hay turno abierto?),
// manda al login si no hay sesión, cierra la sesión y pasa a "Cerrar caja".

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { contarPendientes } from "@/models/pedidosModel";
import { listarPedidosRetiro, obtenerEstado } from "@/models/posModel";

// Cada cuánto se revisa si hay pedidos online listos para retirar.
const REVISAR_PEDIDOS_MS = 30000;
import { salir as cerrarSesion } from "@/models/sesionModel";

export function usePosController() {
  const router = useRouter();
  const [estado, setEstado] = useState(null);
  const [error, setError] = useState(null);
  // true mientras se muestra "Cerrar caja" (la venta en curso sigue montada).
  const [cerrando, setCerrando] = useState(false);
  // Pedidos online que pagan al retirar: la ventana y cuántos están listos.
  const [verPedidos, setVerPedidos] = useState(false);
  const [listos, setListos] = useState(0);
  // La bandeja de pedidos online dentro del POS (si el cajero los atiende).
  const [bandeja, setBandeja] = useState(false);
  const [pendientes, setPendientes] = useState(0);

  const irAlLogin = useCallback(() => router.replace("/login"), [router]);

  const cargarEstado = useCallback(
    () =>
      obtenerEstado()
        .then(setEstado)
        .catch((e) => (e.sinSesion ? irAlLogin() : setError(e.message))),
    [irAlLogin],
  );

  useEffect(() => {
    cargarEstado();
  }, [cargarEstado]);

  const conTurno = Boolean(estado?.turno);
  const contarListos = useCallback((pedidos) => setListos(pedidos.filter((p) => p.listo).length), []);
  useEffect(() => {
    if (!conTurno) return undefined;
    const revisar = () =>
      listarPedidosRetiro()
        .then((r) => contarListos(r.pedidos))
        .catch(() => {});
    revisar();
    const intervalo = setInterval(revisar, REVISAR_PEDIDOS_MS);
    return () => clearInterval(intervalo);
  }, [conTurno, contarListos]);

  const atiendePedidos = Boolean(estado?.usuario?.puede_gestionar_pedidos) && conTurno;
  useEffect(() => {
    if (!atiendePedidos) return undefined;
    const revisar = () =>
      contarPendientes()
        .then((r) => setPendientes(r.pendientes))
        .catch(() => {});
    revisar();
    const intervalo = setInterval(revisar, REVISAR_PEDIDOS_MS);
    return () => clearInterval(intervalo);
  }, [atiendePedidos]);

  // Tras el reporte de cierre: el turno ya no existe, vuelve "Abrir caja".
  async function alTerminarCierre() {
    await cargarEstado();
    setCerrando(false);
  }

  async function salir() {
    await cerrarSesion().catch(() => {});
    irAlLogin();
  }

  return {
    estado,
    error,
    cargando: !estado && !error,
    turno: estado?.turno ?? null,
    salir,
    irAlLogin,
    // Al abrir un turno, el backend devuelve el estado nuevo.
    alAbrirTurno: setEstado,
    cerrando,
    abrirCierre: () => setCerrando(true),
    volverDeCierre: () => setCerrando(false),
    alTerminarCierre,
    atiendePedidos,
    bandeja,
    abrirBandeja: () => setBandeja(true),
    cerrarBandeja: () => setBandeja(false),
    pendientes,
    verPedidos,
    abrirPedidos: () => setVerPedidos(true),
    cerrarPedidos: () => setVerPedidos(false),
    listos,
    contarListos,
  };
}
