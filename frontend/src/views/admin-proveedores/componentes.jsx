import Link from "next/link";

import { iniciales } from "@/models/proveedoresModel";
import { MensajeError } from "@/views/compartido/componentes";

import estilos from "./admin-proveedores.module.css";

export function Encabezado({ puedeEditar, onNuevo }) {
  return (
    <div className={estilos.encabezado}>
      <div>
        <p className={estilos.antetitulo}>Administración · Inventario · Proveedores</p>
        <h1 className={estilos.titulo}>Proveedores</h1>
      </div>
      {puedeEditar && (
        <button onClick={onNuevo} className={estilos.botonPrimario}>
          + Nuevo proveedor
        </button>
      )}
    </div>
  );
}

export function Estadisticas({ datos }) {
  const tarjetas = [
    { valor: datos.total, etiqueta: "Proveedores registrados" },
    { valor: datos.productos, etiqueta: "Productos cubiertos" },
    { valor: datos.inactivos, etiqueta: datos.inactivos === 1 ? "Proveedor inactivo" : "Proveedores inactivos" },
  ];
  return (
    <div className={estilos.estadisticas}>
      {tarjetas.map((t) => (
        <div key={t.etiqueta} className={estilos.estadistica}>
          <div className={estilos.valor}>{t.valor}</div>
          <div className={estilos.etiqueta}>{t.etiqueta}</div>
        </div>
      ))}
    </div>
  );
}

export function Categorias({ categorias, activa, onElegir }) {
  return (
    <div className={estilos.pills}>
      {[{ id: null, nombre: "Todas" }, ...categorias].map((c) => (
        <button
          key={c.id ?? "todas"}
          onClick={() => onElegir(c.id)}
          className={`${estilos.pill} ${activa === c.id ? estilos.pillActiva : ""}`}
        >
          {c.nombre}
        </button>
      ))}
    </div>
  );
}

export function TablaProveedores({ proveedores, elegido, onElegir }) {
  return (
    <div className={estilos.tabla}>
      <div className={estilos.tablaScroll}>
        <div className={estilos.cabecera}>
          <span>Proveedor</span>
          <span>Contacto</span>
          <span>Entrega estimada</span>
          <span className={estilos.centro}>Productos</span>
          <span>Estado</span>
        </div>
        {proveedores.length === 0 && <p className={estilos.vacio}>No hay proveedores con este filtro.</p>}
        {proveedores.map((p) => (
          <button
            key={p.id}
            type="button"
            onClick={() => onElegir(p.id)}
            className={`${estilos.fila} ${elegido === p.id ? estilos.filaElegida : ""} ${p.activo ? "" : estilos.filaInactiva}`}
          >
            <span className={estilos.proveedor}>
              <span className={estilos.insignia}>{iniciales(p.nombre)}</span>
              <span>
                <span className={estilos.nombre}>{p.nombre}</span>
                <span className={estilos.subtexto}>{p.categoria ?? "Sin categoría"}</span>
              </span>
            </span>
            <span>{p.telefono ?? "—"}</span>
            <span>{p.entrega_estimada ?? "—"}</span>
            <span className={estilos.centro}>{p.productos}</span>
            <span className={`${estilos.chip} ${p.activo ? estilos.chipOk : estilos.chipInactivo}`}>
              {p.activo ? "Activo" : "Inactivo"}
            </span>
          </button>
        ))}
      </div>
      <div className={estilos.pie}>
        {proveedores.length} {proveedores.length === 1 ? "proveedor" : "proveedores"}
      </div>
    </div>
  );
}

export function EditorVacio({ puedeEditar }) {
  return (
    <div className={estilos.editor}>
      <p className={estilos.vacio}>
        {puedeEditar
          ? "Elige un proveedor para ver o cambiar sus datos, o crea uno nuevo."
          : "Elige un proveedor para ver sus datos. Solo el administrador los modifica."}
      </p>
    </div>
  );
}

function Campo({ etiqueta, error, children, ancho }) {
  return (
    <label className={`${estilos.campo} ${ancho ? estilos.campoAncho : ""}`}>
      <span className={estilos.campoEtiqueta}>{etiqueta}</span>
      {children}
      {error && <span className={estilos.errorCampo}>{error}</span>}
    </label>
  );
}

function Entrada({ p, campo, area, ...resto }) {
  const props = {
    value: p.formulario[campo] ?? "",
    onChange: (e) => p.cambiar(campo, e.target.value),
    className: `${estilos.entrada} ${p.errores[campo] ? estilos.entradaError : ""}`,
    ...resto,
  };
  return area ? <textarea rows={2} {...props} /> : <input {...props} />;
}

export function EditorProveedor({ p, categorias }) {
  const { formulario, errores, detalle } = p;
  const lectura = !p.puedeEditar;
  return (
    <form className={estilos.editor} onSubmit={p.guardar}>
      <div className={estilos.editorCabeza}>
        <div>
          <p className={estilos.editorTitulo}>{p.esNuevo ? "Nuevo proveedor" : "Editor de proveedor"}</p>
          {detalle && <p className={estilos.subtexto}>{detalle.nombre}</p>}
        </div>
        <button type="button" onClick={p.cerrar} className={estilos.cerrar} aria-label="Cerrar">
          ✕
        </button>
      </div>

      <fieldset disabled={lectura} className={estilos.campos}>
        <div className={estilos.rejilla}>
          <Campo etiqueta="Nombre del proveedor" error={errores.nombre} ancho>
            <Entrada p={p} campo="nombre" maxLength={150} required />
          </Campo>
          <Campo etiqueta="Categoría principal" error={errores.categoria_principal}>
            <select
              value={formulario.categoria_principal}
              onChange={(e) => p.cambiar("categoria_principal", e.target.value)}
              className={estilos.entrada}
            >
              <option value="">Sin categoría</option>
              {categorias.map((c) => (
                <option key={c.id} value={c.id}>
                  {c.nombre}
                </option>
              ))}
            </select>
          </Campo>
          <Campo etiqueta="RIF" error={errores.rif}>
            <Entrada p={p} campo="rif" maxLength={30} placeholder="J-12345678-9" />
          </Campo>
          <Campo etiqueta="Teléfono" error={errores.telefono}>
            <Entrada p={p} campo="telefono" maxLength={30} />
          </Campo>
          <Campo etiqueta="Entrega estimada" error={errores.entrega_estimada}>
            <Entrada p={p} campo="entrega_estimada" maxLength={60} placeholder="48 horas" />
          </Campo>
          <Campo etiqueta="Correo electrónico" error={errores.email} ancho>
            <Entrada p={p} campo="email" type="email" maxLength={150} />
          </Campo>
          <Campo etiqueta="Forma de pago" error={errores.forma_pago} ancho>
            <Entrada p={p} campo="forma_pago" maxLength={80} placeholder="Crédito 15 días" />
          </Campo>
          <Campo etiqueta="Dirección" ancho>
            <Entrada p={p} campo="direccion" area />
          </Campo>
          <Campo etiqueta="Nota" ancho>
            <Entrada p={p} campo="nota" area placeholder="Ej: requiere pedido mínimo de $200" />
          </Campo>
        </div>
        <div className={estilos.interruptorFila}>
          <span>
            Proveedor activo
            <small>Inactivo: no se le hacen órdenes ni aparece al recibir mercancía.</small>
          </span>
          <button
            type="button"
            role="switch"
            aria-checked={formulario.activo}
            onClick={() => p.cambiar("activo", !formulario.activo)}
            className={`${estilos.interruptor} ${formulario.activo ? estilos.interruptorEncendido : ""}`}
          />
        </div>
      </fieldset>

      {detalle && (
        <>
          <p className={estilos.seccion}>Productos que suministra</p>
          {detalle.productos.length === 0 ? (
            <p className={estilos.subtexto}>Todavía no hay lotes recibidos de este proveedor.</p>
          ) : (
            <ul className={estilos.productos}>
              {detalle.productos.map((nombre) => (
                <li key={nombre}>{nombre}</li>
              ))}
            </ul>
          )}
          <Link href="/panel/inventario/compras" className={estilos.enlace}>
            Ver órdenes de compra ({detalle.ordenes}) →
          </Link>
        </>
      )}

      <MensajeError>{p.errorEditor}</MensajeError>
      {p.aviso && <p className={estilos.aviso}>✓ {p.aviso}</p>}
      {!lectura && (
        <>
          <button type="submit" disabled={p.guardando} className={estilos.guardar}>
            {p.guardando ? "Guardando…" : p.esNuevo ? "Crear proveedor" : "Guardar cambios"}
          </button>
          {detalle && (
            <button type="button" onClick={p.eliminar} className={estilos.eliminar}>
              Eliminar proveedor
            </button>
          )}
        </>
      )}
    </form>
  );
}
