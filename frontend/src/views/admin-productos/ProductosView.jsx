"use client";

import { useProductosController } from "@/controllers/productosController";
import { MensajeError, PestanasInventario } from "@/views/compartido/componentes";

import estilos from "./admin-productos.module.css";
import {
  Categorias,
  EditorProducto,
  EditorVacio,
  Encabezado,
  Estadisticas,
  TablaProductos,
} from "./componentes";

// Catálogo de productos del panel (HU1, HU2): tabla + editor lateral.
export default function ProductosView() {
  const productos = useProductosController();
  const { lista } = productos;
  // El gerente de sede ve el catálogo pero no lo modifica (lo decide el backend).
  const soloLectura = lista ? !lista.puede_editar : true;

  return (
    <main className={estilos.pagina}>
      <Encabezado
        texto={productos.texto}
        onTexto={productos.setTexto}
        onNuevo={productos.nuevo}
        soloLectura={soloLectura}
      />
      <PestanasInventario activa="catalogo" />

      {productos.error && <MensajeError>{productos.error}</MensajeError>}
      {productos.cargando && <p className={estilos.mensaje}>Cargando catálogo…</p>}

      {lista && (
        <>
          <Estadisticas datos={lista.estadisticas} />
          <Categorias categorias={lista.categorias} activa={productos.categoria} onElegir={productos.elegirCategoria} />

          <div className={estilos.distribucion}>
            <TablaProductos
              productos={lista.productos}
              total={lista.estadisticas.productos}
              elegido={productos.seleccion}
              onElegir={productos.elegir}
            />
            {productos.formulario ? (
              <EditorProducto editor={productos} opciones={lista} soloLectura={soloLectura} />
            ) : productos.seleccion ? (
              <div className={estilos.editor}>
                {productos.errorEditor ? (
                  <MensajeError>{productos.errorEditor}</MensajeError>
                ) : (
                  <p className={estilos.mensaje}>Cargando producto…</p>
                )}
              </div>
            ) : (
              <EditorVacio soloLectura={soloLectura} />
            )}
          </div>
        </>
      )}
    </main>
  );
}
