import MarcoAdminView from "@/views/admin-marco/MarcoAdminView";

// Todas las pantallas bajo /panel comparten la barra lateral del panel.
export default function LayoutPanel({ children }) {
  return <MarcoAdminView>{children}</MarcoAdminView>;
}
