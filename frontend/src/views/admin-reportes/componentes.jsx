import { proporciones } from "@/models/reportesModel";
import { cantidad, usd } from "@/views/compartido/formato";

import estilos from "./admin-reportes.module.css";

function usdCorto(valor) {
  return `$${Number(valor).toLocaleString("en-US", { maximumFractionDigits: 0 })}`;
}

function Panel({ titulo, sub, children }) {
  return (
    <div className={estilos.panel}>
      <p className={estilos.panelTitulo}>{titulo}</p>
      {sub && <p className={estilos.panelSub}>{sub}</p>}
      {children}
    </div>
  );
}

function Vacio() {
  return <p className={estilos.vacio}>Sin ventas en este período.</p>;
}

// --- Encabezado -------------------------------------------------------------

export function Encabezado({ reportes }) {
  const { filtros, cambiar } = reportes;
  return (
    <div className={estilos.encabezado}>
      <div>
        <p className={estilos.antetitulo}>Administración · Reportes · {reportes.nombreSede ?? "Todas las sedes"}</p>
        <h1 className={estilos.titulo}>Reportes y analítica</h1>
      </div>
      <div className={estilos.acciones}>
        {reportes.variasSedes && (
          <select
            value={filtros.sede ?? ""}
            onChange={(e) => cambiar("sede", e.target.value)}
            className={estilos.selectorSede}
            aria-label="Sede"
          >
            <option value="">Todas las sedes</option>
            {reportes.sedes.map((s) => (
              <option key={s.id} value={s.id}>
                {s.nombre}
              </option>
            ))}
          </select>
        )}
        <div className={estilos.periodos}>
          {reportes.periodos.map((p) => (
            <button
              key={p.id}
              onClick={() => cambiar("periodo", p.id)}
              className={`${estilos.periodo} ${filtros.periodo === p.id ? estilos.periodoActivo : ""}`}
            >
              {p.nombre}
            </button>
          ))}
        </div>
        <button onClick={reportes.exportar} disabled={!reportes.datos} className={estilos.exportar}>
          Exportar reporte
        </button>
      </div>
      {filtros.periodo === "personalizado" && (
        <div className={estilos.fechas}>
          <label>
            Desde
            <input type="date" value={filtros.desde} onChange={(e) => cambiar("desde", e.target.value)} />
          </label>
          <label>
            Hasta
            <input type="date" value={filtros.hasta} onChange={(e) => cambiar("hasta", e.target.value)} />
          </label>
        </div>
      )}
    </div>
  );
}

// --- Tarjetas ---------------------------------------------------------------

export function Estadisticas({ datos }) {
  const tarjetas = [
    { valor: usd(datos.ventas), etiqueta: "Ventas del período" },
    { valor: datos.pedidos.toLocaleString("es-VE"), etiqueta: "Pedidos" },
    { valor: usd(datos.ticket), etiqueta: "Ticket promedio" },
    {
      valor: usd(datos.ganancia),
      etiqueta: `Ganancia bruta · margen ${datos.margen}%`,
      ayuda: `Ventas menos el costo de los lotes vendidos (${usd(datos.costo)}).`,
      destacada: true,
    },
  ];
  return (
    <div className={estilos.estadisticas}>
      {tarjetas.map((t) => (
        <div key={t.etiqueta} className={`${estilos.estadistica} ${t.destacada ? estilos.destacada : ""}`} title={t.ayuda}>
          <div className={estilos.valor}>{t.valor}</div>
          <div className={estilos.etiqueta}>{t.etiqueta}</div>
        </div>
      ))}
    </div>
  );
}

// --- Gráfico de ventas ------------------------------------------------------

export function VentasPorPeriodo({ barras }) {
  const altos = proporciones(barras);
  const porDia = barras.length > 0 && barras[0].desde === barras[0].hasta;
  const sub = porDia ? "Ventas por día" : barras[0]?.etiqueta.startsWith("Sem") ? "Ventas por semana" : "Ventas por mes";
  return (
    <Panel titulo={sub} sub={`${barras.length} ${porDia ? "días" : "barras"} del período elegido`}>
      <div className={estilos.grafico}>
        {barras.map((b, i) => (
          <div
            key={b.desde}
            className={`${estilos.columna} ${b.actual ? estilos.columnaActual : ""}`}
            title={`${b.desde} a ${b.hasta}: ${usd(b.total)}`}
          >
            <span className={estilos.columnaValor}>{usdCorto(b.total)}</span>
            <div className={estilos.barra} style={{ height: `${Math.max(altos[i] * 120, 3)}px` }} />
            <span className={estilos.columnaEtiqueta}>{b.etiqueta}</span>
          </div>
        ))}
      </div>
    </Panel>
  );
}

// --- Filas con barra horizontal ---------------------------------------------

function Fila({ nombre, detalle, porcentaje, clase }) {
  return (
    <div className={estilos.fila}>
      <div className={estilos.filaArriba}>
        <span className={estilos.filaNombre}>{nombre}</span>
        <span className={estilos.filaDetalle}>{detalle}</span>
      </div>
      <div className={estilos.pista}>
        <div className={`${estilos.relleno} ${clase ?? ""}`} style={{ width: `${porcentaje}%` }} />
      </div>
    </div>
  );
}

export function HorasPico({ horas }) {
  return (
    <Panel titulo="Horas pico" sub="Pedidos por franja horaria">
      {horas.length === 0 && <Vacio />}
      {horas.map((h) => (
        <div key={h.franja} className={estilos.hora}>
          <span className={estilos.horaFranja}>{h.franja}</span>
          <div className={estilos.pista}>
            <div className={estilos.relleno} style={{ width: `${h.proporcion}%` }} />
          </div>
          <span className={estilos.horaNivel}>
            {h.nivel} · {h.pedidos}
          </span>
        </div>
      ))}
    </Panel>
  );
}

export function PorCanal({ canales }) {
  return (
    <Panel titulo="Ventas por canal" sub="Mostrador vs. tienda online">
      {canales.map((c) => (
        <Fila
          key={c.canal}
          nombre={c.nombre}
          detalle={`${c.porcentaje}% · ${usd(c.total)}`}
          porcentaje={c.porcentaje}
          clase={c.canal === "ecommerce" ? estilos.rellenoCielo : null}
        />
      ))}
      {Number(canales.find((c) => c.canal === "ecommerce")?.total) === 0 && (
        <p className={estilos.nota}>La tienda online todavía no está activa.</p>
      )}
    </Panel>
  );
}

export function PorCategoria({ categorias }) {
  return (
    <Panel titulo="Ventas por categoría" sub="Participación y margen de cada categoría">
      {categorias.length === 0 && <Vacio />}
      {categorias.map((c) => (
        <Fila
          key={c.nombre}
          nombre={c.nombre}
          detalle={`${c.porcentaje}% · ${usd(c.total)} · margen ${c.margen}%`}
          porcentaje={c.porcentaje}
        />
      ))}
    </Panel>
  );
}

export function PorSede({ sedes }) {
  return (
    <Panel titulo="Comparación por sede" sub="Ventas, pedidos y ticket promedio">
      {sedes.length === 0 && <Vacio />}
      {sedes.map((s) => (
        <Fila
          key={s.sede}
          nombre={s.sede}
          detalle={`${s.porcentaje}% · ${usd(s.total)} · ${s.pedidos} pedidos · ticket ${usd(s.ticket)}`}
          porcentaje={s.porcentaje}
          clase={estilos.rellenoDorado}
        />
      ))}
    </Panel>
  );
}

export function MasVendidos({ productos }) {
  return (
    <Panel titulo="Productos más vendidos" sub="Por ingreso, con su ganancia real">
      {productos.length === 0 ? (
        <Vacio />
      ) : (
        <div className={estilos.tablaScroll}>
          <table className={estilos.tabla}>
            <thead>
              <tr>
                <th>Producto</th>
                <th>Cantidad</th>
                <th>Ventas</th>
                <th>Ganancia</th>
                <th>Margen</th>
              </tr>
            </thead>
            <tbody>
              {productos.map((p) => (
                <tr key={p.producto}>
                  <td>{p.producto}</td>
                  <td>
                    {cantidad(p.cantidad)} {p.unidad}
                  </td>
                  <td>{usd(p.total)}</td>
                  <td>{usd(p.ganancia)}</td>
                  <td className={p.margen < 15 ? estilos.margenBajo : estilos.margenBueno}>{p.margen}%</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </Panel>
  );
}
