"use client";

import { useProveedoresController } from "@/controllers/proveedoresController";
import { MensajeError, PestanasInventario } from "@/views/compartido/componentes";

import estilos from "./admin-proveedores.module.css";
import { Categorias, EditorProveedor, EditorVacio, Encabezado, Estadisticas, TablaProveedores } from "./componentes";

// Proveedores (maqueta mockup-admin-proveedores.html).
export default function ProveedoresView() {
  const p = useProveedoresController();
  const { lista } = p;

  return (
    <main className={estilos.pagina}>
      <Encabezado puedeEditar={p.puedeEditar} onNuevo={p.nuevo} />
      <PestanasInventario activa="proveedores" />
      {p.error && <MensajeError>{p.error}</MensajeError>}
      {p.cargando && <p className={estilos.mensaje}>Cargando proveedores…</p>}

      {lista && (
        <>
          <Estadisticas datos={lista.estadisticas} />
          <Categorias categorias={lista.categorias} activa={p.categoria} onElegir={p.elegirCategoria} />
          <div className={estilos.distribucion}>
            <TablaProveedores proveedores={lista.proveedores} elegido={p.seleccion} onElegir={p.elegir} />
            {p.formulario ? (
              <EditorProveedor p={p} categorias={lista.categorias} />
            ) : p.seleccion ? (
              <div className={estilos.editor}>
                {p.errorEditor ? <MensajeError>{p.errorEditor}</MensajeError> : <p className={estilos.mensaje}>Cargando…</p>}
              </div>
            ) : (
              <EditorVacio puedeEditar={p.puedeEditar} />
            )}
          </div>
        </>
      )}
    </main>
  );
}
