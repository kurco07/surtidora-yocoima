"use client";

import Image from "next/image";
import Link from "next/link";

import { useCuentaTiendaController } from "@/controllers/cuentaTiendaController";
import { MensajeError } from "@/views/compartido/componentes";

import { Campo } from "./componentes";
import estilos from "./tienda-cuenta.module.css";

// Entrar o crear una cuenta de cliente en la tienda online (HU14).
export default function CuentaTiendaView({ empresa }) {
  const cuenta = useCuentaTiendaController(empresa);
  const registro = cuenta.modo === "registro";

  return (
    <main className={estilos.pantalla}>
      <div className={estilos.tarjeta}>
        <Image src="/logo.png" alt="" width={56} height={56} className={estilos.logo} />
        <h1 className={estilos.titulo}>{registro ? "Crea tu cuenta" : "Entra a tu cuenta"}</h1>
        <p className={estilos.subtitulo}>
          {registro
            ? "Compra desde tu casa y sigue tus pedidos."
            : "Para comprar y ver los precios que te corresponden."}
        </p>

        <div className={estilos.modos}>
          {[
            ["entrar", "Entrar"],
            ["registro", "Crear cuenta"],
          ].map(([id, texto]) => (
            <button
              key={id}
              type="button"
              onClick={() => cuenta.cambiarModo(id)}
              className={`${estilos.modo} ${cuenta.modo === id ? estilos.modoActivo : ""}`}
            >
              {texto}
            </button>
          ))}
        </div>

        <form onSubmit={cuenta.enviar} className={estilos.formulario}>
          {registro && (
            <Campo etiqueta="Nombre o negocio" campo="nombre" cuenta={cuenta} autoComplete="name" required />
          )}
          <Campo etiqueta="Correo" campo="email" cuenta={cuenta} type="email" autoComplete="email" required />
          {registro && (
            <div className={estilos.dosCampos}>
              <Campo etiqueta="Teléfono (WhatsApp)" campo="telefono" cuenta={cuenta} type="tel" autoComplete="tel" />
              <Campo etiqueta="Cédula o RIF (opcional)" campo="documento" cuenta={cuenta} placeholder="V-12345678" />
            </div>
          )}
          <Campo
            etiqueta="Contraseña"
            campo="clave"
            cuenta={cuenta}
            type="password"
            autoComplete={registro ? "new-password" : "current-password"}
            ayuda={registro ? "Al menos 8 caracteres, que no sea solo números." : null}
            required
          />

          {registro && (
            <p className={estilos.nota}>
              Las cuentas nuevas ven precios detal. Si compras al mayor, pide en la tienda que activen tu cuenta como
              mayorista.
            </p>
          )}

          <MensajeError>{cuenta.error}</MensajeError>
          <button type="submit" disabled={cuenta.enviando} className={estilos.boton}>
            {cuenta.enviando ? "Un momento…" : registro ? "Crear cuenta" : "Entrar"}
          </button>
        </form>

        <Link href={`/tienda/${empresa}`} className={estilos.volver}>
          ← Seguir viendo el catálogo
        </Link>
      </div>
    </main>
  );
}
