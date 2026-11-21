// Controlador de lotes y vencimientos: filtro por sede, producto elegido
// (va en la URL, ?producto=), buscador y formulario de entrada de mercancía.

import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { useCallback, useEffect, useRef, useState } from "react";

import {
  buscarProductos,
  formularioFraccion,
  formularioLote,
  fraccionarLote,
  obtenerLotes,
  registrarLote,
  sedesParaRecibir,
} from "@/models/lotesModel";

const ESPERA_BUSQUEDA_MS = 300;

export function useLotesController() {
  const router = useRouter();
  const ruta = usePathname();
  const producto = useSearchParams().get("producto");

  const [sede, setSede] = useState(null);
  const [datos, setDatos] = useState(null);
  const [error, setError] = useState(null);
  // Para qué filtros son los datos en pantalla: si no coinciden, se está actualizando.
  const filtros = `${sede}|${producto}`;
  const [cargadoPara, setCargadoPara] = useState(null);
  // Si se cambia de producto rápido, solo cuenta la última respuesta.
  const ultimaConsulta = useRef(0);

  // Buscador de productos
  const [texto, setTexto] = useState("");
  const [resultados, setResultados] = useState([]);

  // Formulario de entrada
  const [formulario, setFormulario] = useState(null);
  const [errores, setErrores] = useState({});
  const [errorFormulario, setErrorFormulario] = useState(null);
  const [aviso, setAviso] = useState(null);
  const [guardando, setGuardando] = useState(false);

  // Fraccionamiento (modal): el lote que se está fraccionando y su formulario.
  const [fraccion, setFraccion] = useState(null);

  const cargar = useCallback(() => {
    const consulta = ++ultimaConsulta.current;
    return obtenerLotes({ sede, producto })
      .then((respuesta) => {
        if (consulta !== ultimaConsulta.current) return null;
        setDatos(respuesta);
        setError(null);
        setCargadoPara(`${sede}|${producto}`);
        return respuesta;
      })
      .catch((e) => setError(e.message));
  }, [sede, producto]);

  // Al cambiar de producto o de sede se recarga y se reinicia el formulario.
  useEffect(() => {
    cargar().then((respuesta) => {
      if (respuesta === null) return;
      setFormulario(respuesta?.producto ? formularioLote(respuesta) : null);
      setErrores({});
      setErrorFormulario(null);
    });
  }, [cargar]);

  useEffect(() => {
    const espera = setTimeout(() => {
      buscarProductos(texto)
        .then(setResultados)
        .catch(() => setResultados([]));
    }, ESPERA_BUSQUEDA_MS);
    return () => clearTimeout(espera);
  }, [texto]);

  function elegirProducto(id) {
    setTexto("");
    setResultados([]);
    setAviso(null);
    router.replace(id ? `${ruta}?producto=${id}` : ruta, { scroll: false });
  }

  async function registrar(evento) {
    evento.preventDefault();
    setErrores({});
    setErrorFormulario(null);
    setAviso(null);
    setGuardando(true);
    try {
      const lote = await registrarLote(formulario);
      setAviso(`Lote ${lote.numero} registrado: +${lote.cantidad_actual} ${lote.unidad} en ${lote.sede}.`);
      const respuesta = await cargar();
      if (respuesta?.producto) setFormulario(formularioLote(respuesta));
    } catch (e) {
      setErrores(e.campos ?? {});
      setErrorFormulario(e.message);
    } finally {
      setGuardando(false);
    }
  }

  function abrirFraccion(lote) {
    setAviso(null);
    setFraccion({ lote, formulario: formularioFraccion(datos.producto, lote), errores: {}, error: null, guardando: false });
  }

  function cambiarFraccion(campo, valor) {
    setFraccion((f) => ({ ...f, formulario: { ...f.formulario, [campo]: valor } }));
  }

  async function fraccionar(evento) {
    evento.preventDefault();
    setFraccion((f) => ({ ...f, errores: {}, error: null, guardando: true }));
    try {
      const hecho = await fraccionarLote(fraccion.lote.id, fraccion.formulario);
      setFraccion(null);
      setAviso(
        `Fraccionado: ${hecho.lote.cantidad_actual} uds de ${hecho.lote.producto} (−${hecho.consumido} ${hecho.unidad_origen} del lote ${hecho.lote.numero}).`,
      );
      await cargar();
    } catch (e) {
      setFraccion((f) => ({ ...f, errores: e.campos ?? {}, error: e.message, guardando: false }));
    }
  }

  const sedesVisibles = datos?.sedes ?? [];
  return {
    datos,
    error,
    cargando: !datos && !error,
    actualizando: Boolean(datos) && cargadoPara !== filtros,

    // Filtros
    producto,
    elegirProducto,
    sede,
    elegirSede: setSede,
    variasSedes: sedesVisibles.length > 1,
    nombreSede: sedesVisibles.find((s) => s.id === sede)?.nombre ?? null,

    // Buscador
    texto,
    setTexto,
    resultados,

    // Formulario
    formulario,
    sedesParaRecibir: sedesParaRecibir(datos),
    cambiar: (campo, valor) => setFormulario((f) => ({ ...f, [campo]: valor })),
    errores,
    errorFormulario,
    aviso,
    guardando,
    registrar,

    // Fraccionamiento
    fraccion,
    abrirFraccion,
    cerrarFraccion: () => setFraccion(null),
    cambiarFraccion,
    fraccionar,
  };
}
