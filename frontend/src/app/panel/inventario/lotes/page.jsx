import { Suspense } from "react";

import LotesView from "@/views/admin-lotes/LotesView";

// Suspense: la vista lee ?producto= de la URL (useSearchParams).
export default function PaginaLotes() {
  return (
    <Suspense>
      <LotesView />
    </Suspense>
  );
}
