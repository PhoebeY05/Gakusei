import { useState } from "react";

import { Button } from "@/components/ui/button";
import { Sheet } from "@/components/ui/sheet";
import { ImportPanel } from "@/features/imports/import-panel";
import { TransactionsTable } from "@/features/transactions/transactions-table";
import { useQuickAdd } from "@/features/transactions/quick-add-provider";

export function TransactionsPage() {
  const quickAdd = useQuickAdd();
  const [importOpen, setImportOpen] = useState(false);
  return (
    <div className="mx-auto max-w-5xl space-y-6">
      <div className="flex items-end justify-between gap-4">
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Transactions</h1>
          <p className="mt-1 text-sm text-muted-foreground">
            Every expense, income and transfer across all accounts.
          </p>
        </div>
        <div className="flex gap-2">
          <Button variant="outline" onClick={() => setImportOpen(true)}>
            Import
          </Button>
          <Button onClick={quickAdd.open}>Add transaction</Button>
        </div>
      </div>
      <TransactionsTable />
      <Sheet
        open={importOpen}
        onClose={() => setImportOpen(false)}
        title="Import transactions"
        description="Upload a statement or review recent imports."
      >
        <ImportPanel />
      </Sheet>
    </div>
  );
}
