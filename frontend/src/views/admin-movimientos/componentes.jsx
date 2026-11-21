import { CAUSAS, FILTROS, grupoDe, motivoObligatorio, restaStock } from "@/models/movimientosModel";
import { MensajeError } from "@/views/compartido/componentes";
import { cantidad, haceCuanto } from "@/views/compartido/formato";

import estilos from "./admin-movimientos.module.css";

const CHIPS = {
  entrada: { texto: "Entrada", clase: estilos.chipEntrada, fila: estilos.filaEntrada },
  salida: { texto: "Salida", clase: estilos.chipSalida, fila: estilos.filaSalida },
  merma: { texto: "Merma", clase: estilos.chipMerma, fila: estilos.filaMerma },
  ajuste: { texto: "Ajuste", clase: estilos.chipAjuste, fila: estilos.filaAjuste },
  fraccion: { texto: "Fracción", clase: estilos.chipFraccion, fila: "" },
};

// "hace 5 min" si es de hoy; si no, "8 oct 3:20 p. m.".
function cuando(fecha) {
  const momento = new Date(fecha);
  if (momento.toDateString() === new Date().toDateString()) return haceCuanto(fecha);
  return momento.toLocaleString("es-VE", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
}

// --- Encabezado y filtros ---------------------------------------------------

export function Encabezado({ movimientos }) {
  return (
    <div className={estilos.encabezado}>
      <div>
        <p className={estilos.antetitulo}>Administración · Inventario · Historial</p>
        <h1 className={estilos.titulo}>Movimientos de inventario</h1>
      </div>
      <div className={estilos.acciones}>
        <input
          value={movimientos.texto}
          onChange={(e) => movimientos.setTexto(e.target.value)}
          placeholder="Buscar por producto o lote…"
          className={estilos.buscar}
        />
        <SelectorSede movimientos={movimientos} />
      </div>
    </div>
  );
}

function SelectorSede({ movimientos }) {
  if (!movimientos.variasSedes) {
    return movimientos.nombreSede ? <span className={estilos.chipSede}>{movimientos.nombreSede}</span> : null;
  }
  return (
    <select
      value={movimientos.sede ?? ""}
      onChange={(e) => movimientos.elegirSede(e.target.value)}
      className={estilos.selectorSede}
      aria-label="Sede"
    >
      <option value="">Todas las sedes</option>
      {movimientos.sedes.map((s) => (
        <option key={s.id} value={s.id}>
          {s.nombre}
        </option>
      ))}
    </select>
  );
}

export function Estadisticas({ datos }) {
  const tarjetas = [
    { valor: datos.hoy, etiqueta: "Movimientos hoy" },
    { valor: datos.ventas_hoy, etiqueta: "Salidas por venta hoy" },
    { valor: datos.mermas_hoy, etiqueta: "Mermas y ajustes hoy", alerta: datos.mermas_hoy > 0 },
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

export function Filtros({ activo, onElegir }) {
  return (
    <div className={estilos.pills}>
      {FILTROS.map((f) => (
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

export function TablaMovimientos({ datos, variasSedes }) {
  const { movimientos, total } = datos;
  return (
    <div className={estilos.tabla}>
      <div className={estilos.tablaScroll}>
        <div className={estilos.cabecera}>
          <span>Tipo</span>
          <span>Producto</span>
          <span className={estilos.centro}>Cantidad</span>
          <span>Referencia</span>
          <span>Responsable</span>
          <span className={estilos.derecha}>Fecha</span>
        </div>
        {movimientos.length === 0 && <p className={estilos.vacio}>No hay movimientos con estos filtros.</p>}
        {movimientos.map((m) => {
          const chip = CHIPS[grupoDe(m.tipo)];
          const valor = Number(m.cantidad);
          return (
            <div key={m.id} className={`${estilos.fila} ${chip.fila}`}>
              <span className={`${estilos.chip} ${chip.clase}`} title={m.tipo_texto}>
                {chip.texto}
              </span>
              <span>
                <span className={estilos.producto}>{m.producto}</span>
                {variasSedes && <span className={estilos.subtexto}>{m.sede}</span>}
              </span>
              <span className={`${estilos.centro} ${estilos.cantidad} ${valor > 0 ? estilos.positivo : estilos.negativo}`}>
                {valor > 0 ? "+" : "−"}
                {cantidad(Math.abs(valor))} {m.unidad}
              </span>
              <span className={estilos.referencia}>{m.referencia}</span>
              <span className={estilos.responsable}>{m.responsable ?? "Sistema (automático)"}</span>
              <span className={estilos.fecha}>{cuando(m.fecha)}</span>
            </div>
          );
        })}
      </div>
      <div className={estilos.pie}>
        {total > movimientos.length
          ? `Mostrando los ${movimientos.length} más recientes de ${total} movimientos`
          : `${total} ${total === 1 ? "movimiento" : "movimientos"}`}
      </div>
    </div>
  );
}

// --- Registrar ajuste manual (panel lateral) --------------------------------

function Campo({ etiqueta, error, children }) {
  return (
    <div className={estilos.campo}>
      <span className={estilos.campoEtiqueta}>{etiqueta}</span>
      {children}
      {error && <span className={estilos.errorCampo}>{error}</span>}
    </div>
  );
}

function Opciones({ opciones, valor, onElegir }) {
  return (
    <div className={estilos.opciones}>
      {opciones.map((o) => (
        <button
          key={o.id}
          type="button"
          onClick={() => onElegir(o.id)}
          className={`${estilos.opcion} ${valor === o.id ? estilos.opcionActiva : ""}`}
        >
          {o.nombre}
        </button>
      ))}
    </div>
  );
}

function ElegirProducto({ movimientos }) {
  return (
    <div className={estilos.buscador}>
      <input
        value={movimientos.textoProducto}
        onChange={(e) => movimientos.setTextoProducto(e.target.value)}
        placeholder="Buscar producto…"
        className={estilos.entrada}
      />
      {movimientos.resultados.length > 0 && (
        <ul className={estilos.resultados}>
          {movimientos.resultados.map((p) => (
            <li key={p.id}>
              <button type="button" onClick={() => movimientos.elegirProducto(p)}>
                {p.nombre}
                <small>{p.unidad}</small>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function textoLote(lote) {
  const vence = lote.fecha_vencimiento ? ` · vence ${lote.fecha_vencimiento}` : "";
  return `${lote.numero} · ${lote.sede} · ${cantidad(lote.cantidad_actual)} ${lote.unidad}${vence}`;
}

export function FormularioAjuste({ movimientos }) {
  const { producto, formulario, errores, cambiar } = movimientos;
  return (
    <form className={estilos.panel} onSubmit={movimientos.registrar}>
      <p className={estilos.panelTitulo}>Registrar ajuste manual</p>
      <p className={estilos.panelSub}>Para mermas, pérdidas o correcciones de conteo</p>

      <Campo etiqueta="Producto" error={errores.producto}>
        {producto ? (
          <div className={estilos.elegido}>
            <span>{producto.nombre}</span>
            <button type="button" onClick={movimientos.quitarProducto}>
              Cambiar
            </button>
          </div>
        ) : (
          <ElegirProducto movimientos={movimientos} />
        )}
      </Campo>

      <Campo etiqueta="Tipo de ajuste" error={errores.tipo}>
        <Opciones
          opciones={[
            { id: "merma", nombre: "Merma (salida)" },
            { id: "correccion", nombre: "Corrección de conteo" },
          ]}
          valor={formulario.tipo}
          onElegir={(v) => cambiar("tipo", v)}
        />
      </Campo>

      {formulario.tipo === "correccion" && (
        <Campo etiqueta="La corrección…" error={errores.direccion}>
          <Opciones
            opciones={[
              { id: "entrada", nombre: "Suma (había más)" },
              { id: "salida", nombre: "Resta (había menos)" },
            ]}
            valor={formulario.direccion}
            onElegir={(v) => cambiar("direccion", v)}
          />
        </Campo>
      )}

      {producto && (
        <Campo etiqueta="Lote" error={errores.lote}>
          {movimientos.lotes.length === 0 ? (
            <p className={estilos.advertencia}>
              {restaStock(formulario) ? "Este producto no tiene lotes con stock en tus sedes." : "Este producto no tiene lotes en tus sedes."}
            </p>
          ) : (
            <select value={formulario.lote} onChange={(e) => cambiar("lote", e.target.value)} className={estilos.entrada}>
              {movimientos.lotes.map((l) => (
                <option key={l.id} value={l.id}>
                  {textoLote(l)}
                </option>
              ))}
            </select>
          )}
        </Campo>
      )}

      <Campo etiqueta={`Cantidad${producto ? ` (${producto.unidad})` : ""}`} error={errores.cantidad}>
        <input
          type="number"
          min="0"
          step="0.001"
          inputMode="decimal"
          value={formulario.cantidad}
          onChange={(e) => cambiar("cantidad", e.target.value)}
          className={`${estilos.entrada} ${errores.cantidad ? estilos.entradaError : ""}`}
          required
        />
      </Campo>

      {formulario.tipo === "merma" && (
        <Campo etiqueta="Causa" error={errores.causa}>
          <Opciones opciones={CAUSAS} valor={formulario.causa} onElegir={(v) => cambiar("causa", v)} />
        </Campo>
      )}

      <Campo
        etiqueta={motivoObligatorio(formulario) ? "Motivo (obligatorio)" : "Nota adicional (opcional)"}
        error={errores.observaciones}
      >
        <textarea
          rows={2}
          value={formulario.observaciones}
          onChange={(e) => cambiar("observaciones", e.target.value)}
          placeholder="Ej: envase roto al descargar, conteo físico del viernes…"
          className={`${estilos.entrada} ${errores.observaciones ? estilos.entradaError : ""}`}
        />
      </Campo>

      <div className={estilos.nota}>
        Este ajuste queda registrado en el historial y actualiza el stock del lote de inmediato. No se puede editar
        una vez guardado — solo revertir con otro ajuste.
      </div>

      <MensajeError>{movimientos.errorAjuste}</MensajeError>
      {movimientos.aviso && <p className={estilos.aviso}>✓ {movimientos.aviso}</p>}

      <button type="submit" disabled={!formulario.lote || movimientos.guardando} className={estilos.guardar}>
        {movimientos.guardando ? "Registrando…" : "Registrar ajuste"}
      </button>
    </form>
  );
}
