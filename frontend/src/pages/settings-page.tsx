import { FolderOpen } from "lucide-react";

import { useSettings } from "@/api/hooks";
import {
    Card,
    CardContent,
    CardDescription,
    CardHeader,
    CardTitle,
} from "@/components/ui/card";
import { ReportExport } from "@/features/report/report-export";
import { countryName } from "@/lib/geo";

function Row({ label, value }: { label: string; value: string }) {
  return (
    <div className="flex items-start justify-between gap-4 py-2.5">
      <span className="text-sm text-muted-foreground">{label}</span>
      <span className="text-right text-sm font-medium tabular-nums">{value}</span>
    </div>
  );
}

export function SettingsPage() {
  const settings = useSettings();
  const s = settings.data;

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Settings</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          How the app is configured. Editing these in-app comes later; for now
          they're set by environment or defaults.
        </p>
      </div>

      <Card>
        <CardHeader>
          <CardTitle className="flex items-center gap-2">
            <FolderOpen className="size-4 text-primary" />
            Watched folder
          </CardTitle>
          <CardDescription>
            Statement and <code>.cash.txt</code> files dropped here import
            automatically. Processed files move to a <code>processed</code>{" "}
            subfolder; anything that fails moves to <code>failed</code> with a
            reason.
          </CardDescription>
        </CardHeader>
        <CardContent>
          {settings.isLoading ? (
            <div className="h-6 w-2/3 animate-pulse rounded bg-muted" />
          ) : (
            <code className="block break-all rounded-md bg-muted px-3 py-2 text-sm">
              {s?.inbox_dir}
            </code>
          )}
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Location & currency</CardTitle>
        </CardHeader>
        <CardContent className="divide-y divide-border pt-0">
          {s && (
            <>
              <Row label="Home base" value={countryName(s.home_country)} />
              <Row label="Home timezone" value={s.home_timezone} />
              <Row label="Primary currency" value={s.primary_currency} />
              <Row label="Secondary currency" value={s.secondary_currency} />
            </>
          )}
        </CardContent>
      </Card>

      <ReportExport />
    </div>
  );
}
