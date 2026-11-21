// Controlador de reportes: período (semana, mes o fechas a elección), sede,
// los datos y la exportación a CSV.

import { useEffect, useState } from "react";

import { filtrosCompletos, obtenerReportes, PERIODOS_REPORTE, reporteCsv } from "@/models/reportesModel";

export function useReportesController() {
  const [filtros, setFiltros] = useState({ periodo: "mes", sede: null, desde: "", hasta: "" });
  const [datos, setDatos] = useState(null);
  const [cargadoPara, setCargadoPara] = useState(null);
  const [error, setError] = useState(null);

  const clave = JSON.stringify(filtros);
  // `filtros` solo cambia de identidad cuando se elige otro período, sede o fecha.
  useEffect(() => {
    if (!filtrosCompletos(filtros)) return undefined;
    let vigente = true;
    obtenerReportes(filtros)
      .then((respuesta) => {
        if (!vigente) return;
        setDatos(respuesta);
        setError(null);
        setCargadoPara(JSON.stringify(filtros));
      })
      .catch((e) => vigente && setError(e.message));
    return () => {
      vigente = false;
    };
  }, [filtros]);

  const sedes = datos?.sedes ?? [];
  const nombreSede = sedes.find((s) => s.id === filtros.sede)?.nombre ?? (sedes.length === 1 ? sedes[0].nombre : null);

  function exportar() {
    const contenido = reporteCsv(datos, nombreSede);
    // BOM para que Excel lea bien los acentos.
    const archivo = new Blob(["﻿", contenido], { type: "text/csv;charset=utf-8" });
    const enlace = document.createElement("a");
    enlace.href = URL.createObjectURL(archivo);
    enlace.download = `reporte-${datos.desde}-a-${datos.hasta}.csv`;
    enlace.click();
    URL.revokeObjectURL(enlace.href);
  }

  return {
    periodos: PERIODOS_REPORTE,
    filtros,
    cambiar: (campo, valor) => setFiltros((f) => ({ ...f, [campo]: valor || (campo === "sede" ? null : "") })),
    sedes,
    variasSedes: sedes.length > 1,
    nombreSede,
    datos,
    error,
    cargando: !datos && !error && filtrosCompletos(filtros),
    actualizando: Boolean(datos) && cargadoPara !== clave,
    faltanFechas: !filtrosCompletos(filtros),
    exportar,
  };
}
