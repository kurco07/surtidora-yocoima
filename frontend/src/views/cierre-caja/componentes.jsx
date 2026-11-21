import { diferenciaCentavos, esEfectivo } from "@/models/cierreModel";
import { bs, usd } from "@/views/compartido/formato";

import estilos from "./cierre-caja.module.css";

function monto(valor, moneda) {
  return moneda === "VES" ? bs(valor) : usd(valor);
}

function hora(fecha) {
  return new Date(fecha).toLocaleString("es-VE", {
    weekday: "short",
    day: "numeric",
    month: "short",
    hour: "numeric",
    minute: "2-digit",
  });
}

export function DatosTurno({ resumen }) {
  const { turno, tasa } = resumen;
  return (
    <div className={estilos.datos}>
      <span className={estilos.chip}>
        {turno.caja} · {turno.sede}
      </span>
      <span className={estilos.chip}>Cajero: {turno.cajero}</span>
      <span className={estilos.chip}>Abrió: {hora(turno.apertura)}</span>
      {turno.cierre && <span className={estilos.chip}>Cerró: {hora(turno.cierre)}</span>}
      {tasa && <span className={`${estilos.chip} ${estilos.chipTasa}`}>$1 = {bs(tasa.tasa)}</span>}
    </div>
  );
}

export function ResumenVentas({ ventas }) {
  const tarjetas = [
    { valor: ventas.cantidad, etiqueta: ventas.cantidad === 1 ? "Venta" : "Ventas" },
    { valor: usd(ventas.total), etiqueta: "Total vendido" },
    { valor: usd(ventas.cobrado_usd), etiqueta: "Cobrado (equivalente en $)" },
  ];
  return (
    <div className={estilos.estadisticas}>
      {tarjetas.map((t) => (
        <div key={t.etiqueta} className={estilos.estadistica}>
          <div className={estilos.valor}>{t.valor}</div>
          <div className={estilos.etiqueta}>{t.etiqueta}</div>
        </div>
      ))}
    </div>
  );
}

function Diferencia({ centavos, moneda }) {
  if (centavos === null) return <span className={estilos.pendiente}>—</span>;
  if (centavos === 0) return <span className={estilos.cuadra}>✓ Cuadra</span>;
  const texto = monto(Math.abs(centavos) / 100, moneda);
  return centavos < 0 ? (
    <span className={estilos.falta}>Falta {texto}</span>
  ) : (
    <span className={estilos.sobra}>Sobra {texto}</span>
  );
}

// Tabla del arqueo. Con `cierre` (controlador) se escriben los montos
// contados; sin él muestra lo guardado al cerrar (reporte).
export function TablaArqueo({ lineas, cierre }) {
  return (
    <div className={estilos.tabla}>
      <div className={estilos.tablaScroll}>
        <div className={estilos.cabecera}>
          <span>Método</span>
          <span className={estilos.num}>Fondo</span>
          <span className={estilos.num}>Cobros</span>
          <span className={estilos.num}>Vueltos</span>
          <span className={estilos.num}>Esperado</span>
          <span className={estilos.num}>Contado</span>
          <span className={estilos.num}>Diferencia</span>
        </div>
        {lineas.length === 0 && <p className={estilos.vacio}>No hubo movimientos de dinero en este turno.</p>}
        {lineas.map((linea) => {
          const contado = cierre ? cierre.contados[linea.clave] : linea.contado;
          const error = cierre?.errores[linea.clave];
          return (
            <div key={linea.clave} className={estilos.fila}>
              <span className={estilos.metodo}>
                {linea.metodo}
                <small>{linea.moneda === "VES" ? "Bolívares" : "Dólares"}</small>
              </span>
              <span className={estilos.num}>{monto(linea.apertura, linea.moneda)}</span>
              <span className={estilos.num}>{monto(linea.cobros, linea.moneda)}</span>
              <span className={estilos.num}>
                {Number(linea.vueltos) ? `−${monto(linea.vueltos, linea.moneda)}` : "—"}
              </span>
              <span className={`${estilos.num} ${estilos.esperado}`}>{monto(linea.esperado, linea.moneda)}</span>
              <span className={estilos.num}>
                {cierre ? (
                  <CampoContado linea={linea} cierre={cierre} error={error} />
                ) : (
                  monto(contado, linea.moneda)
                )}
              </span>
              <span className={estilos.num}>
                <Diferencia centavos={diferenciaCentavos(linea, contado ?? "")} moneda={linea.moneda} />
              </span>
            </div>
          );
        })}
      </div>
    </div>
  );
}

function CampoContado({ linea, cierre, error }) {
  return (
    <span className={estilos.contado}>
      <span className={`${estilos.entrada} ${error ? estilos.entradaError : ""}`}>
        <span>{linea.moneda === "VES" ? "Bs" : "$"}</span>
        <input
          type="number"
          min="0"
          step="0.01"
          inputMode="decimal"
          value={cierre.contados[linea.clave] ?? ""}
          onChange={(e) => cierre.contar(linea.clave, e.target.value)}
          placeholder="0,00"
          aria-label={`Contado ${linea.metodo} ${linea.moneda}`}
          title={error}
        />
      </span>
      {!esEfectivo(linea) && (
        <button type="button" onClick={() => cierre.igualAlEsperado(linea)} className={estilos.igual}>
          = esperado
        </button>
      )}
    </span>
  );
}
