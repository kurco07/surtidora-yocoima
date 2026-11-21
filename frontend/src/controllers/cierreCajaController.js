// Controlador de "Cerrar caja": carga lo esperado, recibe lo contado y
// cierra el turno; después muestra el reporte final.

import { useEffect, useState } from "react";

import { cerrarCaja, faltanConteos, hayDescuadre, obtenerCierre } from "@/models/cierreModel";

export function useCierreCajaController() {
  const [resumen, setResumen] = useState(null);
  const [reporte, setReporte] = useState(null);
  const [contados, setContados] = useState({});
  const [observaciones, setObservaciones] = useState("");
  const [errores, setErrores] = useState({});
  const [error, setError] = useState(null);
  const [enviando, setEnviando] = useState(false);

  useEffect(() => {
    obtenerCierre()
      .then(setResumen)
      .catch((e) => setError(e.message));
  }, []);

  const lineas = resumen?.lineas ?? [];
  const descuadre = hayDescuadre(lineas, contados);

  function contar(clave, valor) {
    setContados((c) => ({ ...c, [clave]: valor }));
  }

  // Atajo para pagos electrónicos ya verificados: contado = esperado.
  function igualAlEsperado(linea) {
    contar(linea.clave, linea.esperado);
  }

  async function cerrar(evento) {
    evento.preventDefault();
    const mensaje = descuadre
      ? "Hay diferencias entre lo esperado y lo contado. ¿Cerrar la caja de todas formas?"
      : "¿Cerrar la caja? Después no podrás registrar más ventas en este turno.";
    if (!window.confirm(mensaje)) return;
    setErrores({});
    setError(null);
    setEnviando(true);
    try {
      setReporte(await cerrarCaja(lineas, contados, observaciones));
    } catch (e) {
      setErrores(e.campos ?? {});
      setError(e.message);
    } finally {
      setEnviando(false);
    }
  }

  return {
    resumen,
    reporte,
    cargando: !resumen && !error,
    lineas,
    contados,
    contar,
    igualAlEsperado,
    observaciones,
    setObservaciones,
    descuadre,
    errores,
    error,
    enviando,
    puedeCerrar: Boolean(resumen) && !faltanConteos(lineas, contados) && !(descuadre && !observaciones.trim()) && !enviando,
    cerrar,
  };
}
