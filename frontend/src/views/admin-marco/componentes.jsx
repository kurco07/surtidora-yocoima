import Image from "next/image";
import Link from "next/link";

import estilos from "./admin-marco.module.css";

function Icono({ children }) {
  return (
    <svg viewBox="0 0 24 24" width={17} height={17} fill="none" stroke="currentColor" strokeWidth={1.8}>
      {children}
    </svg>
  );
}

// Secciones del panel (maqueta). `lista: false` = todavía no construida;
// `soloAdministrador` = no se muestra al gerente de sede.
const SECCIONES = [
  {
    ruta: "/panel",
    nombre: "Panel",
    lista: true,
    icono: (
      <>
        <rect x="3" y="3" width="7" height="7" rx="1.5" />
        <rect x="14" y="3" width="7" height="7" rx="1.5" />
        <rect x="3" y="14" width="7" height="7" rx="1.5" />
        <rect x="14" y="14" width="7" height="7" rx="1.5" />
      </>
    ),
  },
  {
    ruta: "/panel/pedidos",
    nombre: "Pedidos",
    lista: true,
    // El encargado de despacho solo ve esta sección.
    deDespacho: true,
    icono: (
      <>
        <path d="M6 3h12v18l-3-2-3 2-3-2-3 2V3z" />
        <path d="M9 8h6M9 12h6" />
      </>
    ),
  },
  {
    ruta: "/panel/inventario",
    nombre: "Inventario",
    lista: true,
    icono: (
      <>
        <path d="M3 8l9-5 9 5-9 5-9-5z" />
        <path d="M3 8v8l9 5 9-5V8" />
        <path d="M12 13v8" />
      </>
    ),
  },
  {
    ruta: "/panel/cierres",
    nombre: "Cierres de caja",
    lista: true,
    icono: (
      <>
        <rect x="3" y="10" width="18" height="10" rx="2" />
        <path d="M7 10V5h10v5M7 15h2M11 15h2M15 15h2" />
      </>
    ),
  },
  {
    ruta: "/panel/personal",
    nombre: "Personal",
    lista: true,
    // Solo el administrador gestiona el personal (decisión del dueño).
    soloAdministrador: true,
    icono: (
      <>
        <circle cx="9" cy="8" r="3" />
        <path d="M3 20c0-3.3 2.7-6 6-6s6 2.7 6 6" />
        <circle cx="18" cy="9" r="2.3" />
        <path d="M15.5 14.2c2 .6 3.5 2.5 3.5 5.8" />
      </>
    ),
  },
  {
    ruta: "/panel/reportes",
    nombre: "Reportes",
    lista: true,
    icono: <path d="M4 20V11M10 20V5M16 20v-6M22 20H2" />,
  },
  {
    ruta: "/panel/configuracion",
    nombre: "Configuración",
    lista: true,
    icono: (
      <>
        <circle cx="12" cy="12" r="3" />
        <path d="M12 2v3M12 19v3M4.2 4.2l2.1 2.1M17.7 17.7l2.1 2.1M2 12h3M19 12h3M4.2 19.8l2.1-2.1M17.7 6.3l2.1-2.1" />
      </>
    ),
  },
];

// Secciones que ve cada usuario: el encargado de despacho solo Pedidos; el
// gerente no ve las que son solo del administrador.
function seccionesDe(usuario) {
  if (!usuario.puede_usar_panel) return SECCIONES.filter((s) => s.deDespacho);
  return SECCIONES.filter((s) => !s.soloAdministrador || usuario.puede_gestionar_personal);
}

export function BarraLateral({ usuario, estaActiva, pendientes, onSalir }) {
  return (
    <aside className={estilos.lateral}>
      <div className={estilos.marca}>
        <Image src="/logo.png" alt="Surtidora Yocoima" width={34} height={34} />
        <div className={estilos.marcaTexto}>
          Surtidora
          <br />
          <span>Yocoima</span>
        </div>
      </div>

      <nav className={estilos.menu}>
        {seccionesDe(usuario).map((s) =>
          s.lista ? (
            <Link
              key={s.ruta}
              href={s.ruta}
              className={`${estilos.enlace} ${estaActiva(s.ruta) ? estilos.activo : ""}`}
            >
              <Icono>{s.icono}</Icono>
              {s.nombre}
              {s.deDespacho && pendientes > 0 && (
                <span className={estilos.aviso} title="Pedidos online por aprobar">
                  {pendientes}
                </span>
              )}
            </Link>
          ) : (
            <span key={s.ruta} className={`${estilos.enlace} ${estilos.deshabilitado}`} title="Todavía no está hecha">
              <Icono>{s.icono}</Icono>
              {s.nombre}
              <span className={estilos.pronto}>Pronto</span>
            </span>
          ),
        )}

        {usuario.puede_usar_pos && <p className={estilos.separador}>Tienda</p>}
        {usuario.puede_usar_pos && (
        <Link href="/pos" className={estilos.enlace}>
          <Icono>
            <rect x="3" y="4" width="18" height="12" rx="2" />
            <path d="M8 20h8M12 16v4" />
          </Icono>
          Punto de venta
        </Link>
        )}
      </nav>

      <div className={estilos.usuario}>
        <div className={estilos.avatar}>{usuario.nombre[0]}</div>
        <div>
          <div className={estilos.usuarioNombre}>{usuario.nombre}</div>
          <div className={estilos.usuarioRol}>{usuario.rol}</div>
        </div>
        <button onClick={onSalir} className={estilos.salir}>
          Salir
        </button>
      </div>
    </aside>
  );
}
