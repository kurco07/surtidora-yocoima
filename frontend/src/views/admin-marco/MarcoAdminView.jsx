"use client";

import { useMarcoAdminController } from "@/controllers/marcoAdminController";
import { SinAcceso } from "@/views/compartido/componentes";

import estilos from "./admin-marco.module.css";
import { BarraLateral } from "./componentes";

// Marco común de todas las pantallas del panel: barra lateral + contenido.
export default function MarcoAdminView({ children }) {
  const marco = useMarcoAdminController();

  if (marco.error) {
    return <SinAcceso titulo="No puedes entrar al panel" mensaje={marco.error} onSalir={marco.salir} />;
  }
  if (marco.cargando) return <p className={estilos.cargando}>Cargando…</p>;

  return (
    <div className={estilos.marco}>
      <BarraLateral
        usuario={marco.usuario}
        estaActiva={marco.estaActiva}
        pendientes={marco.pendientes}
        onSalir={marco.salir}
      />
      <div className={estilos.contenido}>{children}</div>
    </div>
  );
}
