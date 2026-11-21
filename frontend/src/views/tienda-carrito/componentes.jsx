import { montoAPagar, necesitaComprobante, pasoDe, sumarPaso, totalDelPedido } from "@/models/tiendaModel";
import { bs, cantidad as formatoCantidad, usd } from "@/views/compartido/formato";

import estilos from "./tienda-carrito.module.css";

function Seccion({ titulo, children }) {
  return (
    <section className={estilos.seccion}>
      <p className={estilos.titulo}>{titulo}</p>
      {children}
    </section>
  );
}

// --- Productos --------------------------------------------------------------

export function LineasCarrito({ carrito, onCantidad, onQuitar }) {
  return (
    <Seccion titulo="Tu pedido">
      {carrito.lineas.map((l) => {
        const paso = pasoDe(l);
        const unidad = l.tipo_venta === "fraccionado" ? ` ${l.unidad}` : "";
        return (
          <div key={l.producto_id} className={`${estilos.linea} ${l.problema ? estilos.lineaProblema : ""}`}>
            <div className={estilos.lineaArriba}>
              <span className={estilos.lineaNombre}>{l.nombre}</span>
              <span className={estilos.lineaTotal}>{l.subtotal ? usd(l.subtotal) : "—"}</span>
            </div>
            <div className={estilos.lineaAbajo}>
              <div className={estilos.selector}>
                <button
                  type="button"
                  onClick={() => onCantidad(l, sumarPaso(l.cantidad, paso, -1))}
                  disabled={Number(l.cantidad) <= paso}
                  aria-label="Menos"
                >
                  −
                </button>
                <span>
                  {formatoCantidad(l.cantidad)}
                  {unidad}
                </span>
                <button type="button" onClick={() => onCantidad(l, sumarPaso(l.cantidad, paso, 1))} aria-label="Más">
                  +
                </button>
              </div>
              <span className={estilos.precioUnidad}>
                {l.precio ? `${usd(l.precio)}${unidad ? ` /${l.unidad}` : " c/u"}` : ""}
              </span>
              <button type="button" onClick={() => onQuitar(l)} className={estilos.quitar}>
                Quitar
              </button>
            </div>
            {l.problema && <p className={estilos.problema}>⚠ {l.problema}</p>}
          </div>
        );
      })}
    </Seccion>
  );
}

// --- Entrega ----------------------------------------------------------------

export function Entrega({ c }) {
  const { carrito } = c;
  const opciones = [{ id: "retiro_tienda", nombre: "Retiro en tienda", detalle: carrito.sede.nombre }];
  if (carrito.entrega.delivery_activo) {
    const costo = Number(carrito.entrega.costo_delivery);
    opciones.push({ id: "delivery", nombre: "Delivery a domicilio", detalle: costo ? usd(costo) : "Sin costo" });
  }
  return (
    <Seccion titulo="Tipo de entrega">
      <div className={estilos.opciones}>
        {opciones.map((o) => (
          <button
            key={o.id}
            type="button"
            onClick={() => c.elegirEntrega(o.id)}
            className={`${estilos.opcion} ${c.entrega === o.id ? estilos.opcionActiva : ""}`}
          >
            {o.nombre}
            <small>{o.detalle}</small>
          </button>
        ))}
      </div>
      {c.entrega === "delivery" && <Direcciones c={c} />}
    </Seccion>
  );
}

function Direcciones({ c }) {
  const { direcciones } = c.carrito;
  return (
    <div className={estilos.direcciones}>
      {direcciones.map((d) => (
        <label key={d.id} className={`${estilos.direccion} ${c.direccion === d.id ? estilos.direccionActiva : ""}`}>
          <input type="radio" name="direccion" checked={c.direccion === d.id} onChange={() => c.elegirDireccion(d.id)} />
          <span>
            📍 <b>{d.alias ?? "Dirección"}</b> {d.direccion}
            {d.referencia && <small> · {d.referencia}</small>}
          </span>
        </label>
      ))}
      {c.errores.direccion && <p className={estilos.error}>{c.errores.direccion}</p>}
      {c.nuevaDireccion ? (
        <div className={estilos.nuevaDireccion}>
          <input
            value={c.nuevaDireccion.alias}
            onChange={(e) => c.cambiarNuevaDireccion("alias", e.target.value)}
            placeholder="Nombre (ej. Casa, Negocio)"
            maxLength={40}
            className={estilos.entrada}
          />
          <textarea
            rows={2}
            value={c.nuevaDireccion.direccion}
            onChange={(e) => c.cambiarNuevaDireccion("direccion", e.target.value)}
            placeholder="Dirección completa"
            className={estilos.entrada}
          />
          <input
            value={c.nuevaDireccion.referencia}
            onChange={(e) => c.cambiarNuevaDireccion("referencia", e.target.value)}
            placeholder="Punto de referencia (opcional)"
            maxLength={200}
            className={estilos.entrada}
          />
          <div className={estilos.filaBotones}>
            <button type="button" onClick={c.cancelarNuevaDireccion} className={estilos.botonSecundario}>
              Cancelar
            </button>
            <button type="button" onClick={c.guardarDireccion} className={estilos.botonChico}>
              Guardar dirección
            </button>
          </div>
        </div>
      ) : (
        <button type="button" onClick={c.abrirNuevaDireccion} className={estilos.enlace}>
          + Agregar dirección
        </button>
      )}
    </div>
  );
}

// --- Totales ----------------------------------------------------------------

export function Totales({ carrito, entrega }) {
  const { envio, total } = totalDelPedido(carrito, entrega);
  return (
    <section className={estilos.totales}>
      <div className={estilos.fila}>
        <span>Subtotal</span>
        <span>{usd(carrito.subtotal)}</span>
      </div>
      {entrega === "delivery" && (
        <div className={estilos.fila}>
          <span>Delivery</span>
          <span>{usd(envio)}</span>
        </div>
      )}
      <div className={`${estilos.fila} ${estilos.filaTotal}`}>
        <span>Total a pagar</span>
        <span>{usd(total)}</span>
      </div>
      {carrito.tasa && (
        <p className={estilos.bolivares}>
          ≈ {bs(total * Number(carrito.tasa.tasa))} a la tasa del día ($1 = {bs(carrito.tasa.tasa)})
        </p>
      )}
    </section>
  );
}

// --- Pago -------------------------------------------------------------------

export function Pago({ c }) {
  const { metodo, carrito } = c;
  const { total } = totalDelPedido(carrito, c.entrega);
  const aPagar = montoAPagar(total, metodo, carrito.tasa);
  return (
    <Seccion titulo="Método de pago">
      {c.metodos.length === 0 && <p className={estilos.error}>La tienda no tiene métodos de pago configurados.</p>}
      <div className={estilos.metodos}>
        {c.metodos.map((m) => (
          <button
            key={m.id}
            type="button"
            onClick={() => c.elegirMetodo(m.id)}
            className={`${estilos.metodo} ${metodo?.id === m.id ? estilos.metodoActivo : ""}`}
          >
            {m.al_retirar ? "Efectivo al retirar (USD o Bs)" : m.nombre}
          </button>
        ))}
      </div>
      {c.errores.metodo_pago && <p className={estilos.error}>{c.errores.metodo_pago}</p>}

      {metodo && (
        <div className={estilos.datosPago}>
          {necesitaComprobante(metodo) ? (
            <>
              <p className={estilos.datosTitulo}>Datos para tu {metodo.nombre.toLowerCase()}</p>
              <p className={estilos.datos}>{metodo.datos}</p>
              <p className={estilos.monto}>
                Monto a pagar: <b>{aPagar.moneda === "VES" ? bs(aPagar.monto) : usd(aPagar.monto)}</b>
              </p>
            </>
          ) : (
            <p className={estilos.datos}>{metodo.datos}</p>
          )}
        </div>
      )}

      {necesitaComprobante(metodo) && (
        <>
          {metodo.id !== "zelle" && (
            <label className={estilos.campo}>
              <span>N.° de referencia</span>
              <input
                value={c.referencia}
                onChange={(e) => c.setReferencia(e.target.value)}
                placeholder="Ej. 003842911"
                maxLength={60}
                inputMode="numeric"
                className={`${estilos.entrada} ${c.errores.referencia ? estilos.entradaError : ""}`}
              />
              {c.errores.referencia && <span className={estilos.error}>{c.errores.referencia}</span>}
            </label>
          )}
          <label className={`${estilos.subir} ${c.errores.comprobante ? estilos.subirError : ""}`}>
            <input
              type="file"
              accept="image/jpeg,image/png,image/webp,application/pdf"
              onChange={(e) => c.elegirArchivo(e.target.files?.[0])}
            />
            {c.archivo ? (
              <span>
                📎 <b>{c.archivo.name}</b> · toca para cambiarla
              </span>
            ) : (
              <span>
                <b>Toca para subir tu captura de pago</b>
                <small>JPG, PNG o PDF, máx. 5 MB</small>
              </span>
            )}
          </label>
          {c.errores.comprobante && <p className={estilos.error}>{c.errores.comprobante}</p>}
          <p className={estilos.nota}>
            Tu pedido quedará como &quot;Pago por verificar&quot; hasta que confirmemos tu comprobante.
          </p>
        </>
      )}
    </Seccion>
  );
}
