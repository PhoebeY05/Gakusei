import { useEffect, useState } from "react";

import { CategoryEditor } from "@/features/categories/category-editor";
import { ProfileForm } from "@/features/profiles/profile-form";
import { ReportExport } from "@/features/report/report-export";

const SETTINGS_SECTIONS = [
  { id: "profile-settings", label: "Trip profile" },
  { id: "category-settings", label: "Categories & rules" },
  { id: "report-settings", label: "Reports" },
] as const;

type SettingsSectionId = (typeof SETTINGS_SECTIONS)[number]["id"];

function sectionFromHash(hash: string): SettingsSectionId {
  return (
    SETTINGS_SECTIONS.find((section) => `#${section.id}` === hash)?.id ??
    SETTINGS_SECTIONS[0].id
  );
}

export function SettingsPage() {
  const [activeSection, setActiveSection] = useState(() =>
    sectionFromHash(window.location.hash),
  );

  useEffect(() => {
    function syncSectionWithHash() {
      setActiveSection(sectionFromHash(window.location.hash));
    }

    window.addEventListener("hashchange", syncSectionWithHash);
    return () => window.removeEventListener("hashchange", syncSectionWithHash);
  }, []);

  return (
    <div className="page-container page-container--wide space-y-6">
      <header className="space-y-1">
        <h1 className="page-title">Settings</h1>
        <p className="page-description">
          Manage your trip profile, shared categories, and reports.
        </p>
      </header>

      <nav
        aria-label="Settings sections"
        className="border-b border-border"
      >
        <div className="flex flex-wrap gap-1 pb-2">
          {SETTINGS_SECTIONS.map((section) => {
            const isActive = activeSection === section.id;
            return (
              <a
                key={section.id}
                href={`#${section.id}`}
                aria-controls={section.id}
                aria-current={isActive ? "page" : undefined}
                className={`inline-flex min-h-10 items-center rounded-md px-3 text-sm font-medium transition-colors focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring focus-visible:ring-offset-2 focus-visible:ring-offset-background ${
                  isActive
                    ? "bg-accent text-accent-foreground"
                    : "text-muted-foreground hover:bg-muted hover:text-foreground"
                }`}
              >
                {section.label}
              </a>
            );
          })}
        </div>
      </nav>

      <div className="space-y-8">
        <section
          id="profile-settings"
          hidden={activeSection !== "profile-settings"}
        >
          <ProfileForm />
        </section>
        <section
          id="category-settings"
          hidden={activeSection !== "category-settings"}
        >
          <CategoryEditor />
        </section>
        <section
          id="report-settings"
          hidden={activeSection !== "report-settings"}
        >
          <ReportExport />
        </section>
      </div>
    </div>
  );
}
