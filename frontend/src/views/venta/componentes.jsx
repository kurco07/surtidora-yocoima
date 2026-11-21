import { useState } from "react";

import { useClienteController } from "@/controllers/clienteController";
import {
  descripcion,
  esFraccionado,
  hayLineasSinPrecio,
  precioDe,
  precioDesde,
  sePuedeCobrar,
  tienePresentaciones,
  unidadCorta,
} from "@/models/ventaModel";
import { DibujoProducto, IconoBolsa, IconoBuscar, Modal } from "@/views/compartido/componentes";
import { bs, cantidad, usd } from "@/views/compartido/formato";

import estilos from "./venta.module.css";

const COLORES = [estilos.t0, estilos.t1, estilos.t2, estilos.t3, estilos.t4, estilos.t5];

// --- Catálogo ---------------------------------------------------------------

export function Buscador({ valor, onCambio, placeholder, className = "" }) {
  return (
    <div className={`${estilos.buscador} ${className}`}>
      <IconoBuscar />
      <input value={valor} onChange={(e) => onCambio(e.target.value)} placeholder={placeholder} />
    </div>
  );
}

export function Categorias({ categorias, activa, onElegir }) {
  return (
    <div className={estilos.pills}>
      {[{ id: null, nombre: "Todos" }, ...categorias].map((c) => (
        <button
          key={c.id ?? "todos"}
          onClick={() => onElegir(c.id)}
          className={`${estilos.pill} ${activa === c.id ? estilos.pillActiva : ""}`}
        >
          {c.nombre}
        </button>
      ))}
    </div>
  );
}

export function TarjetaProducto({ producto, indiceColor, tipo, onAgregar, onElegir }) {
  const conPresentaciones = tienePresentaciones(producto);
  const precio = conPresentaciones ? precioDesde(producto, tipo) : precioDe(producto, tipo);
  const sinStock = !conPresentaciones && Number(producto.stock) <= 0;

  let textoPrecio = `Sin precio ${tipo}`;
  if (precio !== null) {
    const porUnidad = !conPresentaciones && esFraccionado(producto) ? `/${producto.unidad}` : "";
    textoPrecio = `${conPresentaciones ? "Desde " : ""}${usd(precio)}${porUnidad}`;
  }

  return (
    <article className={estilos.item}>
      <div className={`${estilos.foto} ${COLORES[indiceColor % COLORES.length]}`}>
        <DibujoProducto indice={indiceColor} />
      </div>
      <div className={estilos.itemCuerpo}>
        <p className={estilos.itemNombre}>{producto.nombre}</p>
        <p className={estilos.itemDesc}>{descripcion(producto)}</p>
        {!conPresentaciones && (
          <p className={`${estilos.itemStock} ${sinStock ? estilos.sinStock : ""}`}>
            {sinStock ? "Sin stock" : `Stock: ${cantidad(producto.stock)} ${unidadCorta(producto)}`}
          </p>
        )}
        <div className={estilos.itemFila}>
          <span className={estilos.itemPrecio}>{textoPrecio}</span>
          {conPresentaciones ? (
            <button onClick={() => onElegir(producto)} className={estilos.agregarContorno}>
              Elegir presentación
            </button>
          ) : (
            <button
              disabled={sinStock || precio === null}
              onClick={() => onAgregar(producto)}
              className={estilos.agregar}
            >
              Agregar
            </button>
          )}
        </div>
      </div>
    </article>
  );
}

// --- Venta actual (panel lateral) ------------------------------------------

export function VentaActual({ venta }) {
  const { lineas, tipo, cliente, totalCentavos, tasa } = venta;
  return (
    <aside className={estilos.lateral}>
      <div className={estilos.lateralCabeza}>
        <span className={estilos.icono}>
          <IconoBolsa />
        </span>
        <p className={estilos.lateralTitulo}>Venta actual</p>
      </div>
      <p className={estilos.lateralSub}>
        {lineas.length} {lineas.length === 1 ? "ítem" : "ítems"} · Mostrador
      </p>

      <div className={estilos.cliente}>
        <span className={estilos.clienteNombre}>{cliente ? `👤 ${cliente.nombre}` : "🧾 Consumidor final"}</span>
        <button onClick={venta.abrirClientes} className={estilos.enlace}>
          Cambiar
        </button>
      </div>

      {/* El precio mayorista solo aplica a clientes registrados como mayoristas. */}
      <div className={estilos.tipos} title={tipo === "mayorista" ? "" : "Elige un cliente mayorista para usar precios de mayor"}>
        {["detal", "mayorista"].map((opcion) => (
          <span key={opcion} className={`${estilos.tipo} ${tipo === opcion ? estilos.tipoActivo : ""}`}>
            {opcion}
          </span>
        ))}
      </div>

      <div className={estilos.lineas}>
        {lineas.length === 0 && (
          <p className={estilos.vacio}>Agrega productos desde el catálogo o búscalos por nombre.</p>
        )}
        {lineas.map((linea) => (
          <LineaVenta
            key={linea.producto.id}
            linea={linea}
            tipo={tipo}
            onCantidad={venta.cambiarCantidad}
            onQuitar={venta.quitar}
          />
        ))}
      </div>

      <label className={estilos.nota}>
        📝 Nota de la venta
        <textarea
          rows={2}
          value={venta.nota}
          onChange={(e) => venta.setNota(e.target.value)}
          placeholder="Ej. cliente frecuente, retira mañana…"
        />
      </label>

      <div className={estilos.totales}>
        <div className={estilos.filaTotal}>
          <span>Subtotal</span>
          <span>{usd(totalCentavos / 100)}</span>
        </div>
        <div className={estilos.filaTotalFinal}>
          <span>Total</span>
          <span>{usd(totalCentavos / 100)}</span>
        </div>
        {tasa && totalCentavos > 0 && (
          <p className={estilos.enBolivares}>≈ {bs((totalCentavos / 100) * Number(tasa.tasa))}</p>
        )}
      </div>

      {hayLineasSinPrecio(lineas, tipo) && (
        <p className={estilos.aviso}>Hay productos sin precio {tipo}: quítalos o cambia el cliente.</p>
      )}

      <div className={estilos.acciones}>
        <button onClick={venta.vaciar} disabled={lineas.length === 0} className={estilos.botonContorno}>
          Vaciar
        </button>
        <button onClick={venta.abrirCobro} disabled={!sePuedeCobrar(lineas, tipo)} className={estilos.botonPrincipal}>
          Cobrar venta →
        </button>
      </div>
    </aside>
  );
}

function LineaVenta({ linea, tipo, onCantidad, onQuitar }) {
  const { producto, cantidad: cant } = linea;
  const precio = precioDe(producto, tipo);
  return (
    <div className={estilos.linea}>
      <div className={estilos.lineaArriba}>
        <span>{producto.nombre}</span>
        <span>{precio === null ? "—" : usd(Number(cant || 0) * Number(precio))}</span>
      </div>
      <div className={estilos.lineaAbajo}>
        <div className={estilos.cantidad}>
          {esFraccionado(producto) ? (
            <input
              type="number"
              min="0.001"
              step="0.05"
              inputMode="decimal"
              value={cant}
              onChange={(e) => onCantidad(producto.id, e.target.value)}
              className={estilos.entradaCantidad}
            />
          ) : (
            <>
              <button onClick={() => onCantidad(producto.id, Number(cant) - 1)} className={estilos.botonCantidad}>
                −
              </button>
              <span className={estilos.numeroCantidad}>{cant}</span>
              <button onClick={() => onCantidad(producto.id, Number(cant) + 1)} className={estilos.botonCantidad}>
                +
              </button>
            </>
          )}
          <span className={estilos.detalle}>
            {unidadCorta(producto)} ·{" "}
            {precio === null ? <span className={estilos.alerta}>sin precio {tipo}</span> : `${usd(precio)} c/u`}
          </span>
        </div>
        <button onClick={() => onQuitar(producto.id)} aria-label={`Quitar ${producto.nombre}`} className={estilos.quitar}>
          ✕
        </button>
      </div>
      <span className={estilos.detalle}>
        Disponible: {cantidad(producto.stock)} {unidadCorta(producto)}
      </span>
    </div>
  );
}

// --- Ventanas ---------------------------------------------------------------

// Las bolsitas armadas del producto a granel y, si tiene precio para este
// tipo de cliente, la venta a granel por peso/volumen.
export function ModalPresentaciones({ producto, tipo, onAgregar, onCerrar }) {
  const [peso, setPeso] = useState("1");
  const precioGranel = precioDe(producto, tipo);
  const stockGranel = Number(producto.stock);
  const pesoValido = Number(peso) > 0 && Number(peso) <= stockGranel;

  return (
    <Modal antetitulo="Elegir presentación" titulo={producto.nombre} onCerrar={onCerrar}>
      <div className={estilos.opciones}>
        {producto.presentaciones.map((p) => {
          const precio = precioDe(p, tipo);
          const sinStock = Number(p.stock) <= 0;
          return (
            <div key={p.id} className={estilos.opcion}>
              <div>
                <p className={estilos.opcionNombre}>{p.contenido}</p>
                <p className={`${estilos.opcionDetalle} ${sinStock ? estilos.alerta : ""}`}>
                  {sinStock ? "Sin stock" : `${cantidad(p.stock)} disponibles`}
                </p>
              </div>
              <div className={estilos.opcionDerecha}>
                <span className={estilos.itemPrecio}>{precio === null ? `Sin precio ${tipo}` : usd(precio)}</span>
                <button disabled={sinStock || precio === null} onClick={() => onAgregar(p, 1)} className={estilos.agregar}>
                  Agregar
                </button>
              </div>
            </div>
          );
        })}

        {precioGranel !== null && (
          <div className={estilos.granel}>
            <p className={estilos.opcionNombre}>A granel, por {producto.unidad}</p>
            <p className={estilos.opcionDetalle}>
              {usd(precioGranel)}/{producto.unidad} · {cantidad(stockGranel)} {producto.unidad} disponibles
            </p>
            <div className={estilos.granelFila}>
              <input
                type="number"
                min="0.001"
                step="0.05"
                inputMode="decimal"
                value={peso}
                onChange={(e) => setPeso(e.target.value)}
                className={estilos.entradaPeso}
              />
              <span className={estilos.opcionDetalle}>{producto.unidad}</span>
              <button disabled={!pesoValido} onClick={() => onAgregar(producto, Number(peso))} className={estilos.agregar}>
                Agregar {Number(peso) > 0 ? usd(Number(peso) * Number(precioGranel)) : ""}
              </button>
            </div>
          </div>
        )}
      </div>
    </Modal>
  );
}

// Sin cliente = consumidor final (detal). Un cliente mayorista activa los precios de mayor.
export function ModalCliente({ onElegir, onCerrar }) {
  const busqueda = useClienteController();

  return (
    <Modal antetitulo="Cliente de la venta" titulo="Elegir cliente" onCerrar={onCerrar}>
      <Buscador
        valor={busqueda.texto}
        onCambio={busqueda.setTexto}
        placeholder="Nombre, cédula/RIF o teléfono…"
        className={estilos.buscadorModal}
      />

      <button onClick={() => onElegir(null)} className={estilos.consumidorFinal}>
        🧾 Consumidor final <span>Precios detal</span>
      </button>

      <div className={estilos.resultados}>
        {busqueda.cargando && <p className={estilos.vacio}>Buscando…</p>}
        {!busqueda.cargando && busqueda.clientes.length === 0 && (
          <p className={estilos.vacio}>No hay clientes con ese dato.</p>
        )}
        {!busqueda.cargando &&
          busqueda.clientes.map((c) => (
            <button key={c.id} onClick={() => onElegir(c)} className={estilos.resultado}>
              <span>
                <span className={estilos.resultadoNombre}>{c.nombre}</span>
                <span className={estilos.resultadoDato}>
                  {[c.documento, c.telefono].filter(Boolean).join(" · ") || "Sin documento"}
                </span>
              </span>
              <span className={`${estilos.insignia} ${c.tipo === "Mayorista" ? estilos.insigniaMayorista : ""}`}>
                {c.tipo}
              </span>
            </button>
          ))}
      </div>
    </Modal>
  );
}

export function VentaRegistrada({ venta, onNueva }) {
  return (
    <Modal
      antetitulo={`${venta.sede} · precios ${venta.tipo_cliente.toLowerCase()}`}
      titulo={`Venta #${venta.numero} registrada`}
    >
      <div className={estilos.exito}>
        <span className={estilos.check}>✓</span>
        <p className={estilos.exitoTotal}>{usd(venta.total)}</p>
        <p className={estilos.exitoCliente}>{venta.cliente ?? "Consumidor final"}</p>
      </div>
      {venta.vueltos.map((v) => (
        <p key={`${v.metodo_pago}-${v.moneda}`} className={estilos.vuelto}>
          Entregar vuelto: {v.moneda === "USD" ? usd(v.monto) : bs(v.monto)} ({v.metodo_pago})
        </p>
      ))}
      <button autoFocus onClick={onNueva} className={estilos.botonAncho}>
        Nueva venta
      </button>
    </Modal>
  );
}
