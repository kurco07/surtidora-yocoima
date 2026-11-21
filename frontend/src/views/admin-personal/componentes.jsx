import { accesoDel } from "@/models/personalModel";
import { MensajeError } from "@/views/compartido/componentes";

import estilos from "./admin-personal.module.css";

// --- Encabezado, estadísticas y filtros -------------------------------------

export function Encabezado({ texto, onTexto, onNuevo }) {
  return (
    <div className={estilos.encabezado}>
      <div>
        <p className={estilos.antetitulo}>Administración · Personal</p>
        <h1 className={estilos.titulo}>Personal</h1>
      </div>
      <div className={estilos.acciones}>
        <input
          value={texto}
          onChange={(e) => onTexto(e.target.value)}
          placeholder="Buscar empleado…"
          className={estilos.buscar}
        />
        <button onClick={onNuevo} className={estilos.botonPrimario}>
          + Nuevo empleado
        </button>
      </div>
    </div>
  );
}

export function Estadisticas({ datos }) {
  const tarjetas = [
    { valor: datos.total, etiqueta: "Empleados registrados" },
    { valor: datos.activos, etiqueta: datos.activos === 1 ? "Activo" : "Activos" },
    { valor: datos.inactivos, etiqueta: datos.inactivos === 1 ? "Inactivo" : "Inactivos" },
  ];
  return (
    <div className={estilos.estadisticas}>
      {tarjetas.map((t) => (
        <div key={t.etiqueta} className={estilos.estadistica}>
          <div className={estilos.valor}>{t.valor}</div>
          <div className={estilos.etiqueta}>{t.etiqueta}</div>
        </div>
      ))}
    </div>
  );
}

export function Filtros({ filtros, activo, onElegir }) {
  return (
    <div className={estilos.pills}>
      {filtros.map((f) => (
        <button
          key={f.nombre}
          onClick={() => onElegir(f.id)}
          className={`${estilos.pill} ${activo === f.id ? estilos.pillActiva : ""}`}
        >
          {f.nombre}
        </button>
      ))}
    </div>
  );
}

// --- Tabla ------------------------------------------------------------------

export function TablaPersonal({ empleados, elegido, onElegir }) {
  return (
    <div className={estilos.tabla}>
      <div className={estilos.tablaScroll}>
        <div className={estilos.cabecera}>
          <span>Empleado</span>
          <span>Sedes</span>
          <span>Turno</span>
          <span>Teléfono</span>
          <span>Estado</span>
        </div>
        {empleados.length === 0 && <p className={estilos.vacio}>No hay empleados con este filtro.</p>}
        {empleados.map((e) => (
          <button
            key={e.id}
            type="button"
            onClick={() => onElegir(e.id)}
            className={`${estilos.fila} ${elegido === e.id ? estilos.filaElegida : ""} ${
              e.activo ? "" : estilos.filaInactiva
            }`}
          >
            <span className={estilos.empleado}>
              <span className={estilos.avatar}>{e.nombre[0]}</span>
              <span>
                <span className={estilos.nombre}>
                  {e.nombre}
                  {e.es_usted && <small className={estilos.usted}>tú</small>}
                </span>
                <span className={estilos.subtexto}>{e.rol}</span>
              </span>
            </span>
            <span className={estilos.subtexto}>{e.sedes || "—"}</span>
            <span>{e.turno ?? "—"}</span>
            <span>{e.telefono ?? "—"}</span>
            <span className={`${estilos.chip} ${e.activo ? estilos.chipOk : estilos.chipInactivo}`}>
              {e.activo ? "Activo" : "Inactivo"}
            </span>
          </button>
        ))}
      </div>
      <div className={estilos.pie}>
        {empleados.length} {empleados.length === 1 ? "empleado" : "empleados"}
      </div>
    </div>
  );
}

// --- Editor -----------------------------------------------------------------

function Campo({ etiqueta, error, ayuda, children }) {
  return (
    <label className={estilos.campo}>
      <span className={estilos.campoEtiqueta}>{etiqueta}</span>
      {children}
      {error && <span className={estilos.errorCampo}>{error}</span>}
      {!error && ayuda && <span className={estilos.ayuda}>{ayuda}</span>}
    </label>
  );
}

function Entrada({ campo, editor, ...resto }) {
  return (
    <input
      value={editor.formulario[campo] ?? ""}
      onChange={(e) => editor.cambiar(campo, e.target.value)}
      className={`${estilos.entrada} ${editor.errores[campo] ? estilos.entradaError : ""}`}
      {...resto}
    />
  );
}

function Interruptor({ encendido, onCambio, children, deshabilitado }) {
  return (
    <div className={estilos.interruptorFila}>
      <span>{children}</span>
      <button
        type="button"
        role="switch"
        aria-checked={encendido}
        disabled={deshabilitado}
        onClick={() => onCambio(!encendido)}
        className={`${estilos.interruptor} ${encendido ? estilos.interruptorEncendido : ""}`}
      />
    </div>
  );
}

export function EditorVacio() {
  return (
    <div className={estilos.editor}>
      <p className={estilos.editorVacio}>
        Elige un empleado para ver o cambiar sus datos, o crea uno nuevo con <b>+ Nuevo empleado</b>.
      </p>
    </div>
  );
}

function ClaveProvisional({ clave, nombre }) {
  return (
    <div className={estilos.clave}>
      <p>
        Clave provisional de <b>{nombre}</b>. Anótala y dásela: <b>no se vuelve a mostrar</b>.
      </p>
      <code>{clave}</code>
    </div>
  );
}

export function EditorEmpleado({ editor, opciones }) {
  const { formulario, errores, detalle } = editor;
  const esUsted = detalle?.es_usted;
  const acceso = accesoDel(formulario.rol, opciones.roles);

  return (
    <form className={estilos.editor} onSubmit={editor.guardar}>
      <div className={estilos.editorCabeza}>
        <div>
          <p className={estilos.editorTitulo}>{editor.esNuevo ? "Nuevo empleado" : "Editor de empleado"}</p>
          <p className={estilos.editorSub}>{editor.esNuevo ? "Se le genera una clave provisional" : detalle?.nombre}</p>
        </div>
        <button type="button" onClick={editor.cerrar} className={estilos.cerrar} aria-label="Cerrar">
          ✕
        </button>
      </div>

      {editor.clave && <ClaveProvisional clave={editor.clave} nombre={detalle?.nombre} />}

      <Campo etiqueta="Nombre completo" error={errores.nombre}>
        <Entrada campo="nombre" editor={editor} required maxLength={120} />
      </Campo>

      <div className={estilos.filaCampos}>
        <Campo etiqueta="Rol" error={errores.rol} ayuda={esUsted ? "No puedes cambiar tu propio rol." : null}>
          <select
            value={formulario.rol}
            onChange={(e) => editor.cambiar("rol", e.target.value)}
            disabled={esUsted}
            className={`${estilos.entrada} ${errores.rol ? estilos.entradaError : ""}`}
          >
            {opciones.roles.map((r) => (
              <option key={r.nombre} value={r.nombre}>
                {r.nombre}
              </option>
            ))}
          </select>
        </Campo>
        <Campo etiqueta="Turno" error={errores.turno}>
          <select
            value={formulario.turno}
            onChange={(e) => editor.cambiar("turno", e.target.value)}
            className={estilos.entrada}
          >
            <option value="">Sin definir</option>
            {opciones.turnos.map((t) => (
              <option key={t.id} value={t.id}>
                {t.nombre}
              </option>
            ))}
          </select>
        </Campo>
      </div>

      <div className={estilos.filaCampos}>
        <Campo etiqueta="Teléfono" error={errores.telefono}>
          <Entrada campo="telefono" editor={editor} type="tel" maxLength={30} placeholder="0412-555-0000" />
        </Campo>
        <Campo etiqueta="Fecha de ingreso" error={errores.fecha_ingreso}>
          <Entrada campo="fecha_ingreso" editor={editor} type="date" />
        </Campo>
      </div>

      <Campo
        etiqueta="Correo electrónico"
        error={errores.email}
        ayuda="Con este correo inicia sesión."
      >
        <Entrada campo="email" editor={editor} type="email" required maxLength={150} />
      </Campo>

      <p className={estilos.seccion}>Sedes donde trabaja</p>
      {opciones.puede_dar_todas_sedes && (
        <Interruptor
          encendido={formulario.acceso_todas_sedes}
          onCambio={(v) => editor.cambiar("acceso_todas_sedes", v)}
        >
          Todas las sedes
          <small>Incluye las que se abran después (ej. el dueño).</small>
        </Interruptor>
      )}
      {!formulario.acceso_todas_sedes && (
        <div className={estilos.sedes}>
          {opciones.sedes.map((s) => (
            <label key={s.id} className={estilos.sede}>
              <input
                type="checkbox"
                checked={formulario.sedes.includes(s.id)}
                onChange={() => editor.alternarSede(s.id)}
              />
              {s.nombre}
            </label>
          ))}
        </div>
      )}
      {errores.sedes && <span className={estilos.errorCampo}>{errores.sedes}</span>}

      <Interruptor
        encendido={formulario.activo}
        onCambio={(v) => editor.cambiar("activo", v)}
        deshabilitado={esUsted}
      >
        Empleado activo
        <small>{formulario.activo ? "Puede iniciar sesión." : "No puede iniciar sesión; su historial se conserva."}</small>
      </Interruptor>
      {errores.activo && <span className={estilos.errorCampo}>{errores.activo}</span>}
      {detalle?.caja_abierta && (
        <p className={estilos.advertencia}>Tiene la {detalle.caja_abierta} abierta en este momento.</p>
      )}

      {acceso && (
        <div className={estilos.nota}>
          <b>Acceso a:</b> {acceso} El rol determina qué interfaces puede usar cada empleado.
        </div>
      )}

      <MensajeError>{editor.errorEditor}</MensajeError>
      {editor.aviso && <p className={estilos.aviso}>✓ {editor.aviso}</p>}

      <button type="submit" disabled={editor.guardando} className={estilos.guardar}>
        {editor.guardando ? "Guardando…" : editor.esNuevo ? "Crear empleado" : "Guardar cambios"}
      </button>
      {detalle && (
        <div className={estilos.accionesSecundarias}>
          <button type="button" onClick={editor.nuevaClave} className={estilos.enlace}>
            Generar clave nueva
          </button>
          {!esUsted && (
            <button type="button" onClick={editor.eliminar} className={estilos.eliminar}>
              Eliminar empleado
            </button>
          )}
        </div>
      )}
    </form>
  );
}
