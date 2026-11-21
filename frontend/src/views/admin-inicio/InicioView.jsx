"use client";

import { useInicioController } from "@/controllers/inicioController";
import { MensajeError } from "@/views/compartido/componentes";

import estilos from "./admin-inicio.module.css";
import {
  AlertasInventario,
  Encabezado,
  Estadisticas,
  LotesPorVencer,
  MasVendidos,
  PedidosRecientes,
  VentasSemana,
} from "./componentes";

// Inicio del panel del dueño (HU13): ventas, pedidos y alertas de inventario.
export default function InicioView() {
  const inicio = useInicioController();

  if (inicio.error) {
    return (
      <main className={estilos.pagina}>
        <MensajeError>{inicio.error}</MensajeError>
      </main>
    );
  }
  if (inicio.cargando)
    return <p className={estilos.mensaje}>Cargando panel…</p>;

  const { datos } = inicio;
  return (
    <main className={estilos.pagina}>
      <Encabezado
        usuario={datos.usuario}
        hoy={datos.hoy}
        periodos={inicio.periodos}
        periodo={inicio.periodo}
        onPeriodo={inicio.elegirPeriodo}
        alertas={datos.estadisticas.bajo_stock + datos.lotes_por_vencer.length}
        filtroSede={inicio}
      />

      <div className={inicio.actualizando ? estilos.actualizando : ""}>
        <Estadisticas datos={datos.estadisticas} periodo={datos.periodo} />

        <div className={estilos.columnas}>
          <div>
            <VentasSemana dias={datos.semana} />
            <PedidosRecientes pedidos={datos.recientes} alcance={inicio.nombreSede ?? "todas las sedes"} />
          </div>
          <div>
            <MasVendidos
              productos={datos.mas_vendidos}
              periodo={datos.periodo}
            />
            <AlertasInventario
              alertas={datos.bajo_stock}
              total={datos.estadisticas.bajo_stock}
            />
            <LotesPorVencer lotes={datos.lotes_por_vencer} />
          </div>
        </div>
      </div>
    </main>
  );
}
