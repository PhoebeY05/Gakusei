import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { RouterProvider } from "@tanstack/react-router";
import { StrictMode } from "react";
import { createRoot } from "react-dom/client";

import { Toaster } from "@/components/toaster";
import { QuickAddProvider } from "@/features/transactions/quick-add-provider";
import { ThemeProvider } from "@/lib/theme";
import { router } from "@/router";
import "@/styles/index.css";

const queryClient = new QueryClient({
  defaultOptions: {
    queries: {
      staleTime: 30_000,
      refetchOnWindowFocus: false,
    },
  },
});

const rootElement = document.getElementById("root");
if (!rootElement) {
  throw new Error("Root element #root not found");
}

createRoot(rootElement).render(
  <StrictMode>
    <ThemeProvider>
      <QueryClientProvider client={queryClient}>
        <Toaster>
          <QuickAddProvider>
            <RouterProvider router={router} />
          </QuickAddProvider>
        </Toaster>
      </QueryClientProvider>
    </ThemeProvider>
  </StrictMode>,
);
