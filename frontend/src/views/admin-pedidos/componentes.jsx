import { grupoEstado, urlComprobante } from "@/models/pedidosModel";
import { MensajeError } from "@/views/compartido/componentes";
import { bs, cantidad, haceCuanto, usd } from "@/views/compartido/formato";

import estilos from "./admin-pedidos.module.css";

const CHIPS = {
  pendiente: estilos.chipPendiente,
  en_curso: estilos.chipEnCurso,
  entregado: estilos.chipEntregado,
  cancelado: estilos.chipCancelado,
};

function Chip({ pedido }) {
  return <span className={`${estilos.chip} ${CHIPS[grupoEstado(pedido.estado)]}`}>{pedido.estado_texto}</span>;
}

function entrega(pedido) {
  if (pedido.canal !== "ecommerce") return "Mostrador";
  return pedido.tipo_entrega === "delivery" ? "Delivery" : "Retiro en tienda";
}

// --- Encabezado y filtros ---------------------------------------------------

export function Encabezado({ pedidos }) {
  return (
    <div className={estilos.encabezado}>
      <div>
        <p className={estilos.antetitulo}>Administración · Pedidos</p>
        <h1 className={estilos.titulo}>Pedidos</h1>
      </div>
      {pedidos.variasSedes && (
        <select
          value={pedidos.sede ?? ""}
          onChange={(e) => pedidos.elegirSede(e.target.value)}
          className={estilos.selectorSede}
          aria-label="Sede"
        >
          <option value="">Todas las sedes</option>
          {pedidos.sedes.map((s) => (
            <option key={s.id} value={s.id}>
              {s.nombre}
            </option>
          ))}
        </select>
      )}
    </div>
  );
}

export function Estadisticas({ datos }) {
  const tarjetas = [
    { valor: datos.hoy, etiqueta: "Pedidos de hoy" },
    { valor: datos.online_hoy, etiqueta: "Online / e-commerce" },
    { valor: datos.mostrador_hoy, etiqueta: "Mostrador" },
    { valor: datos.pendientes, etiqueta: "Pendientes por aprobar", alerta: datos.pendientes > 0 },
  ];
  return (
    <div className={estilos.estadisticas}>
      {tarjetas.map((t) => (
        <div key={t.etiqueta} className={estilos.estadistica}>
          <div className={`${estilos.valor} ${t.alerta ? estilos.valorAlerta : ""}`}>{t.valor}</div>
          <div className={estilos.etiqueta}>{t.etiqueta}</div>
        </div>
      ))}
    </div>
  );
}

export function Filtros({ filtros, activo, onElegir }) {
  return (
    <div className={estilos.pills}>
      {filtros.map((f) => (
        <button
          key={f.id}
          onClick={() => onElegir(f.id)}
          className={`${estilos.pill} ${activo === f.id ? estilos.pillActiva : ""}`}
        >
          {f.nombre}
        </button>
      ))}
    </div>
  );
}

// --- Tabla ------------------------------------------------------------------

export function TablaPedidos({ pedidos, elegido, onElegir, variasSedes }) {
  return (
    <div className={estilos.tabla}>
      <div className={estilos.tablaScroll}>
        <div className={estilos.cabecera}>
          <span>Pedido</span>
          <span>Canal</span>
          <span className={estilos.centro}>Ítems</span>
          <span className={estilos.derecha}>Total</span>
          <span>Estado</span>
          <span className={estilos.derecha}>Hora</span>
        </div>
        {pedidos.length === 0 && <p className={estilos.vacio}>No hay pedidos con este filtro.</p>}
        {pedidos.map((p) => (
          <button
            key={p.id}
            type="button"
            onClick={() => onElegir(p.id)}
            className={`${estilos.fila} ${elegido === p.id ? estilos.filaElegida : ""}`}
          >
            <span className={estilos.pedido}>
              <span className={`${estilos.insignia} ${p.canal === "mostrador" ? estilos.insigniaMostrador : ""}`}>
                {p.canal === "mostrador" ? "MO" : `#${p.numero}`}
              </span>
              <span>
                <span className={estilos.nombre}>{p.cliente ?? "Cliente de mostrador"}</span>
                <span className={estilos.subtexto}>
                  {p.tipo_cliente} · {entrega(p)}
                  {variasSedes && ` · ${p.sede}`}
                </span>
              </span>
            </span>
            <span className={p.canal === "ecommerce" ? estilos.canalOnline : estilos.canalMostrador}>
              {p.canal === "ecommerce" ? "Online" : "Mostrador"}
            </span>
            <span className={estilos.centro}>{p.items}</span>
            <span className={`${estilos.derecha} ${estilos.total}`}>{usd(p.total)}</span>
            <Chip pedido={p} />
            <span className={`${estilos.derecha} ${estilos.subtexto}`}>{haceCuanto(p.fecha)}</span>
          </button>
        ))}
      </div>
      <div className={estilos.pie}>Se actualiza sola cada 30 segundos</div>
    </div>
  );
}

// --- Detalle (panel lateral) ------------------------------------------------

export function DetalleVacio() {
  return (
    <div className={estilos.detalle}>
      <p className={estilos.vacio}>Elige un pedido para ver sus productos, el pago y qué hacer con él.</p>
    </div>
  );
}

export function DetallePedido({ pedidos }) {
  const { detalle: d } = pedidos;
  if (!d) {
    return (
      <div className={estilos.detalle}>
        {pedidos.errorDetalle ? <MensajeError>{pedidos.errorDetalle}</MensajeError> : <p className={estilos.vacio}>Cargando…</p>}
      </div>
    );
  }
  return (
    <div className={estilos.detalle}>
      <div className={estilos.detalleCabeza}>
        <div>
          <p className={estilos.detalleTitulo}>{d.canal === "ecommerce" ? `Pedido #${d.numero}` : `Venta #${d.numero}`}</p>
          <p className={estilos.subtexto}>
            {d.cliente?.nombre ?? "Cliente de mostrador"} · {d.tipo_cliente}
          </p>
          <p className={estilos.subtexto}>
            {d.canal === "ecommerce" ? "Online" : "Mostrador"} · {entrega(d)} · {haceCuanto(d.fecha)}
          </p>
        </div>
        <Chip pedido={d} />
      </div>

      {d.cliente && (d.cliente.telefono || d.cliente.email) && (
        <p className={estilos.dato}>
          📞 {[d.cliente.telefono, d.cliente.email, d.cliente.documento].filter(Boolean).join(" · ")}
        </p>
      )}
      {d.direccion && (
        <p className={estilos.dato}>
          📍 {d.direccion.alias ? `${d.direccion.alias}: ` : ""}
          {d.direccion.direccion}
          {d.direccion.referencia && ` (${d.direccion.referencia})`}
        </p>
      )}

      <div className={estilos.lineas}>
        {d.lineas.map((l, i) => (
          <div key={i} className={estilos.linea}>
            <span>
              <b>{l.nombre}</b>
              <small>
                {cantidad(l.cantidad)} {l.unidad} × {usd(l.precio)}
                {l.lote && ` · lote ${l.lote}`}
              </small>
            </span>
            <span>{usd(l.subtotal)}</span>
          </div>
        ))}
        {Number(d.costo_envio) > 0 && (
          <div className={estilos.linea}>
            <span>
              <b>Envío a domicilio</b>
            </span>
            <span>{usd(d.costo_envio)}</span>
          </div>
        )}
      </div>

      {d.tasa && (
        <p className={estilos.tasa}>
          Tasa aplicada {bs(d.tasa)} / USD · ≈ {bs(d.total_bs)}
        </p>
      )}
      <div className={estilos.totalPedido}>
        <span>Total del pedido</span>
        <span>{usd(d.total)}</span>
      </div>

      <Pago d={d} />
      {d.observaciones && (
        <p className={estilos.observaciones}>
          <b>📝 Nota del cliente:</b> {d.observaciones}
        </p>
      )}
      {d.motivo_cancelacion && (
        <p className={estilos.motivoCancelacion}>
          <b>Motivo (lo ve el cliente):</b> {d.motivo_cancelacion}
        </p>
      )}
      {d.historial.length > 0 && (
        <div className={estilos.historial}>
          <p>Historial (solo personal)</p>
          <ul>
            {d.historial.map((linea, i) => (
              <li key={i}>{linea}</li>
            ))}
          </ul>
        </div>
      )}

      <MensajeError>{pedidos.errorDetalle}</MensajeError>
      <Acciones pedidos={pedidos} />
    </div>
  );
}

function Pago({ d }) {
  if (d.pagar_al_retirar) {
    return (
      <div className={estilos.pago}>
        💵 Paga en efectivo al retirar: se cobra en el POS.
        {d.cajero && ` Cobrado por ${d.cajero}.`}
      </div>
    );
  }
  if (!d.pago) return null;
  const monto = d.pago.moneda === "VES" ? bs(d.pago.monto) : usd(d.pago.monto);
  return (
    <div className={`${estilos.pago} ${d.pago.validado ? estilos.pagoValidado : estilos.pagoPorVerificar}`}>
      <div>
        <b>
          {d.pago.metodo} · {monto}
        </b>
        {d.pago.referencia && <span> · Ref. {d.pago.referencia}</span>}
      </div>
      <div className={estilos.subtexto}>
        {d.pago.validado ? `✓ Verificado${d.pago.validado_por ? ` por ${d.pago.validado_por}` : ""}` : "Sin verificar: revisa el banco"}
      </div>
      {d.pago.tiene_comprobante && (
        <a href={urlComprobante(d.id)} target="_blank" rel="noreferrer" className={estilos.verComprobante}>
          Ver comprobante →
        </a>
      )}
    </div>
  );
}

function Acciones({ pedidos }) {
  const { detalle: d, motivo } = pedidos;
  if (motivo) {
    return (
      <div className={estilos.motivo}>
        <label>
          {motivo.accion === "rechazar" ? "¿Por qué se rechaza el pago?" : "¿Por qué se cancela?"} (el cliente lo verá)
          <textarea
            rows={2}
            value={motivo.texto}
            onChange={(e) => pedidos.escribirMotivo(e.target.value)}
            placeholder={motivo.accion === "rechazar" ? "Ej. el pago no llegó a la cuenta" : "Ej. sin stock de un producto"}
          />
        </label>
        <div className={estilos.filaBotones}>
          <button onClick={pedidos.cancelarMotivo} className={estilos.botonSecundario}>
            Volver
          </button>
          <button
            onClick={pedidos.enviarMotivo}
            disabled={!motivo.texto.trim() || pedidos.ocupado}
            className={estilos.botonPeligro}
          >
            {motivo.accion === "rechazar" ? "Rechazar pago" : "Cancelar pedido"}
          </button>
        </div>
      </div>
    );
  }
  if (d.acciones.length === 0) return null;
  const principales = d.acciones.filter((a) => a.id !== "rechazar" && a.id !== "cancelar");
  const peligrosas = d.acciones.filter((a) => a.id === "rechazar" || a.id === "cancelar");
  return (
    <div className={estilos.acciones}>
      {principales.map((a, i) => (
        <button
          key={a.id}
          onClick={() => pedidos.accion(a.id)}
          disabled={pedidos.ocupado}
          className={i === 0 ? estilos.botonPrincipal : estilos.botonSecundario}
        >
          {a.texto}
        </button>
      ))}
      {peligrosas.map((a) => (
        <button key={a.id} onClick={() => pedidos.accion(a.id)} disabled={pedidos.ocupado} className={estilos.botonTexto}>
          {a.texto}
        </button>
      ))}
    </div>
  );
}
