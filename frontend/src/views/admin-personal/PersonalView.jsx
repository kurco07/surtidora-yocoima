"use client";

import { usePersonalController } from "@/controllers/personalController";
import { MensajeError } from "@/views/compartido/componentes";

import estilos from "./admin-personal.module.css";
import { EditorEmpleado, EditorVacio, Encabezado, Estadisticas, Filtros, TablaPersonal } from "./componentes";

// Personal (HU4): empleados, su rol, sus sedes y su acceso. Solo el administrador.
export default function PersonalView() {
  const personal = usePersonalController();
  const { lista } = personal;

  return (
    <main className={estilos.pagina}>
      <Encabezado texto={personal.texto} onTexto={personal.setTexto} onNuevo={personal.nuevo} />

      {personal.error && <MensajeError>{personal.error}</MensajeError>}
      {personal.cargando && <p className={estilos.mensaje}>Cargando personal…</p>}

      {lista && (
        <>
          <Estadisticas datos={lista.estadisticas} />
          <Filtros filtros={personal.filtros} activo={personal.rol} onElegir={personal.elegirRol} />
          <div className={estilos.distribucion}>
            <TablaPersonal empleados={personal.empleados} elegido={personal.seleccion} onElegir={personal.elegir} />
            {personal.formulario ? (
              <EditorEmpleado editor={personal} opciones={lista} />
            ) : personal.seleccion ? (
              <div className={estilos.editor}>
                {personal.errorEditor ? (
                  <MensajeError>{personal.errorEditor}</MensajeError>
                ) : (
                  <p className={estilos.mensaje}>Cargando empleado…</p>
                )}
              </div>
            ) : (
              <EditorVacio />
            )}
          </div>
        </>
      )}
    </main>
  );
}
