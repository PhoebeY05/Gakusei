import { useActivateProfile, useActiveProfile, useProfiles } from "@/api/hooks";
import { Select } from "@/components/ui/select";

export function ProfileSwitcher() {
  const profiles = useProfiles();
  const active = useActiveProfile();
  const activate = useActivateProfile();

  if (profiles.isError || active.isError) {
    return (
      <span role="alert" className="text-xs text-danger-foreground">
        Could not load profiles
      </span>
    );
  }
  if (!profiles.data || !active.data) {
    return <span className="text-sm text-muted-foreground">Loading profile…</span>;
  }

  return (
    <div className="w-full">
      <label className="sr-only" htmlFor="active-profile-switcher">
        Active trip profile
      </label>
      <Select
        id="active-profile-switcher"
        aria-label="Active trip profile"
        className="gap-1.5 px-2 text-sm"
        value={String(active.data.id)}
        disabled={activate.isPending}
        options={profiles.data.map((profile) => ({
          value: String(profile.id),
          label: profile.name,
        }))}
        onChange={(event) => {
          const profileId = Number(event.target.value);
          if (Number.isInteger(profileId)) activate.mutate(profileId);
        }}
      />
    </div>
  );
}
