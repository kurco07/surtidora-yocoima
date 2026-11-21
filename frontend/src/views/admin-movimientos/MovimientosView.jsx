"use client";

import { useMovimientosController } from "@/controllers/movimientosController";
import { MensajeError, PestanasInventario } from "@/views/compartido/componentes";

import estilos from "./admin-movimientos.module.css";
import { Encabezado, Estadisticas, Filtros, FormularioAjuste, TablaMovimientos } from "./componentes";

// Movimientos de inventario: el historial de cada cambio de stock y los
// ajustes manuales (mermas y correcciones de conteo).
export default function MovimientosView() {
  const movimientos = useMovimientosController();
  const { datos } = movimientos;

  return (
    <main className={estilos.pagina}>
      <Encabezado movimientos={movimientos} />
      <PestanasInventario activa="movimientos" />

      {movimientos.error && <MensajeError>{movimientos.error}</MensajeError>}
      {movimientos.cargando && <p className={estilos.mensaje}>Cargando movimientos…</p>}

      {datos && (
        <>
          <Estadisticas datos={datos.estadisticas} />
          <Filtros activo={movimientos.tipo} onElegir={movimientos.elegirTipo} />
          <div className={estilos.distribucion}>
            <div className={movimientos.actualizando ? estilos.actualizando : ""}>
              <TablaMovimientos datos={datos} variasSedes={movimientos.variasSedes && !movimientos.sede} />
            </div>
            <FormularioAjuste movimientos={movimientos} />
          </div>
        </>
      )}
    </main>
  );
}
