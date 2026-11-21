import Link from "next/link";
import { useEffect } from "react";

import estilos from "./compartido.module.css";

// Ventana sobre la pantalla (como el cobro en la maqueta). Se cierra con
// Escape o tocando fuera; sin `onCerrar` no se puede cerrar.
export function Modal({ titulo, antetitulo, onCerrar, anchoMaximo, children }) {
  useEffect(() => {
    const alPresionar = (e) => e.key === "Escape" && onCerrar?.();
    window.addEventListener("keydown", alPresionar);
    return () => window.removeEventListener("keydown", alPresionar);
  }, [onCerrar]);

  return (
    <div className={estilos.fondo}>
      <div className={estilos.oscurecer} onClick={onCerrar} />
      <div role="dialog" aria-modal="true" className={estilos.modal} style={{ maxWidth: anchoMaximo }}>
        <div className={estilos.cabecera}>
          <div>
            {antetitulo && <p className={estilos.antetitulo}>{antetitulo}</p>}
            <h2 className={estilos.titulo}>{titulo}</h2>
          </div>
          {onCerrar && (
            <button onClick={onCerrar} aria-label="Cerrar" className={estilos.cerrar}>
              ✕
            </button>
          )}
        </div>
        {children}
      </div>
    </div>
  );
}

export function MensajeError({ children }) {
  if (!children) return null;
  return (
    <p role="alert" className={estilos.error}>
      {children}
    </p>
  );
}

// Cuando la cuenta no puede usar una pantalla (rol sin acceso o cuenta de plataforma).
export function SinAcceso({ titulo = "No puedes usar el punto de venta", mensaje, onSalir }) {
  return (
    <main className={estilos.sinAcceso}>
      <div className={estilos.sinAccesoCaja}>
        <p className={estilos.sinAccesoTitulo}>{titulo}</p>
        <p className={estilos.sinAccesoTexto}>{mensaje}</p>
        <button onClick={onSalir} className={estilos.sinAccesoBoton}>
          Entrar con otra cuenta
        </button>
      </div>
    </main>
  );
}

// --- Íconos SVG de las maquetas ------------------------------------------

function Svg({ children, className, grosor = 1.6, tamano = 20 }) {
  return (
    <svg
      viewBox="0 0 24 24"
      width={tamano}
      height={tamano}
      fill="none"
      stroke="currentColor"
      strokeWidth={grosor}
      className={className}
    >
      {children}
    </svg>
  );
}

// Dibujos de las tarjetas de producto, uno por categoría (se reparten en orden).
const DIBUJOS_PRODUCTO = [
  <g key="bolsa">
    <path d="M4 4h16v4H4z" />
    <path d="M6 8v11a1 1 0 001 1h10a1 1 0 001-1V8" />
  </g>,
  <g key="frasco">
    <circle cx="12" cy="12" r="3.5" />
    <circle cx="12" cy="12" r="9" />
  </g>,
  <g key="saco">
    <path d="M6 8l1 12h10l1-12M5 8h14M9 8V5a3 3 0 016 0v3" />
  </g>,
  <g key="molde">
    <rect x="4" y="4" width="16" height="16" rx="3" />
    <path d="M4 14l4-4 4 4 4-6 4 6" />
  </g>,
  <g key="gota">
    <path d="M12 3c2 3 5 5.5 5 9a5 5 0 01-10 0c0-3.5 3-6 5-9z" />
  </g>,
  <g key="caja">
    <path d="M4 14a8 6 0 0116 0M4 14v3a1 1 0 001 1h14a1 1 0 001-1v-3" />
  </g>,
];

export function DibujoProducto({ indice }) {
  return (
    <Svg grosor={1.4} tamano={36}>
      {DIBUJOS_PRODUCTO[indice % DIBUJOS_PRODUCTO.length]}
    </Svg>
  );
}

export const ICONOS_PAGO = {
  efectivo: (
    <Svg tamano={18}>
      <rect x="3" y="6" width="18" height="12" rx="2" />
      <path d="M3 10h18" />
    </Svg>
  ),
  pago_movil: (
    <Svg tamano={18}>
      <rect x="7" y="2" width="10" height="20" rx="2" />
      <path d="M11 18h2" />
    </Svg>
  ),
  transferencia: (
    <Svg tamano={18}>
      <path d="M4 12a8 8 0 0116 0M4 12a8 8 0 0016 0M4 12h16" />
    </Svg>
  ),
  zelle: (
    <Svg tamano={18}>
      <circle cx="12" cy="12" r="9" />
      <path d="M9 9l6 6M15 9l-6 6" />
    </Svg>
  ),
  tarjeta: (
    <Svg tamano={18}>
      <rect x="2" y="5" width="20" height="14" rx="3" />
      <path d="M2 10h20" />
    </Svg>
  ),
};

export function IconoBolsa() {
  return (
    <Svg grosor={1.8} tamano={16}>
      <path d="M6 2l1.5 20h9L18 2M4 7h16" />
    </Svg>
  );
}

export function IconoBuscar() {
  return (
    <Svg grosor={1.8} tamano={16}>
      <circle cx="11" cy="11" r="7" />
      <path d="M20 20l-3.5-3.5" />
    </Svg>
  );
}

// Pestañas de la sección Inventario (maquetas del panel). `ruta: null` = todavía no hecha.
const PESTANAS_INVENTARIO = [
  { id: "catalogo", nombre: "Catálogo", ruta: "/panel/inventario" },
  { id: "lotes", nombre: "Lotes y vencimientos", ruta: "/panel/inventario/lotes" },
  { id: "movimientos", nombre: "Movimientos", ruta: "/panel/inventario/movimientos" },
  { id: "proveedores", nombre: "Proveedores", ruta: "/panel/inventario/proveedores" },
  { id: "compras", nombre: "Compras", ruta: "/panel/inventario/compras" },
];

export function PestanasInventario({ activa }) {
  return (
    <div className={estilos.pestanas}>
      {PESTANAS_INVENTARIO.map((p) =>
        p.ruta ? (
          <Link
            key={p.id}
            href={p.ruta}
            className={`${estilos.pestana} ${p.id === activa ? estilos.pestanaActiva : ""}`}
          >
            {p.nombre}
          </Link>
        ) : (
          <span key={p.id} className={`${estilos.pestana} ${estilos.pestanaPronto}`} title="Todavía no está hecha">
            {p.nombre}
            <small>pronto</small>
          </span>
        ),
      )}
    </div>
  );
}
