import type { Period } from "./api";
import { OPEN, toYear } from "./dates";

const OPEN_YEARS = 2; // how far a bar fades when a side is not recorded

/** Where a post lies on the axis. Without a recorded end it may still go on, so it fades out only after `now`. */
export function span(post: Period, now: number) {
  const start = post.start === OPEN ? null : toYear(post.start);
  const end = post.end === OPEN ? null : toYear(post.end, true);
  return { from: start ?? end! - OPEN_YEARS, to: end ?? Math.max(start!, now) + OPEN_YEARS, start, end };
}

/** How much of each end is uncertain: a year-only date could be any day of that year. */
export function fade(post: Period, now: number): string {
  const { from, to, start } = span(post, now);
  const unsure = (date: string) => (date === OPEN ? OPEN_YEARS : toYear(date, true) - toYear(date));
  const left = Math.min(50, (unsure(post.start) / (to - from)) * 100);
  // nothing after the start is certain when no end is recorded
  const right = post.end === OPEN ? 100 - ((toYear(post.start, true) - start!) / (to - from)) * 100 : Math.min(50, (unsure(post.end) / (to - from)) * 100);
  return `linear-gradient(90deg, rgb(0 0 0 / .25), #000 ${left}%, #000 ${100 - right}%, rgb(0 0 0 / .25))`;
}

export function ticks(min: number, max: number): number[] {
  const step = [1, 2, 5, 10, 20, 50].find((s) => (max - min) / s <= 7) ?? 100;
  const first = Math.ceil(min / step) * step;
  return Array.from({ length: Math.floor((max - first) / step) + 1 }, (_, i) => first + i * step);
}

/** Put posts that overlap on separate lines, as few as possible. */
export function lanes<T extends Period>(posts: T[], now: number): T[][] {
  const out: T[][] = [];
  for (const post of [...posts].sort((a, b) => span(a, now).from - span(b, now).from)) {
    const free = out.find((lane) => span(lane[lane.length - 1], now).to <= span(post, now).from + 0.1);
    if (free) free.push(post);
    else out.push([post]);
  }
  return out;
}
