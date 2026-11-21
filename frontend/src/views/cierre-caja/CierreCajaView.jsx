import { useCierreCajaController } from "@/controllers/cierreCajaController";
import { MensajeError } from "@/views/compartido/componentes";

import estilos from "./cierre-caja.module.css";
import { DatosTurno, ResumenVentas, TablaArqueo } from "./componentes";

// Fin del turno (HU12): contar el dinero, compararlo con lo esperado y cerrar.
export default function CierreCajaView({ onVolver, onTerminar }) {
  const cierre = useCierreCajaController();

  if (cierre.reporte) return <Reporte reporte={cierre.reporte} onTerminar={onTerminar} />;

  return (
    <div className={estilos.tarjeta}>
      <p className={estilos.antetitulo}>Fin de turno</p>
      <h1 className={estilos.titulo}>Cerrar caja</h1>
      <p className={estilos.explicacion}>
        Cuenta el efectivo de la gaveta y revisa los pagos electrónicos en el banco o el punto. Escribe lo que hay
        realmente: el sistema lo compara con lo esperado.
      </p>

      {cierre.cargando && <p className={estilos.mensaje}>Calculando el turno…</p>}

      {cierre.resumen && (
        <form onSubmit={cierre.cerrar}>
          <DatosTurno resumen={cierre.resumen} />
          <ResumenVentas ventas={cierre.resumen.ventas} />
          <h2 className={estilos.seccion}>Arqueo por método de pago</h2>
          <TablaArqueo lineas={cierre.lineas} cierre={cierre} />

          <label className={estilos.observaciones}>
            <span className={estilos.etiquetaCampo}>
              Observaciones {cierre.descuadre ? "(obligatorias si hay diferencias)" : "(opcional)"}
            </span>
            <textarea
              rows={2}
              value={cierre.observaciones}
              onChange={(e) => cierre.setObservaciones(e.target.value)}
              placeholder="Ej. faltan $2 por un vuelto mal dado…"
              className={cierre.descuadre && !cierre.observaciones.trim() ? estilos.textareaAlerta : ""}
            />
          </label>

          <MensajeError>{cierre.error}</MensajeError>

          <div className={estilos.acciones}>
            <button type="button" onClick={onVolver} className={estilos.botonContorno}>
              ← Volver a vender
            </button>
            <button type="submit" disabled={!cierre.puedeCerrar} className={estilos.boton}>
              {cierre.enviando ? "Cerrando…" : "Cerrar caja"}
            </button>
          </div>
        </form>
      )}

      {!cierre.resumen && cierre.error && (
        <>
          <MensajeError>{cierre.error}</MensajeError>
          <button type="button" onClick={onVolver} className={estilos.botonContorno}>
            ← Volver
          </button>
        </>
      )}
    </div>
  );
}

function Reporte({ reporte, onTerminar }) {
  return (
    <div className={`${estilos.tarjeta} ${estilos.reporte}`}>
      <p className={estilos.antetitulo}>Reporte de cierre</p>
      <h1 className={estilos.titulo}>Caja cerrada ✓</h1>
      <DatosTurno resumen={reporte} />
      <ResumenVentas ventas={reporte.ventas} />
      <h2 className={estilos.seccion}>Arqueo por método de pago</h2>
      <TablaArqueo lineas={reporte.lineas} />
      {reporte.turno.observaciones && (
        <p className={estilos.nota}>
          <b>Observaciones:</b> {reporte.turno.observaciones}
        </p>
      )}
      <div className={`${estilos.acciones} ${estilos.noImprimir}`}>
        <button type="button" onClick={() => window.print()} className={estilos.botonContorno}>
          Imprimir reporte
        </button>
        <button type="button" onClick={onTerminar} className={estilos.boton}>
          Listo
        </button>
      </div>
    </div>
  );
}
