// Controlador de la búsqueda de clientes (ventana "Elegir cliente").

import { useEffect, useState } from "react";

import { buscarClientes } from "@/models/posModel";

const ESPERA_MS = 250;

export function useClienteController() {
  const [texto, setTexto] = useState("");
  const [clientes, setClientes] = useState([]);
  const [cargando, setCargando] = useState(true);

  // Busca cuando se deja de escribir; descarta respuestas de búsquedas viejas.
  useEffect(() => {
    let vigente = true;
    const espera = setTimeout(() => {
      setCargando(true);
      buscarClientes(texto)
        .then((lista) => vigente && setClientes(lista))
        .finally(() => vigente && setCargando(false));
    }, ESPERA_MS);
    return () => {
      vigente = false;
      clearTimeout(espera);
    };
  }, [texto]);

  return { texto, setTexto, clientes, cargando };
}
