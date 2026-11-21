// Controlador del login: estado del formulario, envío y redirección a la
// pantalla de inicio de cada rol (panel o POS).

import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { accesosDemo, entrar, rutaDeInicio, usuarioActual } from "@/models/sesionModel";
import { entrarTienda } from "@/models/tiendaModel";

const ACCESOS_DEMO = accesosDemo();

export function useLoginController() {
  const router = useRouter();
  const [email, setEmail] = useState("");
  const [clave, setClave] = useState("");
  const [verClave, setVerClave] = useState(false);
  const [error, setError] = useState(null);
  const [enviando, setEnviando] = useState(false);

  // Si ya hay sesión, directo a su pantalla.
  useEffect(() => {
    usuarioActual()
      .then((usuario) => router.replace(rutaDeInicio(usuario)))
      .catch(() => {});
  }, [router]);

  async function iniciar(correo, contrasena) {
    setError(null);
    setEnviando(true);
    try {
      const usuario = await entrar(correo, contrasena);
      router.replace(rutaDeInicio(usuario));
    } catch (e) {
      setError(e.message);
      setEnviando(false);
    }
  }

  function enviar(evento) {
    evento.preventDefault();
    iniciar(email, clave);
  }

  // Botones de prueba: entran directo como ese rol. El cliente no es
  // personal: entra a la tienda online de su empresa.
  async function entrarComo(acceso) {
    if (!acceso.tienda) {
      setEmail(acceso.email);
      setClave(acceso.clave);
      iniciar(acceso.email, acceso.clave);
      return;
    }
    setError(null);
    setEnviando(true);
    try {
      await entrarTienda(acceso.tienda, acceso.email, acceso.clave);
      router.replace(`/tienda/${acceso.tienda}`);
    } catch (e) {
      setError(e.message);
      setEnviando(false);
    }
  }

  return {
    email,
    setEmail,
    clave,
    setClave,
    verClave,
    alternarVerClave: () => setVerClave((v) => !v),
    error,
    enviando,
    enviar,
    accesosDemo: ACCESOS_DEMO,
    entrarComo,
  };
}
