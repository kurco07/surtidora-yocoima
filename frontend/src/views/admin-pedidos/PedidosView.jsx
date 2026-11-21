"use client";

import { usePedidosController } from "@/controllers/pedidosController";
import { MensajeError } from "@/views/compartido/componentes";

import estilos from "./admin-pedidos.module.css";
import { DetallePedido, DetalleVacio, Encabezado, Estadisticas, Filtros, TablaPedidos } from "./componentes";

// Bandeja de pedidos (HU17, maqueta mockup-admin-pedidos.html): el encargado
// de despacho verifica pagos, aprueba y avanza los pedidos online.
export default function PedidosView() {
  const pedidos = usePedidosController();
  const { datos } = pedidos;

  return (
    <main className={estilos.pagina}>
      <Encabezado pedidos={pedidos} />
      {pedidos.error && <MensajeError>{pedidos.error}</MensajeError>}
      {pedidos.cargando && <p className={estilos.mensaje}>Cargando pedidos…</p>}

      {datos && (
        <>
          <Estadisticas datos={datos.estadisticas} />
          <Filtros filtros={pedidos.filtros} activo={pedidos.estado} onElegir={pedidos.elegirEstado} />
          <div className={estilos.distribucion}>
            <div className={pedidos.actualizando ? estilos.actualizando : ""}>
              <TablaPedidos
                pedidos={datos.pedidos}
                elegido={pedidos.seleccion}
                onElegir={pedidos.elegir}
                variasSedes={pedidos.variasSedes && !pedidos.sede}
              />
            </div>
            {pedidos.seleccion ? <DetallePedido pedidos={pedidos} /> : <DetalleVacio />}
          </div>
        </>
      )}
    </main>
  );
}
