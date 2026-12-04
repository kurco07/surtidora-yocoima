import Image from "next/image";

import estilos from "./login.module.css";

const VENTAJAS = [
  "Cobro multimoneda",
  "Control FEFO",
  "Precios detal y mayor",
  "Varias sedes",
];

// Panel izquierdo con el logo y el lema (solo en pantallas grandes).
export function PanelMarca() {
  return (
    <section className={estilos.marca}>
      <div className={estilos.circuloCielo} />
      <div className={estilos.circuloCoral} />

      <div className={estilos.marcaTop}>
        <Image
          src="/logo.png"
          alt="Surtidora Yocoima"
          width={44}
          height={44}
          className={estilos.logoChico}
        />
        <span className={estilos.nombreMarca}>
          Surtidora <span>Yocoima</span>
        </span>
      </div>

      <div className={estilos.marcaCentro}>
        <Image
          src="/logo.png"
          alt=""
          width={260}
          height={260}
          priority
          className={estilos.logoGrande}
        />
        <h1 className={estilos.lema}>
          Todo para tu repostería,
          <br />
          <span>en un solo lugar.</span>
        </h1>
        <p className={estilos.bajada}>
          Punto de venta, inventario por lotes y precios al detal y al mayor
          para cada una de tus sedes.
        </p>
      </div>

      <div className={estilos.etiquetas}>
        {VENTAJAS.map((texto) => (
          <span key={texto} className={estilos.etiqueta}>
            {texto}
          </span>
        ))}
      </div>
    </section>
  );
}

export function LogoMovil() {
  return (
    <div className={estilos.logoMovil}>
      <Image
        src="/logo.png"
        alt="Surtidora Yocoima"
        width={96}
        height={96}
        priority
      />
    </div>
  );
}

export function CampoCorreo({ valor, onCambio }) {
  return (
    <label className={estilos.campo}>
      <span className={estilos.etiquetaCampo}>Correo</span>
      <input
        type="email"
        required
        autoComplete="username"
        value={valor}
        onChange={(e) => onCambio(e.target.value)}
        placeholder="tu@correo.com"
        className={estilos.entrada}
      />
    </label>
  );
}

export function CampoClave({ valor, onCambio, visible, onAlternar }) {
  return (
    <label className={estilos.campo}>
      <span className={estilos.etiquetaCampo}>Contraseña</span>
      <div className={estilos.claveCaja}>
        <input
          type={visible ? "text" : "password"}
          required
          autoComplete="current-password"
          value={valor}
          onChange={(e) => onCambio(e.target.value)}
          placeholder="••••••••"
          className={estilos.entrada}
        />
        <button type="button" onClick={onAlternar} className={estilos.verClave}>
          {visible ? "Ocultar" : "Ver"}
        </button>
      </div>
    </label>
  );
}

// Botón por perfil para entrar sin escribir correo y contraseña (portafolio).
export function AccesosDemo({ accesos, onEntrar, deshabilitado }) {
  if (!accesos.length) return null;
  return (
    <div className={estilos.demo}>
      <p className={estilos.demoTitulo}>Entrar como</p>
      <div className={estilos.demoBotones}>
        {accesos.map((acceso) => (
          <button
            key={acceso.email}
            type="button"
            disabled={deshabilitado}
            onClick={() => onEntrar(acceso)}
            className={estilos.demoBoton}
            title={`${acceso.email} · contraseña ${acceso.clave}`}
          >
            {acceso.rol}
          </button>
        ))}
      </div>
    </div>
  );
}
