import { PASOS, textoAccion, totalOrden } from "@/models/comprasModel";
import { MensajeError } from "@/views/compartido/componentes";
import { cantidad, usd } from "@/views/compartido/formato";

import estilos from "./admin-compras.module.css";

const CHIPS = {
  borrador: estilos.chipBorrador,
  pendiente: estilos.chipPendiente,
  aprobada: estilos.chipAprobada,
  rechazada: estilos.chipRechazada,
  recibida: estilos.chipRecibida,
  cancelada: estilos.chipRechazada,
};

const PRIORIDADES = {
  urgente: { texto: "Urgente", clase: estilos.urgente },
  pronto: { texto: "Pronto", clase: estilos.pronto },
  programada: { texto: "Programada", clase: estilos.programada },
};

function fechaCorta(valor) {
  return new Date(valor).toLocaleDateString("es-VE", { day: "2-digit", month: "short" }).replace(".", "");
}

function Chip({ estado, texto }) {
  return <span className={`${estilos.chip} ${CHIPS[estado]}`}>{texto}</span>;
}

// --- Encabezado, sugerencias y filtros ---------------------------------------

export function Encabezado({ c }) {
  return (
    <div className={estilos.encabezado}>
      <div>
        <p className={estilos.antetitulo}>Administración · Inventario · Compras</p>
        <h1 className={estilos.titulo}>Compras</h1>
      </div>
      <div className={estilos.acciones}>
        {c.variasSedes && (
          <select value={c.sede ?? ""} onChange={(e) => c.elegirSede(e.target.value)} className={estilos.selector}>
            <option value="">Todas las sedes</option>
            {c.sedes.map((s) => (
              <option key={s.id} value={s.id}>
                {s.nombre}
              </option>
            ))}
          </select>
        )}
        <button onClick={() => c.nueva()} className={estilos.botonPrimario}>
          + Nueva orden
        </button>
      </div>
    </div>
  );
}

export function Sugerencias({ sugerencias, variasSedes, onGenerar }) {
  return (
    <section className={estilos.sugerencias}>
      <p className={estilos.sugerenciasTitulo}>Sugerencias de reposición</p>
      <p className={estilos.sugerenciasSub}>
        Por reglas: stock actual, consumo de las últimas 4 semanas y días para agotarse. Revísalas y genera la orden con
        un clic. (Las de inteligencia artificial llegan en la Fase 6.)
      </p>
      {sugerencias.length === 0 ? (
        <p className={estilos.vacio}>No hay productos por reponer en este momento. ✓</p>
      ) : (
        <div className={estilos.tarjetas}>
          {sugerencias.map((s) => {
            const prioridad = PRIORIDADES[s.prioridad];
            return (
              <article key={`${s.producto_id}-${s.sede_id}`} className={estilos.sugerencia}>
                <div className={estilos.sugerenciaArriba}>
                  <b>{s.producto}</b>
                  <span className={`${estilos.prioridad} ${prioridad.clase}`}>{prioridad.texto}</span>
                </div>
                {variasSedes && <small className={estilos.subtexto}>{s.sede}</small>}
                <dl className={estilos.datos}>
                  <dt>Stock actual</dt>
                  <dd>
                    {cantidad(s.stock)} {s.unidad}
                  </dd>
                  <dt>Consumo prom.</dt>
                  <dd>
                    {cantidad(s.consumo_semanal)} {s.unidad}/sem.
                  </dd>
                  <dt>Se agota en</dt>
                  <dd>{s.dias === null ? "— (sin ventas)" : s.dias <= 0 ? "agotado" : `${s.dias} ${s.dias === 1 ? "día" : "días"}`}</dd>
                </dl>
                <p className={estilos.sugerido}>
                  Sugerido: <b>{cantidad(s.cantidad)} {s.unidad}</b>
                  {s.proveedor ? ` · ${s.proveedor}` : " · sin proveedor previo"}
                  {s.total_estimado && ` · ~${usd(s.total_estimado)}`}
                </p>
                <button onClick={() => onGenerar(s)} className={estilos.botonContorno}>
                  Generar orden
                </button>
              </article>
            );
          })}
        </div>
      )}
    </section>
  );
}

export function Estadisticas({ datos }) {
  const tarjetas = [
    { valor: datos.ordenes_mes, etiqueta: "Órdenes este mes" },
    { valor: usd(datos.comprometido_mes), etiqueta: "Comprometido este mes" },
    { valor: datos.pendientes, etiqueta: "Pendientes de aprobación", alerta: datos.pendientes > 0 },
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

export function TablaOrdenes({ ordenes, elegida, onElegir, variasSedes }) {
  return (
    <div className={estilos.tabla}>
      <div className={estilos.tablaScroll}>
        <div className={estilos.cabecera}>
          <span>Orden</span>
          <span>Proveedor</span>
          <span className={estilos.centro}>Productos</span>
          <span className={estilos.derecha}>Total</span>
          <span>Estado</span>
          <span className={estilos.derecha}>Fecha</span>
        </div>
        {ordenes.length === 0 && <p className={estilos.vacio}>No hay órdenes con este filtro.</p>}
        {ordenes.map((o) => (
          <button
            key={o.id}
            type="button"
            onClick={() => onElegir(o.id)}
            className={`${estilos.fila} ${elegida === o.id ? estilos.filaElegida : ""}`}
          >
            <span>
              <b>{o.codigo}</b>
              {variasSedes && <small className={estilos.subtexto}>{o.sede}</small>}
            </span>
            <span>{o.proveedor}</span>
            <span className={estilos.centro}>{o.productos}</span>
            <span className={`${estilos.derecha} ${estilos.total}`}>{usd(o.total)}</span>
            <Chip estado={o.estado} texto={o.estado === "pendiente" ? "Pendiente" : o.estado_texto} />
            <span className={`${estilos.derecha} ${estilos.subtexto}`}>{fechaCorta(o.fecha)}</span>
          </button>
        ))}
      </div>
    </div>
  );
}

// --- Detalle de una orden ---------------------------------------------------

export function PanelVacio() {
  return (
    <div className={estilos.panel}>
      <p className={estilos.vacio}>Elige una orden para verla, o crea una nueva (también desde una sugerencia).</p>
    </div>
  );
}

function Pasos({ estado }) {
  const actual = PASOS.indexOf(estado);
  return (
    <div className={estilos.pasos}>
      {PASOS.map((paso, i) => (
        <span key={paso} className={`${estilos.paso} ${actual >= 0 && i <= actual ? estilos.pasoHecho : ""}`}>
          {paso === "pendiente" ? "Pendiente" : paso[0].toUpperCase() + paso.slice(1)}
        </span>
      ))}
    </div>
  );
}

export function DetalleOrden({ c }) {
  const { detalle: d } = c;
  if (!d) {
    return (
      <div className={estilos.panel}>
        {c.errorPanel ? <MensajeError>{c.errorPanel}</MensajeError> : <p className={estilos.vacio}>Cargando…</p>}
      </div>
    );
  }
  const decisiones = d.acciones.filter((a) => ["enviar", "aprobar", "rechazar", "cancelar"].includes(a));
  const pideComentario = d.acciones.includes("rechazar") || (d.acciones.includes("aprobar") && d.estado === "pendiente");
  return (
    <div className={estilos.panel}>
      <div className={estilos.panelCabeza}>
        <div>
          <p className={estilos.panelTitulo}>Orden {d.codigo}</p>
          <p className={estilos.subtexto}>
            {d.proveedor} · {d.sede} · solicitada por {d.solicitada_por}
          </p>
        </div>
        <button onClick={c.cerrarPanel} className={estilos.cerrar} aria-label="Cerrar">
          ✕
        </button>
      </div>

      {["rechazada", "cancelada"].includes(d.estado) ? (
        <Chip estado={d.estado} texto={d.estado_texto} />
      ) : (
        <Pasos estado={d.estado} />
      )}

      <dl className={estilos.ficha}>
        <dt>Fecha de solicitud</dt>
        <dd>{new Date(d.fecha).toLocaleDateString("es-VE")}</dd>
        {d.entrega_estimada && (
          <>
            <dt>Entrega estimada</dt>
            <dd>{d.entrega_estimada}</dd>
          </>
        )}
        {d.forma_pago && (
          <>
            <dt>Forma de pago</dt>
            <dd>{d.forma_pago}</dd>
          </>
        )}
        {d.revisada_por && (
          <>
            <dt>{d.estado === "rechazada" ? "Rechazada por" : "Aprobada por"}</dt>
            <dd>{d.revisada_por}</dd>
          </>
        )}
        {d.recibida_por && (
          <>
            <dt>Recibida por</dt>
            <dd>
              {d.recibida_por} · {new Date(d.fecha_recepcion).toLocaleDateString("es-VE")}
            </dd>
          </>
        )}
      </dl>

      <div className={estilos.lineas}>
        {d.lineas.map((l) => (
          <div key={l.id} className={estilos.linea}>
            <span>
              <b>{l.nombre}</b>
              <small>
                {cantidad(l.cantidad)} {l.unidad} × {usd(l.costo_unitario)}
                {l.cantidad_recibida !== null && ` · llegó ${cantidad(l.cantidad_recibida)}`}
              </small>
            </span>
            <span>{usd(l.subtotal)}</span>
          </div>
        ))}
      </div>
      <div className={estilos.totalOrden}>
        <span>Total de la orden</span>
        <span>{usd(d.total)}</span>
      </div>
      {d.nota && <p className={estilos.nota}>📝 {d.nota}</p>}
      {d.comentario_revision && <p className={estilos.nota}>💬 {d.comentario_revision}</p>}

      {c.aviso && <p className={estilos.aviso}>✓ {c.aviso}</p>}
      <MensajeError>{c.errorPanel}</MensajeError>

      {c.recepcion ? (
        <Recepcion c={c} />
      ) : (
        <>
          {pideComentario && (
            <label className={estilos.campo}>
              <span>Comentario de aprobación o rechazo</span>
              <textarea
                rows={2}
                value={c.comentario}
                onChange={(e) => c.setComentario(e.target.value)}
                placeholder="Ej: aprobado con ajuste de cantidad…"
                className={estilos.entrada}
              />
            </label>
          )}
          <div className={estilos.botones}>
            {d.acciones.includes("recibir") && (
              <button onClick={c.abrirRecepcion} disabled={c.ocupado} className={estilos.botonPrincipal}>
                Recibir mercancía →
              </button>
            )}
            {decisiones.map((a) => (
              <button
                key={a}
                onClick={() => c.accion(a)}
                disabled={c.ocupado}
                className={a === "aprobar" || a === "enviar" ? estilos.botonPrincipal : estilos.botonTexto}
              >
                {textoAccion(a)}
              </button>
            ))}
            {d.acciones.includes("editar") && (
              <button onClick={c.editar} className={estilos.botonContorno}>
                Editar borrador
              </button>
            )}
          </div>
        </>
      )}
    </div>
  );
}

function Recepcion({ c }) {
  const r = c.recepcion;
  return (
    <form onSubmit={c.confirmarRecepcion} className={estilos.recepcion}>
      <p className={estilos.seccion}>Recibir mercancía</p>
      <p className={estilos.subtexto}>
        Escribe lo que llegó de verdad (0 si no llegó), su vencimiento y el código del lote. Se crea un lote por producto.
      </p>
      <label className={estilos.campo}>
        <span>Fecha de ingreso</span>
        <input
          type="date"
          value={r.fecha_ingreso}
          onChange={(e) => c.cambiarRecepcion("fecha_ingreso", e.target.value)}
          className={estilos.entrada}
          required
        />
      </label>
      {r.lineas.map((l) => (
        <div key={l.detalle} className={estilos.lineaRecepcion}>
          <b>
            {l.nombre} <small>(pedido: {cantidad(l.pedida)} {l.unidad})</small>
          </b>
          <div className={estilos.camposRecepcion}>
            <label>
              <span>Llegó ({l.unidad})</span>
              <input
                type="number"
                min="0"
                step="0.001"
                value={l.cantidad}
                onChange={(e) => c.cambiarLineaRecepcion(l.detalle, "cantidad", e.target.value)}
                className={estilos.entrada}
                required
              />
            </label>
            <label>
              <span>Costo unit. ($)</span>
              <input
                type="number"
                min="0"
                step="0.0001"
                value={l.costo_unitario}
                onChange={(e) => c.cambiarLineaRecepcion(l.detalle, "costo_unitario", e.target.value)}
                className={estilos.entrada}
              />
            </label>
            <label>
              <span>Vence</span>
              <input
                type="date"
                value={l.fecha_vencimiento}
                onChange={(e) => c.cambiarLineaRecepcion(l.detalle, "fecha_vencimiento", e.target.value)}
                className={estilos.entrada}
              />
            </label>
            <label>
              <span>Código de lote</span>
              <input
                value={l.numero_lote}
                onChange={(e) => c.cambiarLineaRecepcion(l.detalle, "numero_lote", e.target.value)}
                placeholder="Se genera si lo dejas vacío"
                maxLength={60}
                className={estilos.entrada}
              />
            </label>
          </div>
        </div>
      ))}
      <div className={estilos.botones}>
        <button type="submit" disabled={c.ocupado} className={estilos.botonPrincipal}>
          {c.ocupado ? "Registrando…" : "Confirmar recepción"}
        </button>
        <button type="button" onClick={c.cancelarRecepcion} className={estilos.botonTexto}>
          Volver
        </button>
      </div>
    </form>
  );
}

// --- Formulario: nueva orden o borrador --------------------------------------

export function FormularioOrden({ c }) {
  const f = c.formulario;
  const proveedores = c.datos.proveedores;
  return (
    <form onSubmit={c.guardar} className={estilos.panel}>
      <div className={estilos.panelCabeza}>
        <p className={estilos.panelTitulo}>{c.panel.id ? "Editar borrador" : "Nueva orden de compra"}</p>
        <button type="button" onClick={c.cerrarPanel} className={estilos.cerrar} aria-label="Cerrar">
          ✕
        </button>
      </div>

      <label className={estilos.campo}>
        <span>Proveedor</span>
        <select
          value={f.proveedor}
          onChange={(e) => c.cambiar("proveedor", e.target.value)}
          className={`${estilos.entrada} ${c.errores.proveedor ? estilos.entradaError : ""}`}
        >
          <option value="">Elige un proveedor…</option>
          {proveedores.map((p) => (
            <option key={p.id} value={p.id}>
              {p.nombre}
              {p.entrega_estimada ? ` · ${p.entrega_estimada}` : ""}
            </option>
          ))}
        </select>
        {c.errores.proveedor && <small className={estilos.error}>{c.errores.proveedor}</small>}
      </label>

      {c.sedes.length > 1 && (
        <label className={estilos.campo}>
          <span>Sede que recibe</span>
          <select
            value={f.sede}
            onChange={(e) => c.cambiar("sede", e.target.value)}
            className={`${estilos.entrada} ${c.errores.sede ? estilos.entradaError : ""}`}
          >
            <option value="">Elige la sede…</option>
            {c.sedes.map((s) => (
              <option key={s.id} value={s.id}>
                {s.nombre}
              </option>
            ))}
          </select>
          {c.errores.sede && <small className={estilos.error}>{c.errores.sede}</small>}
        </label>
      )}

      <p className={estilos.seccion}>Productos</p>
      <div className={estilos.buscador}>
        <input
          value={c.texto}
          onChange={(e) => c.setTexto(e.target.value)}
          placeholder="Buscar producto para agregar…"
          className={estilos.entrada}
        />
        {c.resultados.length > 0 && (
          <ul className={estilos.resultados}>
            {c.resultados.map((p) => (
              <li key={p.id}>
                <button type="button" onClick={() => c.agregar(p)}>
                  {p.nombre}
                  <small>{p.ultimo_costo ? `último costo $${p.ultimo_costo}/${p.unidad}` : p.unidad}</small>
                </button>
              </li>
            ))}
          </ul>
        )}
      </div>

      {f.lineas.map((l) => (
        <div key={l.producto_id} className={estilos.lineaForm}>
          <div className={estilos.lineaFormArriba}>
            <b>{l.nombre}</b>
            <button type="button" onClick={() => c.quitarLinea(l.producto_id)} className={estilos.quitar}>
              Quitar
            </button>
          </div>
          <div className={estilos.camposLinea}>
            <label>
              <span>Cantidad ({l.unidad})</span>
              <input
                type="number"
                min="0"
                step="0.001"
                value={l.cantidad}
                onChange={(e) => c.cambiarLinea(l.producto_id, "cantidad", e.target.value)}
                className={estilos.entrada}
                required
              />
            </label>
            <label>
              <span>Costo unit. ($)</span>
              <input
                type="number"
                min="0"
                step="0.0001"
                value={l.costo_unitario}
                onChange={(e) => c.cambiarLinea(l.producto_id, "costo_unitario", e.target.value)}
                className={estilos.entrada}
                required
              />
            </label>
            <span className={estilos.subtotal}>{usd((Number(l.cantidad) || 0) * (Number(l.costo_unitario) || 0))}</span>
          </div>
        </div>
      ))}
      {c.errores.lineas && <p className={estilos.error}>{c.errores.lineas}</p>}

      <div className={estilos.totalOrden}>
        <span>Total de la orden</span>
        <span>{usd(totalOrden(f))}</span>
      </div>

      <label className={estilos.campo}>
        <span>Nota (opcional)</span>
        <textarea
          rows={2}
          value={f.nota}
          onChange={(e) => c.cambiar("nota", e.target.value)}
          placeholder="Ej: entregar antes del viernes"
          className={estilos.entrada}
        />
      </label>

      <MensajeError>{c.errorPanel}</MensajeError>
      <button type="submit" disabled={c.ocupado || f.lineas.length === 0} className={estilos.botonPrincipal}>
        {c.ocupado ? "Guardando…" : "Guardar borrador"}
      </button>
      <p className={estilos.subtexto}>
        {c.datos.puede_aprobar
          ? "Después de guardarla puedes aprobarla directamente."
          : "Después de guardarla, envíala a aprobación: la aprueba el administrador."}
      </p>
    </form>
  );
}
