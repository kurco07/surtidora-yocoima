// Controlador de "Abrir caja": caja elegida, fondos y envío.

import { useState } from "react";

import { abrirTurno } from "@/models/posModel";

export function useAbrirCajaController(sedes, onAbierta) {
  const primeraLibre = sedes.flatMap((s) => s.cajas).find((c) => !c.ocupada_por);
  const [cajaId, setCajaId] = useState(primeraLibre?.id ?? null);
  const [fondoUsd, setFondoUsd] = useState("");
  const [fondoVes, setFondoVes] = useState("");
  const [error, setError] = useState(null);
  const [enviando, setEnviando] = useState(false);

  async function abrir(evento) {
    evento.preventDefault();
    setError(null);
    setEnviando(true);
    try {
      onAbierta(await abrirTurno({ caja: cajaId, fondoUsd, fondoVes }));
    } catch (e) {
      setError(e.message);
      setEnviando(false);
    }
  }

  return {
    cajaId,
    elegirCaja: setCajaId,
    fondoUsd,
    setFondoUsd,
    fondoVes,
    setFondoVes,
    error,
    enviando,
    abrir,
    sinCajas: sedes.every((s) => s.cajas.length === 0),
    puedeAbrir: Boolean(cajaId) && !enviando,
  };
}
