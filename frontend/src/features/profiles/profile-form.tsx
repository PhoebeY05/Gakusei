import { useEffect, useState, type FormEvent } from "react";

import type { Profile, ProfileCreate } from "@/api/client";
import {
  useActiveProfile,
  useCreateProfile,
  useUpdateProfile,
} from "@/api/hooks";
import { Button } from "@/components/ui/button";
import { DatePicker } from "@/components/ui/date-picker";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import { Select, type SelectOption } from "@/components/ui/select";
import { Sheet } from "@/components/ui/sheet";
import { countryOptions, timezoneOptions } from "@/lib/geo";

const CURRENCY_CODES = [
  "AUD", "CAD", "CHF", "CNY", "DKK", "EUR", "GBP", "HKD", "INR", "JPY",
  "KRW", "NOK", "NZD", "PLN", "SEK", "SGD", "THB", "TWD", "USD", "ZAR",
];
const currencyOptions: SelectOption[] = CURRENCY_CODES.map((value) => ({
  value,
  label: value,
}));

type ProfileFormValues = ProfileCreate;

const NEW_PROFILE: ProfileFormValues = {
  name: "",
  start_date: null,
  end_date: null,
  inbox_dir: "",
  home_country: "IE",
  home_timezone: "Europe/Dublin",
  primary_currency: "EUR",
  secondary_currency: "SGD",
};

function formValues(profile: Profile): ProfileFormValues {
  return {
    name: profile.name,
    start_date: profile.start_date ?? null,
    end_date: profile.end_date ?? null,
    inbox_dir: profile.inbox_dir ?? "",
    home_country: profile.home_country,
    home_timezone: profile.home_timezone,
    primary_currency: profile.primary_currency,
    secondary_currency: profile.secondary_currency,
  };
}

function optionsWithCurrent(
  options: SelectOption[],
  value: string | null | undefined,
): SelectOption[] {
  return value && !options.some((option) => option.value === value)
    ? [...options, { value, label: value }]
    : options;
}

function ProfileFields({
  idPrefix,
  values,
  onChange,
  layout = "form",
  invalidDates = false,
}: {
  idPrefix: string;
  values: ProfileFormValues;
  onChange: (field: keyof ProfileFormValues, value: string) => void;
  layout?: "form" | "cards";
  invalidDates?: boolean;
}) {
  const nameField = (
    <div className="min-w-0 space-y-1.5">
      <Label htmlFor={`${idPrefix}-name`} className="block">
        Profile name
      </Label>
      <Input
        id={`${idPrefix}-name`}
        className="max-w-xs"
        value={values.name}
        maxLength={120}
        required
        onChange={(event) => onChange("name", event.target.value)}
      />
    </div>
  );
  const inboxField = (
    <div className="min-w-0 space-y-1.5">
      <Label htmlFor={`${idPrefix}-inbox`}>Watched folder</Label>
      <Input
        id={`${idPrefix}-inbox`}
        className="max-w-lg"
        value={values.inbox_dir ?? ""}
        maxLength={1024}
        onChange={(event) => onChange("inbox_dir", event.target.value)}
      />
    </div>
  );
  const dateFields = (
    <div className="min-w-0 space-y-2">
      <div className="grid grid-cols-[repeat(auto-fit,minmax(min(100%,12rem),1fr))] gap-4">
        <div className="min-w-0 space-y-1.5">
          <Label htmlFor={`${idPrefix}-start`}>Start date</Label>
          <DatePicker
            id={`${idPrefix}-start`}
            value={values.start_date ?? ""}
            max={values.end_date || undefined}
            aria-describedby={`${idPrefix}-dates-help${invalidDates ? ` ${idPrefix}-error` : ""}`}
            aria-invalid={invalidDates || undefined}
            onValueChange={(value) => onChange("start_date", value)}
          />
        </div>
        <div className="min-w-0 space-y-1.5">
          <Label htmlFor={`${idPrefix}-end`}>End date</Label>
          <DatePicker
            id={`${idPrefix}-end`}
            value={values.end_date ?? ""}
            min={values.start_date || undefined}
            aria-describedby={`${idPrefix}-dates-help${invalidDates ? ` ${idPrefix}-error` : ""}`}
            aria-invalid={invalidDates || undefined}
            onValueChange={(value) => onChange("end_date", value)}
          />
        </div>
      </div>
      <p id={`${idPrefix}-dates-help`} className="text-xs text-muted-foreground">
        These dates set the months shown on your dashboard. Leave both empty to use the current month.
      </p>
    </div>
  );
  const countryField = (
    <div className="min-w-0 space-y-1.5">
      <Label htmlFor={`${idPrefix}-country`}>Home country</Label>
      <Select
        id={`${idPrefix}-country`}
        className="max-w-sm"
        value={values.home_country ?? ""}
        options={optionsWithCurrent(countryOptions, values.home_country)}
        onChange={(event) => onChange("home_country", event.target.value)}
      />
    </div>
  );
  const timezoneField = (
    <div className="min-w-0 space-y-1.5">
      <Label htmlFor={`${idPrefix}-timezone`}>Home timezone</Label>
      <Select
        id={`${idPrefix}-timezone`}
        className="max-w-sm"
        value={values.home_timezone ?? ""}
        options={optionsWithCurrent(timezoneOptions, values.home_timezone)}
        onChange={(event) => onChange("home_timezone", event.target.value)}
      />
    </div>
  );
  const primaryCurrencyField = (
    <div className="min-w-0 space-y-1.5">
      <Label htmlFor={`${idPrefix}-primary-currency`}>Primary currency</Label>
      <Select
        id={`${idPrefix}-primary-currency`}
        className="max-w-sm"
        value={values.primary_currency ?? ""}
        options={optionsWithCurrent(currencyOptions, values.primary_currency)}
        onChange={(event) => onChange("primary_currency", event.target.value)}
      />
    </div>
  );
  const secondaryCurrencyField = (
    <div className="min-w-0 space-y-1.5">
      <Label htmlFor={`${idPrefix}-secondary-currency`}>
        Secondary currency
      </Label>
      <Select
        id={`${idPrefix}-secondary-currency`}
        className="max-w-sm"
        value={values.secondary_currency ?? ""}
        options={optionsWithCurrent(currencyOptions, values.secondary_currency)}
        onChange={(event) => onChange("secondary_currency", event.target.value)}
      />
    </div>
  );

  if (layout === "cards") {
    return (
      <div className="grid gap-4 xl:grid-cols-[minmax(0,0.9fr)_minmax(0,1.1fr)]">
        <section className="min-w-0 rounded-lg border border-border bg-card p-4 sm:p-5">
          <h2 className="text-sm font-semibold">Trip details</h2>
          <div className="mt-4 grid gap-4">
            {nameField}
            {dateFields}
            {inboxField}
          </div>
        </section>
        <section className="min-w-0 rounded-lg border border-border bg-card p-4 sm:p-5">
          <h2 className="text-sm font-semibold">Home base & currencies</h2>
          <div className="mt-4 grid gap-4 sm:grid-cols-2">
            {countryField}
            {timezoneField}
            {primaryCurrencyField}
            {secondaryCurrencyField}
          </div>
        </section>
      </div>
    );
  }

  return (
    <div className="grid gap-4">
      {nameField}
      {dateFields}
      {inboxField}
      {countryField}
      {timezoneField}
      {primaryCurrencyField}
      {secondaryCurrencyField}
    </div>
  );
}

export function ProfileForm() {
  const activeProfile = useActiveProfile();
  const updateProfile = useUpdateProfile();
  const createProfile = useCreateProfile();
  const [values, setValues] = useState<ProfileFormValues>(NEW_PROFILE);
  const [createValues, setCreateValues] = useState<ProfileFormValues>(NEW_PROFILE);
  const [createOpen, setCreateOpen] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    if (activeProfile.data) setValues(formValues(activeProfile.data));
  }, [activeProfile.data]);

  function change(
    setter: typeof setValues,
    field: keyof ProfileFormValues,
    value: string,
  ) {
    setSaved(false);
    setError(null);
    setter((current) => ({ ...current, [field]: value }));
  }

  function dateError(form: ProfileFormValues) {
    if (!!form.start_date !== !!form.end_date) {
      return "Choose both a start and end date, or leave both empty.";
    }
    if (form.start_date && form.end_date && form.end_date < form.start_date) {
      return "End date must be on or after start date.";
    }
    return null;
  }

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!activeProfile.data) return;
    setError(null);
    setSaved(false);
    const invalidDates = dateError(values);
    if (invalidDates) return setError(invalidDates);
    try {
      await updateProfile.mutateAsync({
        id: activeProfile.data.id,
        body: {
          ...values,
          start_date: values.start_date || null,
          end_date: values.end_date || null,
          inbox_dir: values.inbox_dir?.trim() || null,
        },
      });
      setSaved(true);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not save profile");
    }
  }

  async function createNewProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError(null);
    const invalidDates = dateError(createValues);
    if (invalidDates) return setError(invalidDates);
    try {
      await createProfile.mutateAsync({
        ...createValues,
        start_date: createValues.start_date || null,
        end_date: createValues.end_date || null,
        inbox_dir: createValues.inbox_dir?.trim() || null,
      });
      setCreateOpen(false);
      setCreateValues(NEW_PROFILE);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not create profile");
    }
  }

  return (
    <>
      <section aria-label="Trip profile" className="space-y-5">
        <p className="text-sm text-muted-foreground">
          Each profile keeps its own trips, transactions, budgets, and watched
          statement folder.
        </p>
        {activeProfile.isLoading ? (
          <div className="h-32 rounded-md bg-muted" aria-busy="true" />
        ) : activeProfile.isError ? (
          <p role="alert" className="text-sm text-danger-foreground">
            {activeProfile.error.message}
          </p>
        ) : activeProfile.data ? (
          <form onSubmit={saveProfile} className="space-y-5">
            <ProfileFields
              idPrefix="active-profile"
              values={values}
              onChange={(field, value) => change(setValues, field, value)}
              layout="cards"
              invalidDates={!!error && !!dateError(values)}
            />
            {error && <p id="active-profile-error" role="alert" className="text-sm text-danger-foreground">{error}</p>}
            {saved && <p role="status" className="text-sm text-success-foreground">Profile saved.</p>}
            <div className="flex flex-wrap gap-2 pt-2">
              <Button type="submit" disabled={updateProfile.isPending}>
                {updateProfile.isPending ? "Saving…" : "Save profile settings"}
              </Button>
              <Button
                type="button"
                variant="outline"
                onClick={() => {
                  setError(null);
                  setCreateValues(
                    activeProfile.data
                      ? { ...formValues(activeProfile.data), name: "", start_date: null, end_date: null }
                      : NEW_PROFILE,
                  );
                  setCreateOpen(true);
                }}
              >
                Create profile
              </Button>
            </div>
          </form>
        ) : (
          <p role="alert" className="text-sm text-danger-foreground">No active profile found.</p>
        )}
      </section>
      <Sheet
        open={createOpen}
        onClose={() => setCreateOpen(false)}
        title="Create trip profile"
        description="A new profile starts with its own empty trip data."
      >
        <form onSubmit={createNewProfile} className="space-y-5">
          <ProfileFields
            idPrefix="new-profile"
            values={createValues}
            invalidDates={!!error && !!dateError(createValues)}
            onChange={(field, value) => change(setCreateValues, field, value)}
          />
          {error && <p id="new-profile-error" role="alert" className="text-sm text-danger-foreground">{error}</p>}
          <Button type="submit" disabled={createProfile.isPending}>
            {createProfile.isPending ? "Creating…" : "Add profile"}
          </Button>
        </form>
      </Sheet>
    </>
  );
}
