import type { Period } from "./api";

export const MONTHS = "January February March April May June July August September October November December".split(" ");
export const OPEN = "..";

/** "2006-09" reads "September 2006"; as exact as the source, never more. */
export function say(date: string): string {
  const [year, month, day] = date.split("-");
  if (!month) return year;
  const name = MONTHS[Number(month) - 1];
  return day ? `${Number(day)} ${name} ${year}` : `${name} ${year}`;
}

export function period(role: Period): string {
  if (role.start === OPEN) return `until ${say(role.end)}, start not recorded`;
  if (role.end === OPEN) return `from ${say(role.start)}, end not recorded`;
  return role.start === role.end ? say(role.start) : `${say(role.start)} to ${say(role.end)}`;
}

/** Position of a date on a year axis. `last` picks the last moment a partial date covers. */
export function toYear(date: string, last = false): number {
  const [year, month, day] = date.split("-").map(Number);
  if (!month) return year + (last ? 1 : 0);
  if (!day) return year + (last ? month : month - 1) / 12;
  return year + (month - 1) / 12 + (day - (last ? 0 : 1)) / 372;
}

export function fromYear(value: number): string {
  const year = Math.floor(value);
  const month = Math.min(11, Math.floor((value - year) * 12));
  const day = Math.min(28, 1 + Math.floor(((value - year) * 12 - month) * 30));
  return `${year}-${String(month + 1).padStart(2, "0")}-${String(day).padStart(2, "0")}`;
}

/** A day that exists, from the year 1000 on. */
export function isDate(text: string): boolean {
  if (!/^[1-9]\d{3}-\d{2}-\d{2}$/.test(text)) return false;
  const day = new Date(`${text}T00:00:00Z`);
  return !Number.isNaN(day.getTime()) && day.toISOString().startsWith(text);
}

/** Today where the analyst is, not in Greenwich. */
export function today(): string {
  const d = new Date();
  return `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}-${String(d.getDate()).padStart(2, "0")}`;
}
