import { useVentaController } from "@/controllers/ventaController";
import CobroView from "@/views/cobro/CobroView";
import { MensajeError } from "@/views/compartido/componentes";

import {
  Buscador,
  Categorias,
  ModalCliente,
  ModalPresentaciones,
  TarjetaProducto,
  VentaActual,
  VentaRegistrada,
} from "./componentes";
import estilos from "./venta.module.css";

// Pantalla de venta (HU5): catálogo a la izquierda, venta actual a la derecha.
export default function VentaView({ onSinSesion }) {
  const venta = useVentaController(onSinSesion);

  if (venta.error) return <MensajeError>{venta.error}</MensajeError>;
  if (venta.cargando) return <p className={estilos.mensaje}>Cargando catálogo…</p>;

  return (
    <div className={estilos.distribucion}>
      <section>
        <Buscador
          valor={venta.busqueda}
          onCambio={venta.setBusqueda}
          placeholder="Buscar producto o escanear código…"
        />
        <Categorias categorias={venta.categorias} activa={venta.categoria} onElegir={venta.setCategoria} />

        {venta.visibles.length === 0 ? (
          <p className={estilos.mensaje}>No hay productos que coincidan.</p>
        ) : (
          <div className={estilos.grilla}>
            {venta.visibles.map((p) => (
              <TarjetaProducto
                key={p.id}
                producto={p}
                indiceColor={venta.indiceCategoria[p.categoria_id] ?? 0}
                tipo={venta.tipo}
                onAgregar={venta.agregar}
                onElegir={venta.elegirPresentacion}
              />
            ))}
          </div>
        )}
      </section>

      <VentaActual venta={venta} />

      {venta.eligiendo && (
        <ModalPresentaciones
          producto={venta.eligiendo}
          tipo={venta.tipo}
          onAgregar={venta.agregar}
          onCerrar={venta.cerrarPresentaciones}
        />
      )}
      {venta.ventana === "cliente" && <ModalCliente onElegir={venta.elegirCliente} onCerrar={venta.cerrarVentana} />}
      {venta.ventana === "cobro" && (
        <CobroView
          lineas={venta.lineas}
          tipo={venta.tipo}
          cliente={venta.cliente}
          totalCentavos={venta.totalCentavos}
          tasa={venta.tasa}
          nota={venta.nota}
          onCerrar={venta.cerrarVentana}
          onRegistrada={venta.alRegistrar}
        />
      )}
      {venta.registrada && <VentaRegistrada venta={venta.registrada} onNueva={venta.nuevaVenta} />}
    </div>
  );
}
