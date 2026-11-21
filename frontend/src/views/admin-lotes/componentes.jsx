import Link from "next/link";

import { nivel, presentacionesPara, sePuedeFraccionar, vistaPrevia } from "@/models/lotesModel";
import { MensajeError, Modal } from "@/views/compartido/componentes";
import { cantidad, usd } from "@/views/compartido/formato";

import estilos from "./admin-lotes.module.css";

const ESTADOS = {
  activo: { texto: "Activo", clase: estilos.chipOk },
  por_vencer: { texto: "Por vencer", clase: estilos.chipAlerta },
  vencido: { texto: "Vencido", clase: estilos.chipVencido },
  agotado: { texto: "Agotado", clase: estilos.chipAgotado },
};

const MOTIVOS = {
  vencido: "Tiene lotes vencidos",
  por_vencer: "Tiene lotes por vencer",
  bajo_stock: "Bajo stock",
};

const UNIDADES = { kg: "Kilogramos", g: "Gramos", l: "Litros", ml: "Mililitros", uds: "Unidades" };

function iniciales(nombre) {
  return nombre
    .replace(/[^\p{L}\s]/gu, "")
    .trim()
    .slice(0, 2)
    .toUpperCase();
}

// "25 sep" para una fecha "AAAA-MM-DD".
function diaMes(iso) {
  const [anio, mes, dia] = iso.split("-").map(Number);
  return new Date(anio, mes - 1, dia).toLocaleDateString("es-VE", { day: "numeric", month: "short" }).replace(".", "");
}

// Costo con 2 decimales, o hasta 4 si es muy chico (ej. por gramo).
function costo(valor) {
  const numero = Number(valor);
  if (numero > 0 && numero < 0.01) return `$${numero.toLocaleString("en-US", { maximumFractionDigits: 4 })}`;
  return usd(numero);
}

function cuandoVence(lote) {
  if (lote.dias === null) return "Sin vencimiento";
  if (lote.dias < 0) return `Venció hace ${-lote.dias} d`;
  if (lote.dias === 0) return "Vence hoy";
  return `En ${lote.dias} días`;
}

// --- Cabecera de la página --------------------------------------------------

export function Encabezado({ lotes }) {
  return (
    <div className={estilos.encabezado}>
      <div>
        <p className={estilos.antetitulo}>Administración · Inventario</p>
        <h1 className={estilos.titulo}>Lotes y vencimientos</h1>
      </div>
      <div className={estilos.acciones}>
        <Buscador lotes={lotes} />
        <FiltroSede lotes={lotes} />
      </div>
    </div>
  );
}

function Buscador({ lotes }) {
  return (
    <div className={estilos.buscador}>
      <input
        value={lotes.texto}
        onChange={(e) => lotes.setTexto(e.target.value)}
        placeholder="Buscar producto…"
        className={estilos.buscar}
      />
      {lotes.resultados.length > 0 && (
        <ul className={estilos.resultados}>
          {lotes.resultados.map((p) => (
            <li key={p.id}>
              <button type="button" onClick={() => lotes.elegirProducto(p.id)}>
                {p.nombre}
                <small>{p.unidad}</small>
              </button>
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

function FiltroSede({ lotes }) {
  if (!lotes.variasSedes) {
    return lotes.datos?.sedes[0] ? <span className={estilos.chipSede}>{lotes.datos.sedes[0].nombre}</span> : null;
  }
  return (
    <select
      value={lotes.sede ?? ""}
      onChange={(e) => lotes.elegirSede(e.target.value || null)}
      className={estilos.selectorSede}
      aria-label="Sede"
    >
      <option value="">Todas las sedes</option>
      {lotes.datos.sedes.map((s) => (
        <option key={s.id} value={s.id}>
          {s.nombre}
        </option>
      ))}
    </select>
  );
}

// --- Selector de producto (.switcher) ---------------------------------------

export function Selector({ sugeridos, producto, onElegir }) {
  const enLista = !producto || sugeridos.some((s) => s.id === producto.id);
  return (
    <div className={estilos.selector}>
      <button
        type="button"
        onClick={() => onElegir(null)}
        className={`${estilos.pastilla} ${!producto ? estilos.pastillaActual : ""}`}
      >
        Todos los productos
      </button>
      {!enLista && (
        <button type="button" className={`${estilos.pastilla} ${estilos.pastillaActual}`}>
          {producto.nombre}
        </button>
      )}
      {sugeridos.map((s) => (
        <button
          key={s.id}
          type="button"
          onClick={() => onElegir(s.id)}
          title={MOTIVOS[s.motivo]}
          className={`${estilos.pastilla} ${producto?.id === s.id ? estilos.pastillaActual : ""}`}
        >
          <span className={`${estilos.punto} ${s.motivo === "bajo_stock" ? estilos.puntoStock : ""}`} />
          {s.nombre}
        </button>
      ))}
    </div>
  );
}

// --- Producto elegido -------------------------------------------------------

export function CabeceraProducto({ producto }) {
  const unidad = producto.unidad === "uds" ? "ud" : producto.unidad;
  return (
    <div className={estilos.cabeceraProducto}>
      <div className={estilos.productoInfo}>
        <div className={estilos.insigniaGrande}>{iniciales(producto.nombre)}</div>
        <div>
          <div className={estilos.etiquetaChica}>Producto</div>
          <div className={estilos.productoNombre}>{producto.nombre}</div>
        </div>
      </div>
      <div className={estilos.productoDatos}>
        <span>{producto.categoria}</span>
        {producto.precio && (
          <>
            <span className={estilos.separador}>·</span>
            <span>
              {usd(producto.precio)} / {unidad}
            </span>
          </>
        )}
        {producto.proveedor && (
          <>
            <span className={estilos.separador}>·</span>
            <span>{producto.proveedor}</span>
          </>
        )}
        <Link href={`/panel/inventario?producto=${producto.id}`} className={estilos.enlace}>
          Ver en el catálogo →
        </Link>
      </div>
    </div>
  );
}

export function Estadisticas({ datos }) {
  const { producto } = datos;
  const tarjetas = producto
    ? [
        {
          valor: `${cantidad(producto.estadisticas.stock)} ${producto.unidad}`,
          etiqueta: "Stock total (lotes activos)",
        },
        { valor: producto.estadisticas.activos, etiqueta: "Lotes activos" },
        {
          valor: producto.estadisticas.por_vencer + producto.estadisticas.vencidos,
          etiqueta: producto.estadisticas.vencidos ? "Lotes por vencer o vencidos" : "Lotes por vencer",
          alerta: true,
        },
      ]
    : [
        { valor: datos.estadisticas.activos, etiqueta: "Lotes activos" },
        { valor: datos.estadisticas.por_vencer, etiqueta: `Por vencer (${datos.dias_alerta} días)`, alerta: true },
        { valor: datos.estadisticas.vencidos, etiqueta: "Vencidos con stock", alerta: true },
      ];
  return (
    <div className={estilos.estadisticas}>
      {tarjetas.map((t) => (
        <div key={t.etiqueta} className={estilos.estadistica}>
          <div className={`${estilos.valor} ${t.alerta && Number(t.valor) > 0 ? estilos.valorAlerta : ""}`}>
            {t.valor}
          </div>
          <div className={estilos.etiqueta}>{t.etiqueta}</div>
        </div>
      ))}
    </div>
  );
}

// --- Tabla de lotes ---------------------------------------------------------

export function TablaLotes({ lotes, producto, variasSedes, onElegirProducto, onFraccionar }) {
  const conProducto = Boolean(producto);
  return (
    <div className={estilos.tabla}>
      <div className={estilos.tablaScroll}>
        <div className={estilos.cabecera}>
          <span>Lote</span>
          <span className={estilos.centro}>Vencimiento</span>
          <span className={estilos.centro}>Cantidad</span>
          <span className={estilos.centro}>Costo unit.</span>
          <span>Proveedor</span>
          <span>Estado</span>
        </div>
        {lotes.length === 0 && <p className={estilos.vacio}>No hay lotes para mostrar.</p>}
        {lotes.map((lote) => (
          <FilaLote
            key={lote.id}
            lote={lote}
            conProducto={conProducto}
            variasSedes={variasSedes}
            onElegirProducto={onElegirProducto}
            onFraccionar={producto && sePuedeFraccionar(producto, lote) ? () => onFraccionar(lote) : null}
          />
        ))}
      </div>
      <div className={estilos.pie}>
        {conProducto
          ? "Ordenado por vencimiento (FEFO) · los agotados se muestran al final como historial"
          : "Lotes con stock de todos los productos, ordenados por vencimiento (FEFO)"}
      </div>
    </div>
  );
}

function FilaLote({ lote, conProducto, variasSedes, onElegirProducto, onFraccionar }) {
  const estado = ESTADOS[lote.estado];
  const alerta = lote.estado === "por_vencer" || lote.estado === "vencido";
  const clases = [estilos.fila, lote.fefo && estilos.filaFefo, lote.estado === "agotado" && estilos.filaAgotada]
    .filter(Boolean)
    .join(" ");
  return (
    <div className={clases}>
      <div className={estilos.lote}>
        <div className={estilos.codigo}>
          {lote.numero}
          {lote.fefo && <span className={estilos.etiquetaFefo}>Usar primero</span>}
        </div>
        {!conProducto && (
          <button type="button" className={estilos.productoEnlace} onClick={() => onElegirProducto(lote.producto_id)}>
            {lote.producto}
          </button>
        )}
        <div className={estilos.subtexto}>
          Ingreso: {diaMes(lote.fecha_ingreso)}
          {variasSedes && ` · ${lote.sede}`}
        </div>
        {onFraccionar && (
          <button type="button" onClick={onFraccionar} className={estilos.fraccionar}>
            ✂ Fraccionar
          </button>
        )}
      </div>
      <div className={`${estilos.centro} ${alerta ? estilos.vencePronto : ""}`}>
        {lote.fecha_vencimiento ? diaMes(lote.fecha_vencimiento) : "—"}
        {lote.estado !== "agotado" && <div className={estilos.subtexto}>{cuandoVence(lote)}</div>}
      </div>
      <div className={estilos.centro}>
        {cantidad(lote.cantidad_actual)} / {cantidad(lote.cantidad_inicial)} {lote.unidad}
        <div className={estilos.barra}>
          <span style={{ width: `${nivel(lote) * 100}%` }} />
        </div>
      </div>
      <span className={estilos.centro}>{costo(lote.costo_unitario)}</span>
      <span className={estilos.proveedor}>{lote.proveedor ?? "—"}</span>
      <span className={`${estilos.chip} ${estado.clase}`}>{estado.texto}</span>
    </div>
  );
}

// --- Registrar nuevo lote (panel lateral) -----------------------------------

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

function Entrada({ campo, lotes, ...resto }) {
  return (
    <input
      value={lotes.formulario[campo] ?? ""}
      onChange={(e) => lotes.cambiar(campo, e.target.value)}
      className={`${estilos.entrada} ${lotes.errores[campo] ? estilos.entradaError : ""}`}
      {...resto}
    />
  );
}

export function SinProducto() {
  return (
    <div className={estilos.panel}>
      <p className={estilos.panelTitulo}>Registrar nuevo lote</p>
      <p className={estilos.vacioPanel}>
        Elige un producto arriba (o búscalo por nombre) para ver sus lotes y registrar la mercancía que llegó.
      </p>
    </div>
  );
}

export function FormularioLote({ lotes }) {
  const { datos, formulario, errores } = lotes;
  const { producto } = datos;
  const unidad = producto.unidad === "uds" ? "ud" : producto.unidad;

  if (!producto.activo) {
    return (
      <div className={estilos.panel}>
        <p className={estilos.panelTitulo}>Registrar nuevo lote</p>
        <p className={estilos.advertencia}>El producto está inactivo. Actívalo en el catálogo para recibir mercancía.</p>
      </div>
    );
  }
  if (lotes.sedesParaRecibir.length === 0) {
    return (
      <div className={estilos.panel}>
        <p className={estilos.panelTitulo}>Registrar nuevo lote</p>
        <p className={estilos.advertencia}>
          Este producto no está habilitado en tus sedes. El administrador debe habilitarlo en el catálogo.
        </p>
      </div>
    );
  }

  return (
    <form className={estilos.panel} onSubmit={lotes.registrar}>
      <p className={estilos.panelTitulo}>Registrar nuevo lote</p>
      <p className={estilos.panelSub}>Entrada de inventario · {producto.nombre}</p>

      {lotes.sedesParaRecibir.length > 1 ? (
        <Campo etiqueta="Sede que recibe" error={errores.sede}>
          <select
            value={formulario.sede}
            onChange={(e) => lotes.cambiar("sede", e.target.value)}
            className={estilos.entrada}
          >
            {lotes.sedesParaRecibir.map((s) => (
              <option key={s.id} value={s.id}>
                {s.nombre}
              </option>
            ))}
          </select>
        </Campo>
      ) : (
        <Campo etiqueta="Sede que recibe" error={errores.sede}>
          <div className={estilos.valorFijo}>{lotes.sedesParaRecibir[0].nombre}</div>
        </Campo>
      )}

      <div className={estilos.filaCampos}>
        <Campo etiqueta="Cantidad recibida" error={errores.cantidad}>
          <Entrada
            campo="cantidad"
            lotes={lotes}
            type="number"
            min="0"
            step={producto.tipo_venta === "fraccionado" ? "0.001" : "1"}
            required
          />
        </Campo>
        <Campo etiqueta="Unidad">
          <div className={`${estilos.valorFijo} ${estilos.valorSuave}`}>{UNIDADES[producto.unidad]}</div>
        </Campo>
      </div>

      <div className={estilos.filaCampos}>
        <Campo etiqueta="Fecha de ingreso" error={errores.fecha_ingreso}>
          <Entrada campo="fecha_ingreso" lotes={lotes} type="date" required />
        </Campo>
        <Campo etiqueta="Fecha de vencimiento" error={errores.fecha_vencimiento} ayuda="Vacía si no vence.">
          <Entrada campo="fecha_vencimiento" lotes={lotes} type="date" />
        </Campo>
      </div>

      <div className={estilos.filaCampos}>
        <Campo etiqueta={`Costo unitario (/${unidad})`} error={errores.costo_unitario}>
          <div className={`${estilos.conPrefijo} ${errores.costo_unitario ? estilos.entradaError : ""}`}>
            <span>$</span>
            <Entrada campo="costo_unitario" lotes={lotes} type="number" min="0" step="0.0001" required />
          </div>
        </Campo>
        <Campo etiqueta="Proveedor" error={errores.proveedor}>
          <select
            value={formulario.proveedor}
            onChange={(e) => lotes.cambiar("proveedor", e.target.value)}
            className={`${estilos.entrada} ${errores.proveedor ? estilos.entradaError : ""}`}
          >
            <option value="">Sin proveedor</option>
            {datos.proveedores.map((p) => (
              <option key={p.id} value={p.id}>
                {p.nombre}
              </option>
            ))}
          </select>
        </Campo>
      </div>

      <Campo
        etiqueta="Código del lote (opcional)"
        error={errores.numero_lote}
        ayuda="Si lo dejas vacío se genera uno, ej. LEV-251009-1."
      >
        <Entrada campo="numero_lote" lotes={lotes} maxLength={60} placeholder="El del empaque del proveedor" />
      </Campo>

      <div className={estilos.nota}>
        Al registrar el lote, el stock de este producto en la sede sube automáticamente y queda en cola según su
        fecha de vencimiento (FEFO): el POS vende primero lo que vence antes.
      </div>

      <MensajeError>{lotes.errorFormulario}</MensajeError>
      {lotes.aviso && <p className={estilos.aviso}>✓ {lotes.aviso}</p>}

      <button type="submit" disabled={lotes.guardando} className={estilos.guardar}>
        {lotes.guardando ? "Registrando…" : "Registrar entrada de lote"}
      </button>
    </form>
  );
}

// --- Fraccionar un lote (HU10) ----------------------------------------------

export function ModalFraccion({ lotes }) {
  const { fraccion, datos } = lotes;
  const { producto } = datos;
  const { lote, formulario, errores } = fraccion;
  const opciones = presentacionesPara(producto, lote);
  const previa = vistaPrevia(producto, lote, formulario);
  const unidad = lote.unidad;

  return (
    <Modal antetitulo="Reempaque" titulo={`Fraccionar lote ${lote.numero}`} onCerrar={lotes.cerrarFraccion} anchoMaximo={520}>
      <form onSubmit={lotes.fraccionar}>
        <p className={estilos.panelSub}>
          {producto.nombre} · {lote.sede} · quedan {cantidad(lote.cantidad_actual)} {unidad}
        </p>

        <Campo etiqueta="Presentación" error={errores.presentacion}>
          <select
            value={formulario.presentacion}
            onChange={(e) => lotes.cambiarFraccion("presentacion", e.target.value)}
            className={estilos.entrada}
          >
            {opciones.map((p) => (
              <option key={p.id} value={p.id}>
                {p.nombre} ({p.contenido})
              </option>
            ))}
          </select>
        </Campo>

        <div className={estilos.filaCampos}>
          <Campo etiqueta="Unidades armadas" error={errores.unidades}>
            <input
              type="number"
              min="1"
              step="1"
              value={formulario.unidades}
              onChange={(e) => lotes.cambiarFraccion("unidades", e.target.value)}
              className={`${estilos.entrada} ${errores.unidades ? estilos.entradaError : ""}`}
              required
            />
          </Campo>
          <Campo
            etiqueta={`Se descuentan (${unidad})`}
            error={errores.cantidad_consumida}
            ayuda="Cámbialo solo si hubo pérdida al reempacar."
          >
            <input
              type="number"
              min="0"
              step="0.001"
              value={formulario.cantidad_consumida}
              placeholder={previa ? String(previa.teorico) : "Se calcula"}
              onChange={(e) => lotes.cambiarFraccion("cantidad_consumida", e.target.value)}
              className={`${estilos.entrada} ${errores.cantidad_consumida ? estilos.entradaError : ""}`}
            />
          </Campo>
        </div>

        {previa && (
          <div className={previa.alcanza ? estilos.nota : estilos.advertencia}>
            {previa.alcanza ? (
              <>
                Se descuentan <b>{cantidad(previa.consumido)} {unidad}</b> del saco (quedan {cantidad(previa.queda)}{" "}
                {unidad}) y se crea el lote <b>{lote.numero}</b> con <b>{formulario.unidades} uds</b>
                {lote.fecha_vencimiento ? `, que vence el ${diaMes(lote.fecha_vencimiento)}` : ""}. Costo por unidad:{" "}
                <b>{costo(previa.costoUnidad)}</b>.
              </>
            ) : (
              <>
                No alcanza: esas unidades necesitan {cantidad(previa.consumido)} {unidad} y el lote tiene{" "}
                {cantidad(lote.cantidad_actual)} {unidad}.
              </>
            )}
          </div>
        )}

        <MensajeError>{fraccion.error}</MensajeError>
        <button type="submit" disabled={fraccion.guardando || !previa?.alcanza} className={estilos.guardar}>
          {fraccion.guardando ? "Fraccionando…" : "Fraccionar"}
        </button>
      </form>
    </Modal>
  );
}
