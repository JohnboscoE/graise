import type { Outcome, Page, Post, PostStanding, Row, Standing } from "./api";
import { OPEN, say } from "./dates";

export const STANDING: Record<Standing, { label: string; text: string }> = {
  in_office: { label: "In office", text: "text-held" },
  unclear: { label: "Unclear", text: "text-unclear" },
  recent: { label: "Left within 12 months", text: "text-recent" },
  past: { label: "Left earlier", text: "text-ink/75" },
  none: { label: "No post found", text: "text-ink/75" },
};

export const POST: Record<NonNullable<PostStanding>, { label: string; text: string; bar: string }> = {
  held: { label: "Held on this day", text: "text-held", bar: "bg-held" },
  disputed: { label: "Documents disagree", text: "text-unclear", bar: "bg-unclear" },
  unclear: { label: "Date not exact enough", text: "text-unclear", bar: "bg-unclear" },
  open: { label: "Dates incomplete", text: "text-unclear", bar: "bg-unclear" },
  recent: { label: "Ended in the 12 months before", text: "text-recent", bar: "bg-recent" },
  past: { label: "Ended earlier", text: "text-ink/75", bar: "bg-steel" },
};

export const OUTCOME: Record<Outcome, { action: string; done: string }> = {
  clear: { action: "Clear the match", done: "Match cleared" },
  keep: { action: "Keep extra checks", done: "Extra checks kept" },
};

export const standingLabel = (row: Pick<Row, "standing" | "why">) =>
  row.why === "not_public" ? "No public office" : STANDING[row.standing].label;

/** The one thing about a standing that the analyst needs next to it in the list. */
export function reason(row: Pick<Row, "standing" | "why" | "post" | "until">): string {
  if (row.why === "disputed") return "Two documents disagree";
  if (row.why === "imprecise") return "The dates are not exact enough";
  if (row.why === "open") return row.post?.end === OPEN ? "No end date on record" : "No start date on record";
  if (row.why === "not_public") return "You marked no post as public office";
  if (row.standing === "in_office") return `Until ${say(row.post!.end)}`;
  if (row.standing === "recent") return `Extra checks until ${say(row.until!)}`;
  if (row.standing === "past") return `Left ${say(row.post!.end)}`;
  return "No dated post had begun by this day";
}

/** The customer's standing as a sentence. It never claims more than the documents' dates support. */
export function headline(page: Page): string {
  const day = say(page.date);
  const top = page.posts.find((p) => p.id === page.rests_on[0]);
  if (page.why === "disputed") return `Unclear on ${day}: two documents disagree.`;
  if (page.why === "imprecise") return `Unclear on ${day}: the dates are not exact enough.`;
  if (page.why === "open") return `Unclear on ${day}: no ${top?.end === OPEN ? "end" : "start"} date on record.`;
  if (page.why === "not_public") return `No post that counts as public office by ${day}.`;
  if (page.standing === "in_office") return `In office on ${day}.`;
  if (page.standing === "recent") return `Out of office on ${day}, for less than 12 months.`;
  if (page.standing === "past") return `Out of office on ${day}, for more than 12 months.`;
  return `No dated post found by ${day}. That is not proof of none.`;
}

/** What the dates mean for the extra checks. `until` already takes the latest day a post can have ended. */
export function checks(page: Page): string {
  if (page.standing === "none") return "";
  if (!page.until) return "The documents do not say when every post ended, so the extra checks have no end date yet.";
  if (page.standing === "past") return `The 12 months after the last post were over by ${say(page.until)}.`;
  return `Extra checks run until at least ${say(page.until)}, 12 months after the last post ends.`;
}

const LINK = { HELD_POSITION: "held", MEMBER_OF: "member of", EMPLOYED_BY: "worked for" };
export const link = (post: Post) => LINK[post.kind];
const LEAD = { HELD_POSITION: "", MEMBER_OF: "Member of ", EMPLOYED_BY: "Worked for " };
export function title(post: Pick<Post, "kind" | "value">): string {
  const text = LEAD[post.kind] + post.value;
  return text[0].toUpperCase() + text.slice(1);
}

/** Split a quote around the post's name so it can be marked. */
export function around(post: Post): [string, string, string] {
  const at = post.quote.toLowerCase().indexOf(post.value.toLowerCase());
  if (at < 0) return [post.quote, "", ""];
  return [post.quote.slice(0, at), post.quote.slice(at, at + post.value.length), post.quote.slice(at + post.value.length)];
}

export const count = (n: number, one: string, many = `${one}s`) => `${n} ${n === 1 ? one : many}`;
