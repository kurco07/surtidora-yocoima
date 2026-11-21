import { estadoArqueo } from "@/models/cierresModel";
import { DatosTurno, ResumenVentas, TablaArqueo } from "@/views/cierre-caja/componentes";
import { MensajeError, Modal } from "@/views/compartido/componentes";
import { bs, usd } from "@/views/compartido/formato";

import estilos from "./admin-cierres.module.css";

function monto(valor, moneda) {
  return moneda === "VES" ? bs(valor) : usd(valor);
}

function fechaHora(fecha) {
  if (!fecha) return "—";
  return new Date(fecha).toLocaleString("es-VE", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
}

function hora(fecha) {
  return new Date(fecha).toLocaleTimeString("es-VE", { hour: "numeric", minute: "2-digit" });
}

// --- Encabezado -------------------------------------------------------------

export function Encabezado({ cierres }) {
  return (
    <div className={estilos.encabezado}>
      <div>
        <p className={estilos.antetitulo}>Administración · Caja · {cierres.nombreSede ?? "Todas las sedes"}</p>
        <h1 className={estilos.titulo}>Cierres de caja</h1>
      </div>
      <div className={estilos.acciones}>
        <SelectorSede cierres={cierres} />
        <div className={estilos.periodos}>
          {cierres.periodos.map((p) => (
            <button
              key={p.id}
              onClick={() => cierres.elegirPeriodo(p.id)}
              className={`${estilos.periodo} ${cierres.periodo === p.id ? estilos.periodoActivo : ""}`}
            >
              {p.nombre}
            </button>
          ))}
        </div>
      </div>
    </div>
  );
}

function SelectorSede({ cierres }) {
  if (!cierres.variasSedes) {
    return cierres.nombreSede ? <span className={estilos.chipSede}>{cierres.nombreSede}</span> : null;
  }
  return (
    <select
      value={cierres.sede ?? ""}
      onChange={(e) => cierres.elegirSede(e.target.value)}
      className={estilos.selectorSede}
      aria-label="Sede"
    >
      <option value="">Todas las sedes</option>
      {cierres.sedes.map((s) => (
        <option key={s.id} value={s.id}>
          {s.nombre}
        </option>
      ))}
    </select>
  );
}

export function Estadisticas({ datos }) {
  const tarjetas = [
    { valor: datos.abiertos, etiqueta: "Cajas abiertas ahora" },
    { valor: datos.cerrados, etiqueta: "Turnos cerrados" },
    { valor: datos.con_diferencias, etiqueta: "Cierres con diferencias", alerta: datos.con_diferencias > 0 },
    { valor: usd(datos.vendido), etiqueta: "Vendido en estos turnos" },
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

// --- Tabla de turnos --------------------------------------------------------

function Arqueo({ turno }) {
  const estado = estadoArqueo(turno);
  if (estado === "abierto") return <span className={`${estilos.chip} ${estilos.chipAbierto}`}>Abierta</span>;
  if (estado === "cuadra") return <span className={`${estilos.chip} ${estilos.chipOk}`}>✓ Cuadra</span>;
  return (
    <span className={estilos.diferencias}>
      {Object.entries(turno.diferencias).map(([moneda, valor]) => (
        <span key={moneda} className={`${estilos.chip} ${Number(valor) < 0 ? estilos.chipFalta : estilos.chipSobra}`}>
          {Number(valor) < 0 ? "Falta" : "Sobra"} {monto(Math.abs(Number(valor)), moneda)}
        </span>
      ))}
    </span>
  );
}

export function TablaTurnos({ turnos, variasSedes, onAbrir }) {
  return (
    <div className={estilos.tabla}>
      <div className={estilos.tablaScroll}>
        <div className={estilos.cabecera}>
          <span>Caja</span>
          <span>Cajero</span>
          <span>Apertura</span>
          <span>Cierre</span>
          <span className={estilos.num}>Ventas</span>
          <span className={estilos.num}>Total</span>
          <span>Arqueo</span>
        </div>
        {turnos.length === 0 && <p className={estilos.vacio}>No hay turnos de caja en este período.</p>}
        {turnos.map((t) => (
          <button key={t.id} type="button" onClick={() => onAbrir(t.id)} className={estilos.fila}>
            <span>
              <span className={estilos.caja}>{t.caja}</span>
              {variasSedes && <span className={estilos.subtexto}>{t.sede}</span>}
            </span>
            <span>{t.cajero}</span>
            <span>{fechaHora(t.apertura)}</span>
            <span>{t.estado === "abierto" ? <span className={estilos.subtexto}>En curso</span> : fechaHora(t.cierre)}</span>
            <span className={estilos.num}>{t.ventas}</span>
            <span className={`${estilos.num} ${estilos.total}`}>{usd(t.total)}</span>
            <Arqueo turno={t} />
          </button>
        ))}
      </div>
      <div className={estilos.pie}>Toca un turno para ver su arqueo y sus ventas</div>
    </div>
  );
}

// --- Detalle (modal) --------------------------------------------------------

export function DetalleTurno({ cierres }) {
  const { detalle } = cierres;
  const abierto = detalle?.turno.estado === "abierto";
  return (
    <Modal
      antetitulo={abierto ? "Turno en curso" : "Reporte de cierre"}
      titulo={detalle ? `${detalle.turno.caja} · ${detalle.turno.sede}` : "Cargando…"}
      onCerrar={cierres.cerrar}
      anchoMaximo={960}
    >
      <MensajeError>{cierres.errorDetalle}</MensajeError>
      {detalle && (
        <div className={estilos.detalle}>
          <DatosTurno resumen={detalle} />
          <ResumenVentas ventas={detalle.ventas} />
          <h3 className={estilos.seccion}>Arqueo por método de pago</h3>
          {abierto && (
            <p className={estilos.nota}>
              La caja sigue abierta: lo esperado es hasta este momento y lo contado se llena cuando el cajero la
              cierre.
            </p>
          )}
          <TablaArqueo lineas={detalle.lineas} />
          {detalle.turno.observaciones && (
            <p className={estilos.nota}>
              <b>Observaciones del cajero:</b> {detalle.turno.observaciones}
            </p>
          )}
          <h3 className={estilos.seccion}>Ventas del turno</h3>
          <VentasTurno ventas={detalle.detalle_ventas} />
        </div>
      )}
    </Modal>
  );
}

function VentasTurno({ ventas }) {
  if (ventas.length === 0) return <p className={estilos.vacio}>Sin ventas en este turno.</p>;
  return (
    <ul className={estilos.ventas}>
      {ventas.map((v) => (
        <li key={v.id} className={v.estado === "cancelada" ? estilos.ventaCancelada : ""}>
          <span className={estilos.ventaNumero}>#{v.numero}</span>
          <span className={estilos.ventaHora}>{hora(v.fecha)}</span>
          <span className={estilos.ventaCliente}>{v.cliente ?? "Consumidor final"}</span>
          <span className={estilos.ventaPagos}>
            {v.pagos
              .map((p) => `${p.tipo === "vuelto" ? "Vuelto " : ""}${p.metodo} ${monto(p.monto, p.moneda)}`)
              .join(" · ")}
          </span>
          <span className={estilos.ventaTotal}>{v.estado === "cancelada" ? "Cancelada" : usd(v.total)}</span>
        </li>
      ))}
    </ul>
  );
}
