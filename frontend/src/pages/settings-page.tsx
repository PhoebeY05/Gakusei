import { CategoryEditor } from "@/features/categories/category-editor";
import { ProfileForm } from "@/features/profiles/profile-form";
import { ReportExport } from "@/features/report/report-export";

export function SettingsPage() {
  return (
    <div className="page-container page-container--reading space-y-6">
      <div>
        <h1 className="page-title">Settings</h1>
        <p className="page-description mt-1">
          Manage trip profiles, watched folders, shared categories, and reports.
        </p>
      </div>
      <ProfileForm />
      <CategoryEditor />
      <ReportExport />
    </div>
  );
}
