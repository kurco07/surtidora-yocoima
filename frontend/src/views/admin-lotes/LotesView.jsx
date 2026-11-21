"use client";

import { useLotesController } from "@/controllers/lotesController";
import { MensajeError, PestanasInventario } from "@/views/compartido/componentes";

import estilos from "./admin-lotes.module.css";
import {
  CabeceraProducto,
  Encabezado,
  Estadisticas,
  FormularioLote,
  ModalFraccion,
  Selector,
  SinProducto,
  TablaLotes,
} from "./componentes";

// Lotes y vencimientos (HU3): stock por lote en orden FEFO, entrada de
// mercancía y fraccionamiento de un lote en presentaciones (HU10).
export default function LotesView() {
  const lotes = useLotesController();
  const { datos } = lotes;

  return (
    <main className={estilos.pagina}>
      <Encabezado lotes={lotes} />
      <PestanasInventario activa="lotes" />

      {lotes.error && <MensajeError>{lotes.error}</MensajeError>}
      {lotes.cargando && <p className={estilos.mensaje}>Cargando lotes…</p>}

      {datos && (
        <div className={lotes.actualizando ? estilos.actualizando : ""}>
          <Selector sugeridos={datos.sugeridos} producto={datos.producto} onElegir={lotes.elegirProducto} />
          {datos.producto && <CabeceraProducto producto={datos.producto} />}
          <Estadisticas datos={datos} />

          <div className={estilos.distribucion}>
            <TablaLotes
              lotes={datos.lotes}
              producto={datos.producto}
              variasSedes={lotes.variasSedes && !lotes.sede}
              onElegirProducto={lotes.elegirProducto}
              onFraccionar={lotes.abrirFraccion}
            />
            {datos.producto && lotes.formulario ? <FormularioLote lotes={lotes} /> : <SinProducto />}
          </div>
        </div>
      )}

      {lotes.fraccion && <ModalFraccion lotes={lotes} />}
    </main>
  );
}
