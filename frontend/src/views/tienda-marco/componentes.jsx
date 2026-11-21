import Image from "next/image";
import Link from "next/link";

import { usd } from "@/views/compartido/formato";

import estilos from "./tienda-marco.module.css";

// Cabecera común de la tienda online: logo, saludo y pestañas
// (Catálogo · Mi carrito · Mis pedidos).
export function MarcoTienda({ empresa, nombre, cliente, activa, carrito, onSalir }) {
  const items = carrito?.lineas.length ?? 0;
  const pestanas = [
    { id: "catalogo", texto: "Catálogo", ruta: `/tienda/${empresa}` },
    { id: "carrito", texto: items ? `Mi carrito · ${items}` : "Mi carrito", ruta: `/tienda/${empresa}/carrito` },
  ];
  if (cliente) pestanas.push({ id: "pedidos", texto: "Mis pedidos", ruta: `/tienda/${empresa}/pedidos` });

  return (
    <>
      <header className={estilos.cabecera}>
        <Image src="/logo.png" alt="" width={36} height={36} className={estilos.logo} />
        <Link href={`/tienda/${empresa}`} className={estilos.marca}>
          {nombre}
        </Link>
        {cliente ? (
          <div className={estilos.saludo}>
            Hola, {cliente.nombre.split(" ")[0]} 👋
            <button onClick={onSalir} className={estilos.salir}>
              Salir
            </button>
          </div>
        ) : (
          <Link href={`/tienda/${empresa}/entrar`} className={estilos.entrar}>
            Entrar
          </Link>
        )}
      </header>
      <nav className={estilos.pestanas}>
        {pestanas.map((p) => (
          <Link key={p.id} href={p.ruta} className={`${estilos.pestana} ${activa === p.id ? estilos.pestanaActiva : ""}`}>
            {p.texto}
          </Link>
        ))}
      </nav>
    </>
  );
}

// Barra flotante de abajo (.cart-bar): cuántos ítems y el subtotal.
export function BarraCarrito({ empresa, carrito }) {
  if (!carrito?.lineas.length) return null;
  const n = carrito.lineas.length;
  return (
    <Link href={`/tienda/${empresa}/carrito`} className={estilos.barraCarrito}>
      <span>
        {n} {n === 1 ? "ítem" : "ítems"} en tu carrito
      </span>
      <span>Ver carrito · {usd(carrito.subtotal)}</span>
    </Link>
  );
}
