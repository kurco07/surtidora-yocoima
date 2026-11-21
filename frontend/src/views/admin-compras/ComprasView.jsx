"use client";

import { useComprasController } from "@/controllers/comprasController";
import { MensajeError, PestanasInventario } from "@/views/compartido/componentes";

import estilos from "./admin-compras.module.css";
import {
  DetalleOrden,
  Encabezado,
  Estadisticas,
  Filtros,
  FormularioOrden,
  PanelVacio,
  Sugerencias,
  TablaOrdenes,
} from "./componentes";

// Compras (maqueta mockup-admin-compras.html): sugerencias de reposición,
// órdenes a proveedores, aprobación (administrador) y recepción de mercancía.
export default function ComprasView() {
  const c = useComprasController();
  const { datos } = c;

  return (
    <main className={estilos.pagina}>
      <Encabezado c={c} />
      <PestanasInventario activa="compras" />
      {c.error && <MensajeError>{c.error}</MensajeError>}
      {c.cargando && <p className={estilos.mensaje}>Cargando compras…</p>}

      {datos && (
        <div className={c.actualizando ? estilos.actualizando : ""}>
          <Sugerencias sugerencias={datos.sugerencias} variasSedes={c.variasSedes && !c.sede} onGenerar={c.nueva} />
          <Estadisticas datos={datos.estadisticas} />
          <Filtros filtros={c.filtros} activo={c.estado} onElegir={c.elegirEstado} />
          <div className={estilos.distribucion}>
            <TablaOrdenes
              ordenes={datos.ordenes}
              elegida={c.panel?.id}
              onElegir={c.ver}
              variasSedes={c.variasSedes && !c.sede}
            />
            {!c.panel && <PanelVacio />}
            {c.panel?.modo === "ver" && <DetalleOrden c={c} />}
            {c.panel?.modo === "editar" && c.formulario && <FormularioOrden c={c} />}
          </div>
        </div>
      )}
    </main>
  );
}
