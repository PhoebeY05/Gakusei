import { useEffect, useState, type FormEvent } from "react";

import type { Profile, ProfileCreate } from "@/api/client";
import {
  useActiveProfile,
  useCreateProfile,
  useUpdateProfile,
} from "@/api/hooks";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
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
  inbox_dir: "",
  home_country: "IE",
  home_timezone: "Europe/Dublin",
  primary_currency: "EUR",
  secondary_currency: "SGD",
};

function formValues(profile: Profile): ProfileFormValues {
  return {
    name: profile.name,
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
}: {
  idPrefix: string;
  values: ProfileFormValues;
  onChange: (field: keyof ProfileFormValues, value: string) => void;
}) {
  return (
    <div className="grid gap-4">
      <div className="space-y-1.5">
        <Label htmlFor={`${idPrefix}-name`}>Profile name</Label>
        <Input
          id={`${idPrefix}-name`}
          value={values.name}
          maxLength={120}
          required
          onChange={(event) => onChange("name", event.target.value)}
        />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor={`${idPrefix}-inbox`}>Watched folder</Label>
        <Input
          id={`${idPrefix}-inbox`}
          value={values.inbox_dir ?? ""}
          maxLength={1024}
          onChange={(event) => onChange("inbox_dir", event.target.value)}
        />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor={`${idPrefix}-country`}>Home country</Label>
        <Select
          id={`${idPrefix}-country`}
          value={values.home_country ?? ""}
          options={optionsWithCurrent(countryOptions, values.home_country)}
          onChange={(event) => onChange("home_country", event.target.value)}
        />
      </div>
      <div className="space-y-1.5">
        <Label htmlFor={`${idPrefix}-timezone`}>Home timezone</Label>
        <Select
          id={`${idPrefix}-timezone`}
          value={values.home_timezone ?? ""}
          options={optionsWithCurrent(timezoneOptions, values.home_timezone)}
          onChange={(event) => onChange("home_timezone", event.target.value)}
        />
      </div>
      <div className="grid grid-cols-2 gap-3">
        <div className="space-y-1.5">
          <Label htmlFor={`${idPrefix}-primary-currency`}>Primary currency</Label>
          <Select
            id={`${idPrefix}-primary-currency`}
            value={values.primary_currency ?? ""}
            options={optionsWithCurrent(currencyOptions, values.primary_currency)}
            onChange={(event) => onChange("primary_currency", event.target.value)}
          />
        </div>
        <div className="space-y-1.5">
          <Label htmlFor={`${idPrefix}-secondary-currency`}>Secondary currency</Label>
          <Select
            id={`${idPrefix}-secondary-currency`}
            value={values.secondary_currency ?? ""}
            options={optionsWithCurrent(currencyOptions, values.secondary_currency)}
            onChange={(event) => onChange("secondary_currency", event.target.value)}
          />
        </div>
      </div>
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
    setter((current) => ({ ...current, [field]: value }));
  }

  async function saveProfile(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!activeProfile.data) return;
    setError(null);
    setSaved(false);
    try {
      await updateProfile.mutateAsync({
        id: activeProfile.data.id,
        body: {
          ...values,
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
    try {
      await createProfile.mutateAsync({
        ...createValues,
        inbox_dir: createValues.inbox_dir?.trim() || null,
      });
      setCreateOpen(false);
      setCreateValues(NEW_PROFILE);
    } catch (reason) {
      setError(reason instanceof Error ? reason.message : "Could not create profile");
    }
  }

  return (
    <Card>
      <CardHeader>
        <CardTitle>Trip profile</CardTitle>
        <CardDescription>
          Each profile keeps its own trips, transactions, budgets, and watched
          statement folder.
        </CardDescription>
      </CardHeader>
      <CardContent>
        {activeProfile.isLoading ? (
          <div className="h-48 rounded-md bg-muted" />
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
            />
            {error && <p role="alert" className="text-sm text-danger-foreground">{error}</p>}
            {saved && <p role="status" className="text-sm text-success-foreground">Profile saved.</p>}
            <div className="flex flex-wrap gap-2">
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
                      ? { ...formValues(activeProfile.data), name: "" }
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
      </CardContent>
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
            onChange={(field, value) => change(setCreateValues, field, value)}
          />
          {error && <p role="alert" className="text-sm text-danger-foreground">{error}</p>}
          <Button type="submit" disabled={createProfile.isPending}>
            {createProfile.isPending ? "Creating…" : "Add profile"}
          </Button>
        </form>
      </Sheet>
    </Card>
  );
}
