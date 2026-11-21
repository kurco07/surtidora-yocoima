import { DibujoProducto } from "@/views/compartido/componentes";
import {
  cantidad,
  fechaCorta,
  haceCuanto,
  usd,
} from "@/views/compartido/formato";

import estilos from "./admin-inicio.module.css";

const TEXTO_PERIODO = { hoy: "de hoy", semana: "de la semana", mes: "del mes" };

// Color del estado de un pedido (maqueta: .status-chip).
const COLOR_ESTADO = {
  completada: estilos.chipVerde,
  entregado: estilos.chipVerde,
  en_camino: estilos.chipCielo,
  cancelada: estilos.chipRojo,
};

// --- Encabezado -----------------------------------------------------------

export function Encabezado({ usuario, hoy, periodos, periodo, onPeriodo, alertas, filtroSede }) {
  const panel = usuario.rol === "Gerente de sede" ? "Panel de sede" : "Panel de administración";
  return (
    <div className={estilos.encabezado}>
      <div>
        <p className={estilos.antetitulo}>
          {panel} · {filtroSede.nombreSede ?? "Todas las sedes"} · {fechaCorta(hoy)}
        </p>
        <h1 className={estilos.saludo}>Hola, {usuario.nombre.split(" ")[0]}</h1>
      </div>
      <div className={estilos.acciones}>
        <SelectorSede filtro={filtroSede} />
        <div className={estilos.periodos}>
          {periodos.map((p) => (
            <button
              key={p.id}
              onClick={() => onPeriodo(p.id)}
              className={`${estilos.periodo} ${periodo === p.id ? estilos.periodoActivo : ""}`}
            >
              {p.nombre}
            </button>
          ))}
        </div>
        <div
          className={estilos.campana}
          title={alertas ? `${alertas} alertas de inventario` : "Sin alertas"}
        >
          <svg
            viewBox="0 0 24 24"
            width={16}
            height={16}
            fill="none"
            stroke="currentColor"
            strokeWidth={1.8}
          >
            <path d="M6 8a6 6 0 1112 0c0 4 1.5 5.5 1.5 5.5H4.5S6 12 6 8z" />
            <path d="M9.5 16a2.5 2.5 0 005 0" />
          </svg>
          {alertas > 0 && <span className={estilos.punto} />}
        </div>
        <div className={estilos.avatar}>{usuario.nombre[0]}</div>
      </div>
    </div>
  );
}

// Con varias sedes: "Todas las sedes" o una sola. Con una sede: solo su nombre.
function SelectorSede({ filtro }) {
  if (!filtro.variasSedes) {
    return filtro.nombreSede ? <span className={estilos.chipSede}>{filtro.nombreSede}</span> : null;
  }
  return (
    <select
      value={filtro.sede ?? ""}
      onChange={(e) => filtro.elegirSede(e.target.value)}
      className={estilos.selectorSede}
      aria-label="Sede"
    >
      <option value="">Todas las sedes</option>
      {filtro.sedes.map((s) => (
        <option key={s.id} value={s.id}>
          {s.nombre}
        </option>
      ))}
    </select>
  );
}

// --- Estadísticas -----------------------------------------------------------

function Variacion({ valor }) {
  if (valor === null || valor === undefined) return null;
  return (
    <span
      className={`${estilos.variacion} ${valor >= 0 ? estilos.sube : estilos.baja}`}
    >
      {valor > 0 ? "+" : ""}
      {valor}%
    </span>
  );
}

function Estadistica({ valor, etiqueta, variacion, alerta }) {
  return (
    <div className={estilos.estadistica}>
      <div className={estilos.estadisticaArriba}>
        <div
          className={`${estilos.valor} ${alerta ? estilos.valorAlerta : ""}`}
        >
          {valor}
        </div>
        <Variacion valor={variacion} />
      </div>
      <div className={estilos.etiqueta}>{etiqueta}</div>
    </div>
  );
}

export function Estadisticas({ datos, periodo }) {
  const texto = TEXTO_PERIODO[periodo];
  return (
    <div className={estilos.estadisticas}>
      <Estadistica
        valor={usd(datos.ventas)}
        etiqueta={`Ventas ${texto}`}
        variacion={datos.ventas_variacion}
      />
      <Estadistica
        valor={datos.pedidos}
        etiqueta={`Pedidos ${texto} (mostrador + online)`}
        variacion={datos.pedidos_variacion}
      />
      <Estadistica
        valor={usd(datos.ticket)}
        etiqueta="Ticket promedio"
        variacion={datos.ticket_variacion}
      />
      <Estadistica
        valor={datos.bajo_stock}
        etiqueta="Productos con bajo stock"
        alerta={datos.bajo_stock > 0}
      />
    </div>
  );
}

// --- Paneles ---------------------------------------------------------------

function Panel({ titulo, subtitulo, accion, children }) {
  return (
    <div className={estilos.panel}>
      <div className={estilos.panelCabeza}>
        <div>
          <p className={estilos.panelTitulo}>{titulo}</p>
          <p className={estilos.panelSub}>{subtitulo}</p>
        </div>
        {accion && <span className={estilos.panelPronto}>{accion}</span>}
      </div>
      {children}
    </div>
  );
}

const ALTURA_MAXIMA = 120;

export function VentasSemana({ dias }) {
  const maximo = Math.max(...dias.map((d) => Number(d.total)), 1);
  return (
    <Panel
      titulo="Ventas de la semana"
      subtitulo="Ingresos por día · últimos 7 días"
    >
      <div className={estilos.grafico}>
        {dias.map((d) => (
          <div
            key={d.fecha}
            className={`${estilos.columna} ${d.hoy ? estilos.columnaHoy : ""}`}
          >
            <div className={estilos.columnaValor}>
              ${Math.round(Number(d.total))}
            </div>
            <div
              className={estilos.barra}
              style={{
                height: `${(Number(d.total) / maximo) * ALTURA_MAXIMA}px`,
              }}
            />
            <div className={estilos.columnaDia}>{d.dia}</div>
          </div>
        ))}
      </div>
    </Panel>
  );
}

export function PedidosRecientes({ pedidos, alcance }) {
  return (
    <Panel
      titulo="Pedidos recientes"
      subtitulo={`Mostrador y tienda online · ${alcance}`}
    >
      {pedidos.length === 0 && (
        <p className={estilos.vacio}>Todavía no hay ventas.</p>
      )}
      {pedidos.map((p) => {
        const canal = p.canal === "mostrador" ? "Tienda física" : "Online";
        return (
          <div key={p.id} className={estilos.fila}>
            <div className={estilos.filaIzquierda}>
              <div className={estilos.insignia}>#{p.numero}</div>
              <div>
                <div className={estilos.nombre}>
                  {p.cliente ?? "Cliente de mostrador"}
                </div>
                <div className={estilos.detalle}>
                  {p.tipo_cliente} · {canal} · {p.sede} · {p.items}{" "}
                  {p.items === 1 ? "ítem" : "ítems"}
                </div>
              </div>
            </div>
            <div className={estilos.derecha}>
              <span
                className={`${estilos.chip} ${COLOR_ESTADO[p.estado] ?? estilos.chipCoral}`}
              >
                {p.estado_texto}
              </span>
              <div className={estilos.tiempo}>
                {usd(p.total)} · {haceCuanto(p.fecha)}
              </div>
            </div>
          </div>
        );
      })}
    </Panel>
  );
}

export function MasVendidos({ productos, periodo }) {
  return (
    <Panel
      titulo={`Más vendidos ${TEXTO_PERIODO[periodo]}`}
      subtitulo="Cantidad e ingresos por producto"
    >
      {productos.length === 0 && (
        <p className={estilos.vacio}>Sin ventas en este período.</p>
      )}
      <div className={estilos.top}>
        {productos.map((p, i) => (
          <div key={p.producto} className={estilos.topItem}>
            <div className={`${estilos.miniatura} ${estilos[`p${i % 4}`]}`}>
              <DibujoProducto indice={i} />
            </div>
            <div className={estilos.topInfo}>
              <div className={estilos.nombreChico}>{p.producto}</div>
              <div className={estilos.detalle}>
                {cantidad(p.cantidad)} {p.unidad} vendidos
              </div>
            </div>
            <div className={estilos.ingreso}>{usd(p.ingreso)}</div>
          </div>
        ))}
      </div>
    </Panel>
  );
}

export function AlertasInventario({ alertas, total }) {
  return (
    <Panel
      titulo="Alertas de inventario"
      subtitulo={
        total > alertas.length
          ? `Productos con bajo stock · ${total} en total`
          : "Productos con bajo stock"
      }
      accion="Catálogo: pronto"
    >
      {alertas.length === 0 && (
        <p className={estilos.vacio}>Todo el stock está sobre el mínimo.</p>
      )}
      {alertas.map((a) => (
        <div key={`${a.producto}-${a.sede}`} className={estilos.fila}>
          <div>
            <div className={estilos.nombreChico}>{a.producto}</div>
            <div className={estilos.detalle}>
              Quedan {cantidad(a.stock)} {a.unidad} de {cantidad(a.minimo)} ·{" "}
              {a.sede}
            </div>
          </div>
          <span
            className={`${estilos.chip} ${Number(a.stock) <= 0 ? estilos.chipRojo : estilos.chipCoral}`}
          >
            {Number(a.stock) <= 0 ? "Agotado" : "Bajo stock"}
          </span>
        </div>
      ))}
    </Panel>
  );
}

function textoVencimiento(dias) {
  if (dias < 0) return `Venció hace ${-dias} ${dias === -1 ? "día" : "días"}`;
  if (dias === 0) return "Vence hoy";
  return `Vence en ${dias} ${dias === 1 ? "día" : "días"}`;
}

export function LotesPorVencer({ lotes }) {
  return (
    <Panel
      titulo="Lotes por vencer"
      subtitulo="Próximos 30 días · prioridad de salida FEFO"
      accion="Lotes: pronto"
    >
      {lotes.length === 0 && (
        <p className={estilos.vacio}>
          Ningún lote vence en los próximos 30 días.
        </p>
      )}
      {lotes.map((l) => (
        <div key={`${l.lote}-${l.producto}`} className={estilos.fila}>
          <div>
            <div className={estilos.nombreChico}>{l.producto}</div>
            <div className={estilos.detalle}>
              Lote {l.lote} · {l.sede}
            </div>
          </div>
          <span
            className={`${estilos.chip} ${l.dias <= 7 ? estilos.chipRojo : estilos.chipCoral}`}
          >
            {textoVencimiento(l.dias)}
          </span>
        </div>
      ))}
    </Panel>
  );
}
