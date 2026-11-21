import { useAbrirCajaController } from "@/controllers/abrirCajaController";
import { MensajeError } from "@/views/compartido/componentes";

import estilos from "./abrir-caja.module.css";
import { CajasDeSede, CampoFondo } from "./componentes";

// Paso previo a vender: elegir caja y registrar el fondo inicial (HU12).
export default function AbrirCajaView({ sedes, onAbierta }) {
  const caja = useAbrirCajaController(sedes, onAbierta);

  return (
    <div className={estilos.tarjeta}>
      <p className={estilos.antetitulo}>Inicio de turno</p>
      <h1 className={estilos.titulo}>Abrir caja</h1>
      <p className={estilos.explicacion}>
        Elige la caja donde vas a cobrar y cuenta el efectivo con el que empiezas. Al cerrar el turno se compara lo
        esperado con lo contado.
      </p>

      {caja.sinCajas ? (
        <MensajeError>Tus sedes no tienen cajas registradas. Pídele al administrador que cree una.</MensajeError>
      ) : (
        <form onSubmit={caja.abrir} className={estilos.formulario}>
          {sedes.map((sede) => (
            <CajasDeSede key={sede.id} sede={sede} cajaElegida={caja.cajaId} onElegir={caja.elegirCaja} />
          ))}

          <div className={estilos.fondos}>
            <CampoFondo etiqueta="Fondo en dólares" simbolo="$" valor={caja.fondoUsd} onCambio={caja.setFondoUsd} />
            <CampoFondo etiqueta="Fondo en bolívares" simbolo="Bs" valor={caja.fondoVes} onCambio={caja.setFondoVes} />
          </div>

          <MensajeError>{caja.error}</MensajeError>

          <button type="submit" disabled={!caja.puedeAbrir} className={estilos.boton}>
            {caja.enviando ? "Abriendo…" : "Abrir caja y empezar a vender →"}
          </button>
        </form>
      )}
    </div>
  );
}
