import { redirect } from "next/navigation";

// El login manda a cada usuario a su pantalla (panel o POS); sin sesión, se queda ahí.
export default function Inicio() {
  redirect("/login");
}
