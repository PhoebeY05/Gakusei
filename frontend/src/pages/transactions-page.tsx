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
    <div className="page-container page-container--wide space-y-6">
      <div className="page-header">
        <div>
          <h1 className="page-title">Transactions</h1>
          <p className="page-description mt-1">
            Every expense, income and transfer across all accounts.
          </p>
        </div>
        <div className="page-header-actions">
          <Button className="flex-1 sm:flex-none" variant="outline" onClick={() => setImportOpen(true)}>
            Import
          </Button>
          <Button className="flex-1 sm:flex-none" onClick={quickAdd.open}>Add transaction</Button>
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
