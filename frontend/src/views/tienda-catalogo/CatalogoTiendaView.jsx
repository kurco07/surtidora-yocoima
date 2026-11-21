"use client";

import { useTiendaController } from "@/controllers/tiendaController";
import { MensajeError } from "@/views/compartido/componentes";
import { BarraCarrito, MarcoTienda } from "@/views/tienda-marco/componentes";

import { BarraSede, Buscador, Categorias, ElegirSede, HojaProducto, ListaProductos } from "./componentes";
import estilos from "./tienda-catalogo.module.css";

// Catálogo de la tienda online (HU14, maqueta mockup-cliente-catalogo-movil.html).
export default function CatalogoTiendaView({ empresa }) {
  const tienda = useTiendaController(empresa);

  if (tienda.error && !tienda.tienda) {
    return (
      <main className={estilos.pantalla}>
        <MensajeError>{tienda.error}</MensajeError>
      </main>
    );
  }
  if (tienda.cargando) return <p className={estilos.mensaje}>Cargando tienda…</p>;

  const { catalogo } = tienda;
  return (
    <main className={`${estilos.pantalla} ${tienda.carrito?.lineas.length ? estilos.conBarra : ""}`}>
      <MarcoTienda
        empresa={empresa}
        nombre={tienda.tienda.empresa.nombre}
        cliente={tienda.cliente}
        activa="catalogo"
        carrito={tienda.carrito}
        onSalir={tienda.salir}
      />

      {!tienda.sede ? (
        <ElegirSede sedes={tienda.sedes} onElegir={tienda.elegirSede} />
      ) : (
        <>
          <BarraSede
            sede={tienda.sede}
            variasSedes={tienda.sedes.length > 1}
            cliente={tienda.cliente}
            tipoPrecio={catalogo?.tipo_precio}
            onCambiar={tienda.cambiarSede}
          />
          {tienda.aviso && <p className={estilos.aviso}>✓ {tienda.aviso}</p>}
          <Buscador valor={tienda.texto} onCambio={tienda.setTexto} />
          {tienda.error && <MensajeError>{tienda.error}</MensajeError>}
          {!catalogo ? (
            <p className={estilos.mensaje}>Cargando catálogo…</p>
          ) : (
            <>
              <Categorias categorias={catalogo.categorias} activa={tienda.categoria} onElegir={tienda.elegirCategoria} />
              <p className={estilos.divisor}>
                {tienda.productos.length} {tienda.productos.length === 1 ? "producto" : "productos"}
              </p>
              <ListaProductos productos={tienda.productos} onAbrir={tienda.abrir} />
            </>
          )}
        </>
      )}

      {tienda.abierto && (
        <HojaProducto
          key={tienda.abierto.id}
          producto={tienda.abierto}
          tasa={catalogo?.tasa}
          onCerrar={tienda.cerrar}
          onAgregar={tienda.agregar}
          agregando={tienda.agregando}
          error={tienda.errorAgregar}
          conCuenta={Boolean(tienda.cliente)}
        />
      )}
      <BarraCarrito empresa={empresa} carrito={tienda.carrito} />
    </main>
  );
}
