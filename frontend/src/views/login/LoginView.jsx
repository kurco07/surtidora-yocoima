"use client";

import { useLoginController } from "@/controllers/loginController";
import { MensajeError } from "@/views/compartido/componentes";

import { AccesosDemo, CampoClave, CampoCorreo, LogoMovil, PanelMarca } from "./componentes";
import estilos from "./login.module.css";

export default function LoginView() {
  const login = useLoginController();

  return (
    <main className={estilos.pantalla}>
      <PanelMarca />

      <section className={estilos.formularioZona}>
        <div className={estilos.formularioCaja}>
          <LogoMovil />

          <p className={estilos.antetitulo}>Personal de la tienda</p>
          <h2 className={estilos.titulo}>Inicia sesión</h2>
          <p className={estilos.subtitulo}>
            Entra con tu correo y contraseña para abrir la caja.
          </p>

          <form onSubmit={login.enviar} className={estilos.formulario}>
            <CampoCorreo valor={login.email} onCambio={login.setEmail} />
            <CampoClave
              valor={login.clave}
              onCambio={login.setClave}
              visible={login.verClave}
              onAlternar={login.alternarVerClave}
            />
            <MensajeError>{login.error}</MensajeError>
            <button
              type="submit"
              disabled={login.enviando}
              className={estilos.boton}
            >
              {login.enviando ? "Entrando…" : "Entrar"}
            </button>
          </form>

          <AccesosDemo accesos={login.accesosDemo} onEntrar={login.entrarComo} deshabilitado={login.enviando} />

          <p className={estilos.pie}>
            ¿Olvidaste tu contraseña? Pídele al administrador de la tienda que
            la restablezca.
          </p>
        </div>
      </section>
    </main>
  );
}
