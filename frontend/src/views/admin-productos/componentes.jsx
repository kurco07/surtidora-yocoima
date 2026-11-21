import Link from "next/link";

import {
  avisoPrecios,
  esPresentacion,
  seVendePor,
  UNIDADES_CONTENIDO,
  UNIDADES_FRACCIONADAS,
} from "@/models/productosModel";
import { MensajeError } from "@/views/compartido/componentes";
import { cantidad, usd } from "@/views/compartido/formato";

import estilos from "./admin-productos.module.css";

const ESTADOS = {
  ok: { texto: "OK", clase: estilos.chipOk },
  bajo: { texto: "Bajo stock", clase: estilos.chipAlerta },
  inactivo: { texto: "Inactivo", clase: estilos.chipInactivo },
};

function iniciales(nombre) {
  return nombre
    .replace(/[^\p{L}\s]/gu, "")
    .trim()
    .slice(0, 2)
    .toUpperCase();
}

function porUnidad(producto) {
  return producto.tipo_venta === "fraccionado" ? `/${producto.unidad}` : "/ud";
}

// --- Cabecera de la página --------------------------------------------------

export function Encabezado({ texto, onTexto, onNuevo, soloLectura }) {
  return (
    <div className={estilos.encabezado}>
      <div>
        <p className={estilos.antetitulo}>Administración · Inventario</p>
        <h1 className={estilos.titulo}>Catálogo de productos</h1>
      </div>
      <div className={estilos.acciones}>
        <input
          value={texto}
          onChange={(e) => onTexto(e.target.value)}
          placeholder="Buscar producto, marca o código…"
          className={estilos.buscar}
        />
        {!soloLectura && (
          <button onClick={onNuevo} className={estilos.botonPrimario}>
            + Nuevo producto
          </button>
        )}
      </div>
    </div>
  );
}

export function Estadisticas({ datos }) {
  return (
    <div className={estilos.estadisticas}>
      <div className={estilos.estadistica}>
        <div className={estilos.valor}>{datos.productos}</div>
        <div className={estilos.etiqueta}>Productos registrados</div>
      </div>
      <div className={estilos.estadistica}>
        <div className={estilos.valor}>{datos.categorias}</div>
        <div className={estilos.etiqueta}>Categorías</div>
      </div>
      <div className={estilos.estadistica}>
        <div className={`${estilos.valor} ${datos.bajo_stock ? estilos.valorAlerta : ""}`}>{datos.bajo_stock}</div>
        <div className={estilos.etiqueta}>Productos con stock bajo</div>
      </div>
    </div>
  );
}

export function Categorias({ categorias, activa, onElegir }) {
  const principales = categorias.filter((c) => c.es_principal);
  return (
    <div className={estilos.pills}>
      {[{ id: null, nombre: "Todas" }, ...principales].map((c) => (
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

// --- Tabla ---------------------------------------------------------------------

export function TablaProductos({ productos, total, elegido, onElegir }) {
  return (
    <div className={estilos.tabla}>
      <div className={estilos.tablaScroll}>
        <div className={estilos.cabecera}>
          <span>Producto</span>
          <span>Precio (detal / mayor.)</span>
          <span className={estilos.centro}>Se vende por</span>
          <span className={estilos.centro}>Stock actual</span>
          <span>Último proveedor</span>
          <span>Estado</span>
        </div>
        {productos.length === 0 && <p className={estilos.pie}>No hay productos que coincidan.</p>}
        {productos.map((p) => {
          const estado = ESTADOS[p.estado];
          return (
            <div
              key={p.id}
              role="button"
              tabIndex={0}
              onClick={() => onElegir(p.id)}
              onKeyDown={(e) => (e.key === "Enter" || e.key === " ") && onElegir(p.id)}
              className={`${estilos.fila} ${elegido === p.id ? estilos.filaElegida : ""} ${
                p.estado === "inactivo" ? estilos.filaInactiva : ""
              }`}
            >
              <div className={estilos.producto}>
                <div className={estilos.insignia}>{iniciales(p.nombre)}</div>
                <div>
                  <div className={estilos.nombre}>{p.nombre}</div>
                  <div className={estilos.subtexto}>
                    {p.base ? `Presentación de ${p.base} · ` : ""}
                    {p.categoria}
                    {p.marca ? ` · ${p.marca}` : ""}
                  </div>
                </div>
              </div>
              <div>
                <div className={estilos.precioDetal}>
                  {p.precio_detal ? `${usd(p.precio_detal)} ${porUnidad(p)}` : "—"}
                </div>
                <div className={estilos.precioMayor}>
                  {p.precio_mayorista ? `${usd(p.precio_mayorista)} ${porUnidad(p)}` : "sin precio mayor"}
                </div>
              </div>
              <span className={estilos.centro}>{seVendePor(p)}</span>
              <span className={estilos.centro}>
                {cantidad(p.stock)} {p.unidad}
                {Number(p.stock_minimo) > 0 && (
                  <span className={estilos.stockMinimo}>
                    mín. {cantidad(p.stock_minimo)} {p.unidad}
                  </span>
                )}
              </span>
              <span className={estilos.proveedor}>{p.proveedor ?? "—"}</span>
              <span
                className={`${estilos.chip} ${estado.clase}`}
                title={p.sedes_bajo_stock.length ? `Bajo el mínimo en: ${p.sedes_bajo_stock.join(", ")}` : ""}
              >
                {estado.texto}
              </span>
            </div>
          );
        })}
      </div>
      <div className={estilos.pie}>
        Mostrando {productos.length} de {total} productos
      </div>
    </div>
  );
}

// --- Editor ------------------------------------------------------------------

function Campo({ etiqueta, error, ayuda, children }) {
  return (
    <label className={estilos.campo}>
      <span className={estilos.campoEtiqueta}>{etiqueta}</span>
      {children}
      {error && <span className={estilos.errorCampo}>{error}</span>}
      {!error && ayuda && <span className={estilos.ayuda}>{ayuda}</span>}
    </label>
  );
}

function Entrada({ valor, onCambio, error, ...resto }) {
  return (
    <input
      value={valor ?? ""}
      onChange={(e) => onCambio(e.target.value)}
      className={`${estilos.entrada} ${error ? estilos.entradaError : ""}`}
      {...resto}
    />
  );
}

function Selector({ valor, onCambio, opciones, vacio, error }) {
  return (
    <select
      value={valor ?? ""}
      onChange={(e) => onCambio(e.target.value)}
      className={`${estilos.entrada} ${error ? estilos.entradaError : ""}`}
    >
      {vacio !== undefined && <option value="">{vacio}</option>}
      {opciones.map((o) => (
        <option key={o.id} value={o.id}>
          {o.nombre}
        </option>
      ))}
    </select>
  );
}

function Precio({ etiqueta, valor, onCambio, error, sufijo }) {
  return (
    <Campo etiqueta={etiqueta} error={error}>
      <div className={estilos.conPrefijo}>
        <span>$</span>
        <Entrada valor={valor} onCambio={onCambio} type="number" min="0" step="0.01" inputMode="decimal" placeholder="0.00" />
        {sufijo && <span className={estilos.sufijo}>{sufijo}</span>}
      </div>
    </Campo>
  );
}

function Interruptor({ etiqueta, ayuda, encendido, onCambio, deshabilitado }) {
  return (
    <div className={estilos.interruptorFila}>
      <span>
        {etiqueta}
        {ayuda && <small>{ayuda}</small>}
      </span>
      <button
        type="button"
        role="switch"
        aria-checked={encendido}
        aria-label={etiqueta}
        disabled={deshabilitado}
        onClick={() => onCambio(!encendido)}
        className={`${estilos.interruptor} ${encendido ? estilos.interruptorEncendido : ""}`}
      />
    </div>
  );
}

export function EditorVacio({ soloLectura }) {
  return (
    <div className={`${estilos.editor} ${estilos.editorVacio}`}>
      {soloLectura ? (
        "Elige un producto de la tabla para ver su detalle."
      ) : (
        <>
          Elige un producto de la tabla para editarlo, o crea uno nuevo con <b>+ Nuevo producto</b>.
        </>
      )}
    </div>
  );
}

export function EditorProducto({ editor, opciones, soloLectura }) {
  const { formulario: f, errores, detalle, cambiar } = editor;
  const presentacion = esPresentacion(f);
  const unidadPrecio = f.fraccionado ? `/${f.unidad_medida}` : "/ud";

  return (
    <form onSubmit={editor.guardar} className={estilos.editor}>
      <div className={estilos.editorCabeza}>
        <div>
          <p className={estilos.editorTitulo}>
            {editor.esNuevo ? "Nuevo producto" : soloLectura ? "Detalle del producto" : "Editor de producto"}
          </p>
          <p className={estilos.editorSub}>{editor.esNuevo ? "Completa los datos y guarda" : detalle?.nombre}</p>
        </div>
        <button type="button" onClick={editor.cerrar} aria-label="Cerrar editor" className={estilos.cerrar}>
          ✕
        </button>
      </div>

      {soloLectura && (
        <p className={estilos.lectura}>
          Solo lectura: el catálogo y los precios los modifica el administrador. El stock que ves es el de tus sedes.
        </p>
      )}

      <fieldset disabled={soloLectura} className={estilos.campos}>
      <div className={estilos.foto}>
        <div className={estilos.fotoCaja}>
          <svg viewBox="0 0 24 24" width={22} height={22} fill="none" stroke="currentColor" strokeWidth={1.6}>
            <rect x="3" y="5" width="18" height="14" rx="2" />
            <circle cx="9" cy="10" r="1.6" />
            <path d="M21 16l-5.5-5.5L7 19" />
          </svg>
        </div>
        <div className={estilos.fotoTexto}>
          <strong>Foto del producto</strong> · pronto
          <br />
          Se usará en el catálogo de la tienda online.
        </div>
      </div>

      <Campo etiqueta="Nombre del producto" error={errores.nombre}>
        <Entrada valor={f.nombre} onCambio={(v) => cambiar("nombre", v)} error={errores.nombre} />
      </Campo>
      <Campo etiqueta="Categoría" error={errores.categoria}>
        <Selector
          valor={f.categoria}
          onCambio={(v) => cambiar("categoria", v)}
          opciones={opciones.categorias}
          vacio="Elige una categoría"
          error={errores.categoria}
        />
      </Campo>
      <Campo etiqueta="Marca" error={errores.marca}>
        <Selector valor={f.marca} onCambio={(v) => cambiar("marca", v)} opciones={opciones.marcas} vacio="Sin marca" />
      </Campo>

      <p className={estilos.seccion}>Cómo se vende</p>
      <Interruptor
        etiqueta="Permite venta fraccionada"
        ayuda={presentacion ? "Una presentación se vende por unidad" : "A granel, por peso o volumen"}
        encendido={f.fraccionado && !presentacion}
        deshabilitado={presentacion}
        onCambio={(v) => cambiar("fraccionado", v)}
      />

      {f.fraccionado && !presentacion ? (
        <div className={estilos.filaCampos}>
          <Campo etiqueta="Unidad de medida" error={errores.unidad_medida}>
            <Selector
              valor={f.unidad_medida}
              onCambio={(v) => cambiar("unidad_medida", v)}
              opciones={UNIDADES_FRACCIONADAS}
              error={errores.unidad_medida}
            />
          </Campo>
          <Campo etiqueta={`Stock mínimo (${f.unidad_medida})`} error={errores.stock_minimo}>
            <Entrada valor={f.stock_minimo} onCambio={(v) => cambiar("stock_minimo", v)} type="number" min="0" step="0.001" />
          </Campo>
        </div>
      ) : (
        <>
          <Campo
            etiqueta="Es presentación de"
            error={errores.producto_base}
            ayuda="Ej. la bolsa de 500 g que se arma del saco a granel"
          >
            <Selector
              valor={f.producto_base}
              onCambio={(v) => cambiar("producto_base", v)}
              opciones={opciones.bases.filter((b) => b.id !== detalle?.id)}
              vacio="No, es un producto propio"
            />
          </Campo>
          <div className={estilos.filaCampos}>
            <Campo
              etiqueta={presentacion ? "Contenido" : "Contenido (opcional)"}
              error={errores.contenido_neto || errores.unidad_contenido}
              ayuda={presentacion ? null : "Ej. lata de 397 g"}
            >
              <Entrada
                valor={f.contenido_neto}
                onCambio={(v) => cambiar("contenido_neto", v)}
                type="number"
                min="0"
                step="0.001"
                error={errores.contenido_neto}
              />
            </Campo>
            <Campo etiqueta="Unidad del contenido">
              <Selector
                valor={f.unidad_contenido}
                onCambio={(v) => cambiar("unidad_contenido", v)}
                opciones={UNIDADES_CONTENIDO}
                vacio="—"
              />
            </Campo>
          </div>
          <Campo etiqueta="Stock mínimo (unidades)" error={errores.stock_minimo}>
            <Entrada valor={f.stock_minimo} onCambio={(v) => cambiar("stock_minimo", v)} type="number" min="0" step="1" />
          </Campo>
        </>
      )}

      <p className={estilos.seccion}>Precios generales (USD)</p>
      <div className={estilos.filaCampos}>
        <Precio
          etiqueta="Precio detal"
          valor={f.precio_detal}
          onCambio={(v) => cambiar("precio_detal", v)}
          error={errores.precio_detal}
          sufijo={unidadPrecio}
        />
        <Precio
          etiqueta="Precio mayorista"
          valor={f.precio_mayorista}
          onCambio={(v) => cambiar("precio_mayorista", v)}
          error={errores.precio_mayorista}
          sufijo={unidadPrecio}
        />
      </div>
      {avisoPrecios(f) && <p className={estilos.advertencia}>⚠ {avisoPrecios(f)}</p>}
      {detalle?.historial_precios?.length > 0 && (
        <ul className={estilos.historial}>
          {detalle.historial_precios.map((p) => (
            <li key={`${p.tipo}-${p.sede}-${p.desde}`}>
              <span>
                {p.tipo}
                {p.sede ? ` · ${p.sede}` : ""} · desde {new Date(p.desde).toLocaleDateString("es-VE")}
              </span>
              <b>
                {p.moneda === "USD" ? usd(p.precio) : `Bs ${p.precio}`}
              </b>
            </li>
          ))}
        </ul>
      )}

      <p className={estilos.seccion}>Otros datos</p>
      <Campo etiqueta="Código de barras" error={errores.codigo_barras}>
        <Entrada valor={f.codigo_barras} onCambio={(v) => cambiar("codigo_barras", v)} error={errores.codigo_barras} />
      </Campo>
      <Campo etiqueta="Descripción (ficha del producto)">
        <textarea
          rows={2}
          value={f.descripcion}
          onChange={(e) => cambiar("descripcion", e.target.value)}
          className={estilos.entrada}
        />
      </Campo>

      <p className={estilos.seccion}>Sedes donde se vende</p>
      <div className={estilos.sedes}>
        {opciones.sedes.map((sede) => {
          const stock = detalle?.sedes.find((s) => s.id === sede.id)?.stock;
          return (
            <label key={sede.id} className={estilos.sede}>
              <span>
                <input
                  type="checkbox"
                  checked={f.sedes.includes(sede.id)}
                  onChange={() => editor.alternarSede(sede.id)}
                />
                {sede.nombre}
              </span>
              <span>{stock !== undefined ? `Stock: ${cantidad(stock)} ${detalle.unidad}` : ""}</span>
            </label>
          );
        })}
      </div>

      <Interruptor
        etiqueta="Producto activo"
        ayuda="Inactivo: deja de venderse sin borrar su historial"
        encendido={f.activo}
        onCambio={(v) => cambiar("activo", v)}
      />

      </fieldset>

      {detalle && (
        <div className={estilos.nota}>
          Stock total:{" "}
          <strong>
            {cantidad(detalle.sedes.reduce((s, x) => s + Number(x.stock), 0))} {detalle.unidad}
          </strong>
          . Se actualiza automáticamente con los lotes y movimientos de inventario; no se edita aquí.
          {detalle.proveedor && ` Último proveedor: ${detalle.proveedor}.`}
          {detalle.presentaciones.length > 0 && ` Presentaciones: ${detalle.presentaciones.join(", ")}.`}
        </div>
      )}
      {detalle && (
        <Link href={`/panel/inventario/lotes?producto=${detalle.id}`} className={estilos.enlaceLotes}>
          Ver lotes y vencimientos →
        </Link>
      )}

      <MensajeError>{editor.errorEditor}</MensajeError>
      {editor.aviso && <p className={estilos.aviso}>✓ {editor.aviso}</p>}

      {!soloLectura && (
        <>
          <button type="submit" disabled={editor.guardando} className={estilos.guardar}>
            {editor.guardando ? "Guardando…" : editor.esNuevo ? "Crear producto" : "Guardar cambios"}
          </button>
          {!editor.esNuevo && (
            <button type="button" onClick={editor.eliminar} className={estilos.eliminar}>
              Eliminar producto
            </button>
          )}
        </>
      )}
    </form>
  );
}
