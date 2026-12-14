import { DayLine, Years } from "@/components/day-line";
import type { Page } from "@/lib/api";
import { fade, span, ticks } from "@/lib/bars";
import { period, toYear } from "@/lib/dates";
import { cn } from "@/lib/utils";
import { POST, title } from "@/lib/words";

type Props = { page: Page; date: string; onDate: (date: string) => void };

export function Timeline({ page, date, onDate }: Props) {
  const now = toYear(date);
  const spans = page.posts.map((p) => span(p, now));
  const min = Math.floor(Math.min(...spans.map((s) => s.from), now) - 1);
  const max = Math.ceil(Math.max(...spans.map((s) => s.to + 1), now) + 1);
  const at = (year: number) => ((year - min) / (max - min)) * 100;

  return (
    <div>
      <div className="relative pt-14">
        <ol>
          {page.posts.map((post, i) => {
            const { from, to, end } = spans[i];
            const matters = post.standing && post.standing !== "past" && post.counts !== false;
            return (
              <li key={post.id} className="py-2">
                <p className={cn("relative z-10 w-fit bg-paper pr-2 text-[0.95rem]", matters ? "font-semibold" : "text-ink/75")}>
                  {title(post)} <span className="font-normal text-ink/70">{period(post)}</span>
                </p>
                <div className="relative mt-1.5 h-3 rounded-full bg-ink/[0.06]">
                  {end !== null && post.counts !== false && (
                    <span
                      className="absolute inset-y-0 rounded-r-full opacity-70"
                      style={{
                        left: `${at(to)}%`,
                        width: `${at(to + 1) - at(to)}%`,
                        background: "repeating-linear-gradient(115deg, var(--color-rose) 0 2px, transparent 2px 5px)",
                      }}
                    />
                  )}
                  <span
                    className={cn("absolute inset-y-0 min-w-1.5 rounded-full", matters ? POST[post.standing!].bar : "bg-steel")}
                    style={{ left: `${at(from)}%`, width: `${at(to) - at(from)}%`, maskImage: fade(post, now) }}
                  />
                </div>
              </li>
            );
          })}
        </ol>
        <DayLine date={date} min={min} max={max} onDate={onDate} label="Day to check" />
      </div>
      <div className="mt-2">
        <Years years={ticks(min, max)} min={min} max={max} />
      </div>
      <p className="mt-3 max-w-[70ch] text-[0.95rem] text-ink/75">
        Drag the line to check another day. Faded ends mean the document gives only a year or month, or no date at all. The
        striped part is the 12 months after a post ends.
      </p>
    </div>
  );
}
