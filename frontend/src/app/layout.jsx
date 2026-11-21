import { Karla, Playfair_Display } from "next/font/google";
import "./globals.css";

const karla = Karla({
  variable: "--font-karla",
  subsets: ["latin"],
});

const playfair = Playfair_Display({
  variable: "--font-playfair",
  subsets: ["latin"],
  weight: ["600", "700", "800"],
});

export const metadata = {
  title: "Surtidora Yocoima",
  description: "Punto de venta y gestión — Surtidora Yocoima",
};

export default function RootLayout({ children }) {
  return (
    <html lang="es" className={`${karla.variable} ${playfair.variable}`}>
      <body>{children}</body>
    </html>
  );
}
