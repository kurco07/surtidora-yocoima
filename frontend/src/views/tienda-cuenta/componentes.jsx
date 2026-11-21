import estilos from "./tienda-cuenta.module.css";

export function Campo({ etiqueta, campo, cuenta, ayuda, ...resto }) {
  const error = cuenta.errores[campo];
  return (
    <label className={estilos.campo}>
      <span className={estilos.etiqueta}>{etiqueta}</span>
      <input
        value={cuenta.formulario[campo]}
        onChange={(e) => cuenta.cambiar(campo, e.target.value)}
        className={`${estilos.entrada} ${error ? estilos.entradaError : ""}`}
        {...resto}
      />
      {error && <span className={estilos.error}>{error}</span>}
      {!error && ayuda && <span className={estilos.ayuda}>{ayuda}</span>}
    </label>
  );
}
