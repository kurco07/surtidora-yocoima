"use client";

import { useReportesController } from "@/controllers/reportesController";
import { MensajeError } from "@/views/compartido/componentes";

import estilos from "./admin-reportes.module.css";
import {
  Encabezado,
  Estadisticas,
  HorasPico,
  MasVendidos,
  PorCanal,
  PorCategoria,
  PorSede,
  VentasPorPeriodo,
} from "./componentes";

// Reportes y analítica (HU13): ventas, ganancia real, horas pico, canales,
// categorías, productos y comparación entre sedes.
export default function ReportesView() {
  const reportes = useReportesController();
  const { datos } = reportes;

  return (
    <main className={estilos.pagina}>
      <Encabezado reportes={reportes} />

      {reportes.error && <MensajeError>{reportes.error}</MensajeError>}
      {reportes.faltanFechas && <p className={estilos.mensaje}>Elige las fechas desde y hasta.</p>}
      {reportes.cargando && <p className={estilos.mensaje}>Calculando reportes…</p>}

      {datos && !reportes.faltanFechas && (
        <div className={reportes.actualizando ? estilos.actualizando : ""}>
          <Estadisticas datos={datos.estadisticas} />
          <div className={estilos.columnas}>
            <div>
              <VentasPorPeriodo barras={datos.barras} />
              <MasVendidos productos={datos.mas_vendidos} />
              <HorasPico horas={datos.horas} />
            </div>
            <div>
              <PorCanal canales={datos.canales} />
              <PorCategoria categorias={datos.categorias} />
              {!reportes.filtros.sede && reportes.variasSedes && <PorSede sedes={datos.por_sede} />}
            </div>
          </div>
        </div>
      )}
    </main>
  );
}
