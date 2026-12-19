import { CategoryEditor } from "@/features/categories/category-editor";
import { ProfileForm } from "@/features/profiles/profile-form";
import { ReportExport } from "@/features/report/report-export";

export function SettingsPage() {
  return (
    <div className="mx-auto max-w-4xl space-y-6">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight">Settings</h1>
        <p className="mt-1 text-sm text-muted-foreground">
          Manage trip profiles, watched folders, shared categories, and reports.
        </p>
      </div>
      <ProfileForm />
      <CategoryEditor />
      <ReportExport />
    </div>
  );
}
