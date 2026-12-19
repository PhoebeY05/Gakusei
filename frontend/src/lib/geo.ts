/**
 * Bundled country + timezone dataset for dropdowns (dropdown-first rule).
 * Focused on destinations realistic for a Dublin exchange: Europe, the UK/EFTA,
 * plus Singapore. Each country carries its primary IANA timezone, used as the
 * default when a trip's country is chosen. Extend as needed.
 */

export type Country = {
  code: string; // ISO 3166-1 alpha-2
  name: string;
  timezone: string; // primary IANA zone
};

export const COUNTRIES: Country[] = [
  { code: "IE", name: "Ireland", timezone: "Europe/Dublin" },
  { code: "GB", name: "United Kingdom", timezone: "Europe/London" },
  { code: "FR", name: "France", timezone: "Europe/Paris" },
  { code: "ES", name: "Spain", timezone: "Europe/Madrid" },
  { code: "PT", name: "Portugal", timezone: "Europe/Lisbon" },
  { code: "IT", name: "Italy", timezone: "Europe/Rome" },
  { code: "DE", name: "Germany", timezone: "Europe/Berlin" },
  { code: "NL", name: "Netherlands", timezone: "Europe/Amsterdam" },
  { code: "BE", name: "Belgium", timezone: "Europe/Brussels" },
  { code: "AT", name: "Austria", timezone: "Europe/Vienna" },
  { code: "CH", name: "Switzerland", timezone: "Europe/Zurich" },
  { code: "CZ", name: "Czechia", timezone: "Europe/Prague" },
  { code: "PL", name: "Poland", timezone: "Europe/Warsaw" },
  { code: "HU", name: "Hungary", timezone: "Europe/Budapest" },
  { code: "GR", name: "Greece", timezone: "Europe/Athens" },
  { code: "DK", name: "Denmark", timezone: "Europe/Copenhagen" },
  { code: "SE", name: "Sweden", timezone: "Europe/Stockholm" },
  { code: "NO", name: "Norway", timezone: "Europe/Oslo" },
  { code: "FI", name: "Finland", timezone: "Europe/Helsinki" },
  { code: "IS", name: "Iceland", timezone: "Atlantic/Reykjavik" },
  { code: "HR", name: "Croatia", timezone: "Europe/Zagreb" },
  { code: "SG", name: "Singapore", timezone: "Asia/Singapore" },
];

// A broader list of IANA zones so the timezone can be chosen independently
// (e.g. a country spanning multiple zones, or travel hubs).
export const TIMEZONES: string[] = [
  "Europe/Dublin",
  "Europe/London",
  "Europe/Paris",
  "Europe/Madrid",
  "Europe/Lisbon",
  "Europe/Rome",
  "Europe/Berlin",
  "Europe/Amsterdam",
  "Europe/Brussels",
  "Europe/Vienna",
  "Europe/Zurich",
  "Europe/Prague",
  "Europe/Warsaw",
  "Europe/Budapest",
  "Europe/Athens",
  "Europe/Copenhagen",
  "Europe/Stockholm",
  "Europe/Oslo",
  "Europe/Helsinki",
  "Atlantic/Reykjavik",
  "Europe/Zagreb",
  "Asia/Singapore",
  "UTC",
];

export const countryOptions = COUNTRIES.map((c) => ({
  value: c.code,
  label: `${c.name} (${c.code})`,
}));

export const timezoneOptions = TIMEZONES.map((tz) => ({
  value: tz,
  label: tz,
}));

export function countryName(code: string | null | undefined): string {
  if (!code) return "—";
  return COUNTRIES.find((c) => c.code === code)?.name ?? code;
}

export function defaultTimezoneFor(code: string): string {
  return COUNTRIES.find((c) => c.code === code)?.timezone ?? "UTC";
}
