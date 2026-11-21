import { Suspense } from "react";

import ProductosView from "@/views/admin-productos/ProductosView";

// Suspense: la vista lee ?producto= de la URL (useSearchParams).
export default function PaginaInventario() {
  return (
    <Suspense>
      <ProductosView />
    </Suspense>
  );
}
