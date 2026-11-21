import Image from "next/image";

import { bs } from "@/views/compartido/formato";

import estilos from "./pos.module.css";

// Encabezado del POS (maqueta mockup-pos-nueva-venta.html).
export function Encabezado({
  usuario,
  turno,
  onSalir,
  onCerrarCaja,
  onPedidos,
  pedidosListos,
  onBandeja,
  enBandeja,
  pendientes,
}) {
  const tasa = turno?.tasa ?? null;
  return (
    <header className={estilos.encabezado}>
      <div className={estilos.venta}>
        <Image src="/logo.png" alt="Surtidora Yocoima" width={46} height={46} className={estilos.logo} />
        <div>
          <p className={estilos.etiqueta}>Venta de mostrador</p>
          <p className={estilos.nombre}>Nueva venta</p>
        </div>
      </div>

      <div className={estilos.derecha}>
        {turno && (
          <span className={estilos.chip}>
            {turno.caja} · {turno.sede.nombre}
          </span>
        )}
        {turno && (
          <span className={`${estilos.chip} ${tasa ? estilos.chipTasa : estilos.chipSinTasa}`}>
            {tasa ? `Tasa del día · $1 = ${bs(tasa.tasa)} (${tasa.fuente})` : "Sin tasa del día registrada"}
          </span>
        )}
        <div className={estilos.cajero}>
          <span className={estilos.avatar}>{usuario.nombre[0]}</span>
          <span>
            {usuario.nombre}
            <span className={estilos.rol}>{usuario.rol}</span>
          </span>
        </div>
        {turno && onBandeja && (
          <button onClick={onBandeja} className={`${estilos.salir} ${enBandeja ? estilos.cerrarCaja : ""}`}>
            {enBandeja ? "← Volver a vender" : "Pedidos online"}
            {!enBandeja && pendientes > 0 && <span className={estilos.contador}>{pendientes}</span>}
          </button>
        )}
        {turno && onPedidos && (
          <button onClick={onPedidos} className={estilos.salir}>
            Pedidos por retirar
            {pedidosListos > 0 && <span className={estilos.contador}>{pedidosListos}</span>}
          </button>
        )}
        {turno && onCerrarCaja && (
          <button onClick={onCerrarCaja} className={`${estilos.salir} ${estilos.cerrarCaja}`}>
            Cerrar caja
          </button>
        )}
        <button onClick={onSalir} className={estilos.salir}>
          Salir
        </button>
      </div>
    </header>
  );
}
