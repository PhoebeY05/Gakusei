import { addMonths, format, parseISO } from "date-fns";
import { formatInTimeZone } from "date-fns-tz";

type DatedProfile = {
  start_date?: string | null;
  end_date?: string | null;
  home_timezone?: string;
};

/** Include every calendar month touched by the trip, including partial months. */
export function profileMonths(profile?: DatedProfile, now = new Date()) {
  const current = profile?.home_timezone
    ? formatInTimeZone(now, profile.home_timezone, "yyyy-MM-01")
    : format(now, "yyyy-MM-01");
  const first = profile?.start_date?.slice(0, 7);
  const last = profile?.end_date?.slice(0, 7);
  const values: string[] = [];
  if (first && last && first <= last) {
    for (let date = parseISO(`${first}-01`); format(date, "yyyy-MM") <= last; date = addMonths(date, 1)) {
      values.push(format(date, "yyyy-MM-01"));
    }
  } else {
    values.push(current);
  }
  return {
    options: values.map((value) => ({ value, label: format(parseISO(value), "MMMM yyyy") })),
    defaultMonth: current < values[0] ? values[0] : current > values.at(-1)! ? values.at(-1)! : current,
  };
}
