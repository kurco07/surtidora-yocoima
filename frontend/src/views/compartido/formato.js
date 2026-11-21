// Cómo se muestran los montos y cantidades en pantalla.

export function usd(valor) {
  return `$${Number(valor || 0).toLocaleString("en-US", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

export function bs(valor) {
  return `Bs ${Number(valor || 0).toLocaleString("es-VE", {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
  })}`;
}

export function cantidad(valor) {
  return Number(valor).toLocaleString("es-VE", { maximumFractionDigits: 3 });
}

// "mié 1 oct" para una fecha "AAAA-MM-DD".
export function fechaCorta(iso) {
  const [anio, mes, dia] = iso.split("-").map(Number);
  return new Date(anio, mes - 1, dia)
    .toLocaleDateString("es-VE", { weekday: "short", day: "numeric", month: "short" })
    .replaceAll(".", "")
    .replace(",", "");
}

// "hace 6 min", "hace 2 h", "ayer", "hace 3 días".
export function haceCuanto(fecha) {
  const minutos = Math.max(0, Math.round((Date.now() - new Date(fecha).getTime()) / 60000));
  if (minutos < 1) return "ahora";
  if (minutos < 60) return `hace ${minutos} min`;
  const horas = Math.round(minutos / 60);
  if (horas < 24) return `hace ${horas} h`;
  const dias = Math.round(horas / 24);
  return dias === 1 ? "ayer" : `hace ${dias} días`;
}
