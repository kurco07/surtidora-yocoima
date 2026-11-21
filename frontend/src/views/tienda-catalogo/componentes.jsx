import { useState } from "react";

import {
  descripcion,
  opcionesDe,
  pasoDe,
  porUnidad,
  precioDesde,
  sumarPaso,
  tienePresentaciones,
} from "@/models/tiendaModel";
import { DibujoProducto, IconoBuscar, MensajeError } from "@/views/compartido/componentes";
import { bs, cantidad as formatoCantidad, usd } from "@/views/compartido/formato";

import estilos from "./tienda-catalogo.module.css";

const COLORES = [estilos.t1, estilos.t2, estilos.t3, estilos.t4, estilos.t5, estilos.t6];

// --- Sede -------------------------------------------------------------------

export function ElegirSede({ sedes, onElegir }) {
  return (
    <div className={estilos.elegirSede}>
      <p className={estilos.tituloSeccion}>¿En qué tienda vas a comprar?</p>
      <p className={estilos.ayuda}>Los precios y la disponibilidad dependen de la sede.</p>
      {sedes.map((s) => (
        <button key={s.id} onClick={() => onElegir(s.id)} className={estilos.sede}>
          <span>{s.nombre}</span>
          <small>{s.tasa ? `Tasa del día · $1 = ${bs(s.tasa.tasa)}` : "Ver catálogo"}</small>
        </button>
      ))}
      {sedes.length === 0 && <p className={estilos.ayuda}>Esta tienda todavía no tiene sedes abiertas.</p>}
    </div>
  );
}

export function BarraSede({ sede, variasSedes, cliente, tipoPrecio, onCambiar }) {
  return (
    <div className={estilos.barraSede}>
      <span>
        📍 {sede.nombre}
        {variasSedes && (
          <button onClick={onCambiar} className={estilos.enlaceChico}>
            Cambiar
          </button>
        )}
      </span>
      <span className={estilos.tipoPrecio}>
        {cliente ? `Precios ${tipoPrecio === "Mayorista" ? "de mayorista" : "detal"}` : "Precios detal"}
      </span>
    </div>
  );
}

// --- Filtros ----------------------------------------------------------------

export function Buscador({ valor, onCambio }) {
  return (
    <div className={estilos.buscador}>
      <IconoBuscar />
      <input value={valor} onChange={(e) => onCambio(e.target.value)} placeholder="Buscar insumos…" />
    </div>
  );
}

export function Categorias({ categorias, activa, onElegir }) {
  return (
    <div className={estilos.pills}>
      {[{ id: null, nombre: "Todos" }, ...categorias].map((c) => (
        <button
          key={c.id ?? "todos"}
          onClick={() => onElegir(c.id)}
          className={`${estilos.pill} ${activa === c.id ? estilos.pillActiva : ""}`}
        >
          {c.nombre}
        </button>
      ))}
    </div>
  );
}

// --- Lista de productos -----------------------------------------------------

export function ListaProductos({ productos, onAbrir }) {
  if (productos.length === 0) return <p className={estilos.vacio}>No encontramos productos con ese filtro.</p>;
  return (
    <div className={estilos.lista}>
      {productos.map((p, i) => (
        <Tarjeta key={p.id} producto={p} indice={i} onAbrir={onAbrir} />
      ))}
    </div>
  );
}

function Tarjeta({ producto, indice, onAbrir }) {
  const conOpciones = tienePresentaciones(producto);
  const desde = precioDesde(producto);
  const agotado = !conOpciones && !producto.disponible;
  return (
    <article className={`${estilos.tarjeta} ${agotado ? estilos.agotado : ""}`}>
      <div className={`${estilos.miniatura} ${COLORES[indice % COLORES.length]}`}>
        <DibujoProducto indice={indice} />
      </div>
      <div className={estilos.cuerpo}>
        <p className={estilos.nombre}>{producto.nombre}</p>
        <p className={estilos.descripcion}>{descripcion(producto) || producto.subcategoria}</p>
        <div className={estilos.filaPrecio}>
          <span className={estilos.precio}>
            {conOpciones ? `Desde ${usd(desde)}` : `${usd(producto.precio)}${porUnidad(producto)}`}
          </span>
          {agotado ? (
            <span className={estilos.sinStock}>Agotado</span>
          ) : (
            <button
              onClick={() => onAbrir(producto)}
              className={conOpciones ? estilos.botonContorno : estilos.boton}
            >
              {conOpciones ? "Elegir presentación" : "Agregar"}
            </button>
          )}
        </div>
      </div>
    </article>
  );
}

// --- Hoja "Elegir presentación" ---------------------------------------------

export function HojaProducto({ producto, tasa, onCerrar, onAgregar, agregando, error, conCuenta }) {
  const opciones = opcionesDe(producto);
  const [elegida, setElegida] = useState(opciones.find((o) => o.disponible)?.id ?? opciones[0]?.id);
  const opcion = opciones.find((o) => o.id === elegida);
  const paso = opcion ? pasoDe(opcion) : 1;
  const [cantidad, setCantidad] = useState(1);
  const total = opcion ? Number(opcion.precio) * cantidad : 0;
  const unidad = opcion?.tipo_venta === "fraccionado" ? ` ${opcion.unidad}` : "";

  function elegir(id) {
    setElegida(id);
    setCantidad(1);
  }

  return (
    <div className={estilos.fondoHoja} onClick={onCerrar}>
      <div className={estilos.hoja} role="dialog" aria-modal="true" onClick={(e) => e.stopPropagation()}>
        <div className={estilos.asa}>
          <span />
        </div>
        <div className={`${estilos.banda} ${estilos.t1}`}>
          <DibujoProducto indice={0} />
        </div>
        <div className={estilos.hojaCuerpo}>
          <div className={estilos.hojaArriba}>
            <div>
              <p className={estilos.hojaNombre}>{producto.nombre}</p>
              <p className={estilos.descripcion}>{descripcion(producto) || producto.subcategoria}</p>
            </div>
            <button onClick={onCerrar} className={estilos.cerrar} aria-label="Cerrar">
              ✕
            </button>
          </div>

          {opciones.length > 1 && (
            <>
              <p className={estilos.grupo}>Elige tu presentación</p>
              <div className={estilos.chips}>
                {opciones.map((o) => (
                  <button
                    key={o.id}
                    disabled={!o.disponible}
                    onClick={() => elegir(o.id)}
                    className={`${estilos.chip} ${o.id === elegida ? estilos.chipElegido : ""}`}
                  >
                    <span className={estilos.peso}>{o.aGranel ? "A granel" : (o.contenido ?? o.nombre)}</span>
                    <span className={estilos.precioChip}>
                      {o.disponible ? `${usd(o.precio)}${o.aGranel ? porUnidad(o) : ""}` : "Agotado"}
                    </span>
                  </button>
                ))}
              </div>
            </>
          )}

          {opcion?.aGranel && (
            <p className={estilos.nota}>
              A granel pides la cantidad exacta ({opcion.unidad}), de {formatoCantidad(paso)} en{" "}
              {formatoCantidad(paso)}. Sale del lote más próximo a vencer.
            </p>
          )}

          {opcion && (
            <div className={estilos.filaCantidad}>
              <p className={estilos.grupo}>Cantidad</p>
              <div className={estilos.selectorCantidad}>
                <button onClick={() => setCantidad((c) => sumarPaso(c, paso, -1))} aria-label="Menos">
                  −
                </button>
                <span>
                  {formatoCantidad(cantidad)}
                  {unidad}
                </span>
                <button onClick={() => setCantidad((c) => sumarPaso(c, paso, 1))} aria-label="Más">
                  +
                </button>
              </div>
            </div>
          )}

          {opcion && tasa && (
            <p className={estilos.enBolivares}>≈ {bs(total * Number(tasa.tasa))} a la tasa del día</p>
          )}

          <MensajeError>{error}</MensajeError>
          <div className={estilos.acciones}>
            <button onClick={onCerrar} className={estilos.botonSecundario}>
              Cancelar
            </button>
            <button
              disabled={!opcion?.disponible || agregando}
              onClick={() => onAgregar(opcion, cantidad)}
              className={estilos.botonPrincipal}
            >
              {!conCuenta ? "Entra para comprar" : agregando ? "Agregando…" : `Agregar al carrito — ${usd(total)}`}
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}
