import { bs } from "@/views/compartido/formato";

import estilos from "./abrir-caja.module.css";

// Cajas de una sede; las ocupadas por otro cajero no se pueden elegir.
export function CajasDeSede({ sede, cajaElegida, onElegir }) {
  return (
    <fieldset className={estilos.sede}>
      <legend className={estilos.sedeTitulo}>
        <span>{sede.nombre}</span>
        <span className={estilos.sedeTasa}>
          {sede.tasa ? `$1 = ${bs(sede.tasa.tasa)} (${sede.tasa.fuente})` : "Sin tasa registrada"}
        </span>
      </legend>
      <div className={estilos.cajas}>
        {sede.cajas.map((caja) => (
          <button
            type="button"
            key={caja.id}
            disabled={Boolean(caja.ocupada_por)}
            onClick={() => onElegir(caja.id)}
            className={`${estilos.caja} ${caja.id === cajaElegida ? estilos.cajaElegida : ""}`}
          >
            <span className={estilos.cajaNombre}>{caja.nombre}</span>
            <span className={estilos.cajaEstado}>
              {caja.ocupada_por ? `En uso por ${caja.ocupada_por}` : "Disponible"}
            </span>
          </button>
        ))}
      </div>
    </fieldset>
  );
}

export function CampoFondo({ etiqueta, simbolo, valor, onCambio }) {
  return (
    <label>
      <span className={estilos.etiqueta}>{etiqueta}</span>
      <div className={estilos.monto}>
        <span className={estilos.simbolo}>{simbolo}</span>
        <input
          type="number"
          min="0"
          step="0.01"
          inputMode="decimal"
          value={valor}
          onChange={(e) => onCambio(e.target.value)}
          placeholder="0,00"
        />
      </div>
    </label>
  );
}
