// Controlador de "Entrar / Crear cuenta" en la tienda.

import { useRouter } from "next/navigation";
import { useState } from "react";

import { entrarTienda, registrarse } from "@/models/tiendaModel";

const VACIO = { nombre: "", email: "", telefono: "", documento: "", clave: "" };

export function useCuentaTiendaController(empresa) {
  const router = useRouter();
  const [modo, setModo] = useState("entrar");
  const [formulario, setFormulario] = useState(VACIO);
  const [errores, setErrores] = useState({});
  const [error, setError] = useState(null);
  const [enviando, setEnviando] = useState(false);

  async function enviar(evento) {
    evento.preventDefault();
    setErrores({});
    setError(null);
    setEnviando(true);
    try {
      if (modo === "entrar") await entrarTienda(empresa, formulario.email, formulario.clave);
      else await registrarse(empresa, formulario);
      router.replace(`/tienda/${empresa}`);
    } catch (e) {
      setErrores(e.campos ?? {});
      setError(e.message);
      setEnviando(false);
    }
  }

  return {
    modo,
    cambiarModo: (nuevo) => {
      setModo(nuevo);
      setErrores({});
      setError(null);
    },
    formulario,
    cambiar: (campo, valor) => setFormulario((f) => ({ ...f, [campo]: valor })),
    errores,
    error,
    enviando,
    enviar,
  };
}
