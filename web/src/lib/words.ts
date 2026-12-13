import type { Check, Role, Status } from "./api";
import { OPEN, say, toYear } from "./dates";

/** The verdict as a sentence. It never claims more than the source's dates support. */
export function headline(check: Check, name: string, date: string): string {
  const [top] = check.roles;
  const day = say(date);
  switch (check.verdict) {
    case "held":
      return `Yes. ${name} held a post on ${day}.`;
    case "unclear":
      return `Possibly. The source does not say exactly when the post began or ended.`;
    case "open":
      return top.end === OPEN
        ? `Not confirmed. A post began before ${day}, but no end is recorded.`
        : `Not confirmed. A post ended after ${day}, but no start is recorded.`;
    case "recent":
      return toYear(top.end) >= toYear(date) - 1
        ? `No, but ${name} left a post less than 12 months earlier.`
        : `No, but ${name} may have left a post less than 12 months earlier.`;
    default:
      return `Nothing on record for ${name} on ${day}.`;
  }
}

export const STATUS: Record<Status, { label: string; text: string; bar: string }> = {
  held: { label: "Held on this date", text: "text-held", bar: "bg-held" },
  unclear: { label: "Date not exact enough", text: "text-unclear", bar: "bg-unclear" },
  open: { label: "Dates incomplete", text: "text-unclear", bar: "bg-unclear" },
  recent: { label: "Ended in the 12 months before", text: "text-recent", bar: "bg-recent" },
};

/** Split a source sentence around the role's name so it can be marked. */
export function around(role: Role): [string, string, string] {
  const at = role.source.toLowerCase().indexOf(role.value.toLowerCase());
  if (at < 0) return [role.source, "", ""];
  return [role.source.slice(0, at), role.source.slice(at, at + role.value.length), role.source.slice(at + role.value.length)];
}

/** The benchmark text is split into words and marks; put the spacing back for reading. */
export const tidy = (text: string) =>
  text
    .replace(/ ([.,;:!?)])/g, "$1")
    .replace(/\( /g, "(")
    .replace(/ {2,}/g, " ");
