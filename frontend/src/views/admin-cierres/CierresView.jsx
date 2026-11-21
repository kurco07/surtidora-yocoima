"use client";

import { useCierresController } from "@/controllers/cierresController";
import { MensajeError } from "@/views/compartido/componentes";

import estilos from "./admin-cierres.module.css";
import { DetalleTurno, Encabezado, Estadisticas, TablaTurnos } from "./componentes";

// Historial y detalle de cierres de caja (HU12): turnos de las sedes del
// usuario, con su arqueo (esperado vs. contado) y sus ventas.
export default function CierresView() {
  const cierres = useCierresController();
  const { datos } = cierres;

  return (
    <main className={estilos.pagina}>
      <Encabezado cierres={cierres} />

      {cierres.error && <MensajeError>{cierres.error}</MensajeError>}
      {cierres.cargando && <p className={estilos.mensaje}>Cargando turnos…</p>}

      {datos && (
        <div className={cierres.actualizando ? estilos.actualizando : ""}>
          <Estadisticas datos={datos.estadisticas} />
          <TablaTurnos
            turnos={datos.turnos}
            variasSedes={cierres.variasSedes && !cierres.sede}
            onAbrir={cierres.abrir}
          />
        </div>
      )}

      {cierres.seleccion && <DetalleTurno cierres={cierres} />}
    </main>
  );
}
