"use client";

import { useConfiguracionController } from "@/controllers/configuracionController";
import { MensajeError } from "@/views/compartido/componentes";

import estilos from "./admin-configuracion.module.css";
import { DatosNegocio, PedidosOnline, TasaDelDia, TiendaOnline } from "./componentes";

// Configuración (maqueta mockup-admin-configuracion.html). El administrador
// edita todo; el gerente solo registra la tasa del día de su sede.
export default function ConfiguracionView() {
  const c = useConfiguracionController();

  return (
    <main className={estilos.pagina}>
      <div className={estilos.encabezado}>
        <p className={estilos.antetitulo}>Administración · Configuración</p>
        <h1 className={estilos.titulo}>Configuración</h1>
      </div>

      {c.error && <MensajeError>{c.error}</MensajeError>}
      {c.cargando && <p className={estilos.mensaje}>Cargando configuración…</p>}

      {c.datos && (
        <div className={estilos.columnas}>
          <div>
            {c.puedeEditar ? (
              <form onSubmit={c.guardar}>
                <DatosNegocio c={c} />
                <TiendaOnline c={c} />
                <PedidosOnline c={c} />
                <div className={estilos.barraGuardar}>
                  <MensajeError>{c.errorGuardar}</MensajeError>
                  {c.aviso && <p className={estilos.aviso}>✓ {c.aviso}</p>}
                  <button type="submit" disabled={c.guardando} className={estilos.botonPrincipal}>
                    {c.guardando ? "Guardando…" : "Guardar cambios"}
                  </button>
                </div>
              </form>
            ) : (
              <p className={estilos.lectura}>
                Como gerente puedes registrar la tasa del día de tu sede. El resto de la configuración la maneja el
                administrador.
              </p>
            )}
          </div>
          <div>
            <TasaDelDia c={c} />
          </div>
        </div>
      )}
    </main>
  );
}
