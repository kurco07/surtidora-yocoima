import { resumenPedidos } from "@/models/configuracionModel";
import { MensajeError } from "@/views/compartido/componentes";
import { bs } from "@/views/compartido/formato";

import estilos from "./admin-configuracion.module.css";

function Seccion({ titulo, sub, children }) {
  return (
    <section className={estilos.seccion}>
      <p className={estilos.seccionTitulo}>{titulo}</p>
      {sub && <p className={estilos.seccionSub}>{sub}</p>}
      {children}
    </section>
  );
}

function Campo({ etiqueta, error, ayuda, children, ancho }) {
  return (
    <label className={`${estilos.campo} ${ancho ? estilos.campoAncho : ""}`}>
      <span className={estilos.etiqueta}>{etiqueta}</span>
      {children}
      {error && <span className={estilos.error}>{error}</span>}
      {!error && ayuda && <span className={estilos.ayuda}>{ayuda}</span>}
    </label>
  );
}

function Texto({ c, campo, area, ...resto }) {
  const props = {
    value: c.formulario[campo] ?? "",
    onChange: (e) => c.cambiar(campo, e.target.value),
    className: `${estilos.entrada} ${c.errores[campo] ? estilos.entradaError : ""}`,
    ...resto,
  };
  return area ? <textarea rows={3} {...props} /> : <input {...props} />;
}

function Interruptor({ c, campo, titulo, detalle }) {
  const encendido = Boolean(c.formulario[campo]);
  return (
    <div className={estilos.interruptorFila}>
      <span>
        {titulo}
        {detalle && <small>{detalle}</small>}
      </span>
      <button
        type="button"
        role="switch"
        aria-checked={encendido}
        onClick={() => c.cambiar(campo, !encendido)}
        className={`${estilos.interruptor} ${encendido ? estilos.interruptorEncendido : ""}`}
      />
    </div>
  );
}

// --- Secciones del administrador --------------------------------------------

export function DatosNegocio({ c }) {
  return (
    <Seccion titulo="Datos del negocio" sub="Aparecen en la tienda online y, más adelante, en los recibos">
      <div className={estilos.rejilla}>
        <Campo etiqueta="Nombre del negocio" error={c.errores.nombre} ancho>
          <Texto c={c} campo="nombre" maxLength={150} required />
        </Campo>
        <Campo etiqueta="RIF" error={c.errores.rif}>
          <Texto c={c} campo="rif" maxLength={20} placeholder="J-12345678-9" />
        </Campo>
        <Campo etiqueta="Teléfono" error={c.errores.telefono}>
          <Texto c={c} campo="telefono" maxLength={30} placeholder="0286-555-0100" />
        </Campo>
        <Campo etiqueta="Dirección" error={c.errores.direccion} ancho>
          <Texto c={c} campo="direccion" placeholder="Av. Principal, Local 4, Puerto Ordaz" />
        </Campo>
        <Campo etiqueta="Horario de atención" error={c.errores.horario} ancho>
          <Texto c={c} campo="horario" maxLength={120} placeholder="Lun–Sáb, 8:00 a.m. – 6:00 p.m." />
        </Campo>
      </div>
    </Seccion>
  );
}

export function TiendaOnline({ c }) {
  return (
    <Seccion titulo="Tienda online" sub="Entrega y cómo te pagan los clientes. Un método vacío no se ofrece.">
      <p className={estilos.enlaceTienda}>
        Tu tienda:{" "}
        <a href={c.formulario.enlace} target="_blank" rel="noreferrer">
          {c.formulario.enlace}
        </a>
      </p>
      <Interruptor c={c} campo="delivery_activo" titulo="Delivery a domicilio" detalle="Apagado: solo retiro en tienda." />
      {c.formulario.delivery_activo && (
        <Campo etiqueta="Costo del delivery (USD)" error={c.errores.costo_delivery}>
          <Texto c={c} campo="costo_delivery" type="number" min="0" step="0.01" />
        </Campo>
      )}
      <Interruptor
        c={c}
        campo="efectivo_al_retirar"
        titulo="Pagar en efectivo al retirar"
        detalle="El cliente paga en la caja cuando busca su pedido."
      />
      <div className={estilos.rejilla}>
        <Campo etiqueta="Datos de pago móvil" error={c.errores.pago_movil} ayuda="Teléfono, banco, cédula o RIF y titular.">
          <Texto c={c} campo="pago_movil" area />
        </Campo>
        <Campo etiqueta="Datos de transferencia" error={c.errores.transferencia} ayuda="Banco, número de cuenta, RIF y titular.">
          <Texto c={c} campo="transferencia" area />
        </Campo>
        <Campo etiqueta="Datos de Zelle" error={c.errores.zelle} ayuda="Correo y titular de la cuenta.">
          <Texto c={c} campo="zelle" area />
        </Campo>
      </div>
    </Seccion>
  );
}

export function PedidosOnline({ c }) {
  const resumen = resumenPedidos(c.formulario);
  return (
    <Seccion titulo="Pedidos online" sub="Quién verifica los pagos y atiende los pedidos de la tienda">
      <Interruptor
        c={c}
        campo="cajero_aprueba_pedidos"
        titulo="El cajero también atiende los pedidos"
        detalle="Aprueba pagos, marca listo y entrega, desde una pestaña en el POS. Los pagos online nunca entran a su caja."
      />
      <Interruptor
        c={c}
        campo="despacho_activo"
        titulo="Área de despacho"
        detalle="Para tiendas con una persona dedicada: rol Encargado de Despacho y pasos de empaque y en camino."
      />
      {c.errores.despacho_activo && <p className={estilos.errorBloque}>{c.errores.despacho_activo}</p>}
      <div className={estilos.resumen}>
        <p>{resumen.quien}</p>
        <p>{resumen.flujo}</p>
      </div>
    </Seccion>
  );
}

// --- Tasa del día (administrador y gerente) ---------------------------------

function fecha(valor) {
  return new Date(valor).toLocaleString("es-VE", { day: "numeric", month: "short", hour: "numeric", minute: "2-digit" });
}

export function TasaDelDia({ c }) {
  const { tasas } = c.datos;
  return (
    <Seccion
      titulo="Tasa de cambio del día"
      sub="Bolívares por 1 USD en cada sede. Puede cambiar varias veces al día: cada venta guarda la tasa que regía en ese momento."
    >
      <div className={estilos.tasas}>
        {tasas.map((s) => (
          <div key={s.id} className={estilos.tasaSede}>
            <p className={estilos.tasaNombre}>{s.nombre}</p>
            {s.historial.length === 0 ? (
              <p className={estilos.ayuda}>Sin tasa registrada.</p>
            ) : (
              <>
                <p className={estilos.tasaActual}>{bs(s.historial[0].tasa)}</p>
                <p className={estilos.ayuda}>
                  {s.historial[0].fuente} · {fecha(s.historial[0].desde)}
                  {s.historial[0].usuario && ` · ${s.historial[0].usuario}`}
                </p>
                {s.historial.length > 1 && (
                  <ul className={estilos.historial}>
                    {s.historial.slice(1).map((t, i) => (
                      <li key={i}>
                        {bs(t.tasa)} · {t.fuente} · {fecha(t.desde)}
                      </li>
                    ))}
                  </ul>
                )}
              </>
            )}
          </div>
        ))}
      </div>

      <form onSubmit={c.guardarTasa} className={estilos.nuevaTasa}>
        {tasas.length > 1 && (
          <Campo etiqueta="Sede">
            <select value={c.tasa.sede} onChange={(e) => c.cambiarTasa("sede", e.target.value)} className={estilos.entrada}>
              {tasas.map((s) => (
                <option key={s.id} value={s.id}>
                  {s.nombre}
                </option>
              ))}
            </select>
          </Campo>
        )}
        <Campo etiqueta="Nueva tasa (Bs por USD)" error={c.erroresTasa.tasa}>
          <input
            type="number"
            min="0"
            step="0.0001"
            value={c.tasa.tasa}
            onChange={(e) => c.cambiarTasa("tasa", e.target.value)}
            className={estilos.entrada}
            required
          />
        </Campo>
        <Campo etiqueta="Fuente">
          <input
            value={c.tasa.fuente}
            onChange={(e) => c.cambiarTasa("fuente", e.target.value)}
            maxLength={50}
            placeholder="BCV, paralelo…"
            className={estilos.entrada}
          />
        </Campo>
        <button type="submit" className={estilos.botonSecundario}>
          Registrar tasa
        </button>
      </form>
      {c.avisoTasa && <p className={estilos.aviso}>✓ {c.avisoTasa}</p>}
      {c.erroresTasa.general && !c.erroresTasa.tasa && <MensajeError>{c.erroresTasa.general}</MensajeError>}
    </Seccion>
  );
}
