"use client";

import Link from "next/link";

import { useCarritoTiendaController } from "@/controllers/carritoTiendaController";
import { totalDelPedido } from "@/models/tiendaModel";
import { MensajeError } from "@/views/compartido/componentes";
import { usd } from "@/views/compartido/formato";
import { MarcoTienda } from "@/views/tienda-marco/componentes";

import { Entrega, LineasCarrito, Pago, Totales } from "./componentes";
import estilos from "./tienda-carrito.module.css";

// Carrito y checkout de la tienda (HU15, HU16; maqueta mockup-cliente-carrito-checkout.html).
export default function CarritoTiendaView({ empresa }) {
  const c = useCarritoTiendaController(empresa);

  if (c.error) {
    return (
      <main className={estilos.pantalla}>
        <MensajeError>{c.error}</MensajeError>
      </main>
    );
  }
  if (c.cargando) return <p className={estilos.mensaje}>Cargando tu carrito…</p>;

  const { carrito } = c;
  const { total } = totalDelPedido(carrito, c.entrega);
  return (
    <main className={estilos.pantalla}>
      <MarcoTienda
        empresa={empresa}
        nombre={c.tienda.empresa.nombre}
        cliente={c.cliente}
        activa="carrito"
        carrito={carrito}
        onSalir={c.salir}
      />

      {carrito.lineas.length === 0 ? (
        <div className={estilos.vacio}>
          <p>Tu carrito está vacío.</p>
          <Link href={`/tienda/${empresa}`} className={estilos.botonChico}>
            Ver el catálogo
          </Link>
        </div>
      ) : (
        <form onSubmit={c.confirmar} className={estilos.contenido}>
          <p className={estilos.sede}>📍 Comprando en {carrito.sede.nombre}</p>
          <LineasCarrito carrito={carrito} onCantidad={c.cantidad} onQuitar={c.quitar} />
          <MensajeError>{c.errorLinea}</MensajeError>
          <Entrega c={c} />
          <Totales carrito={carrito} entrega={c.entrega} />
          <Pago c={c} />

          <label className={estilos.campo}>
            <span>Nota para tu pedido (opcional)</span>
            <textarea
              rows={2}
              value={c.observaciones}
              onChange={(e) => c.setObservaciones(e.target.value)}
              placeholder="Ej: que esté bien sellado, empacar aparte…"
              className={estilos.entrada}
            />
          </label>

          <MensajeError>{c.errorPedido}</MensajeError>
          <button
            type="submit"
            disabled={!carrito.puede_pedir || !c.metodo || c.enviando}
            className={estilos.confirmar}
          >
            {c.enviando ? "Enviando pedido…" : `Confirmar pedido — ${usd(total)}`}
          </button>
          {!carrito.puede_pedir && (
            <p className={estilos.nota}>Revisa los productos marcados con ⚠ para poder confirmar.</p>
          )}
        </form>
      )}
    </main>
  );
}
