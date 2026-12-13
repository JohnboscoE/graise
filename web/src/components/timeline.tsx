import type { Check, Person, Role } from "@/lib/api";
import { OPEN, fromYear, period, say, toYear } from "@/lib/dates";
import { cn } from "@/lib/utils";
import { STATUS, tidy } from "@/lib/words";

const OPEN_YEARS = 2; // how far a bar fades when a side is not recorded

function span(role: Role) {
  const start = role.start === OPEN ? null : toYear(role.start);
  const end = role.end === OPEN ? null : toYear(role.end, true);
  return { from: start ?? end! - OPEN_YEARS, to: end ?? start! + OPEN_YEARS, start, end };
}

/** How much of each end is uncertain: a year-only date could be any day of that year. */
function fade(role: Role, width: number): string {
  const unsure = (date: string) => (date === OPEN ? OPEN_YEARS : toYear(date, true) - toYear(date));
  const left = Math.min(50, (unsure(role.start) / width) * 100);
  const right = Math.min(50, (unsure(role.end) / width) * 100);
  return `linear-gradient(90deg, rgb(0 0 0 / .25), #000 ${left}%, #000 ${100 - right}%, rgb(0 0 0 / .25))`;
}

function ticks(min: number, max: number): number[] {
  const step = [1, 2, 5, 10, 20, 50].find((s) => (max - min) / s <= 7) ?? 100;
  const first = Math.ceil(min / step) * step;
  return Array.from({ length: Math.floor((max - first) / step) + 1 }, (_, i) => first + i * step);
}

type Props = { person: Person; date: string; check: Check | null; onDate: (date: string) => void };

export function Timeline({ person, date, check, onDate }: Props) {
  const spans = person.roles.map(span);
  const now = toYear(date);
  const min = Math.floor(Math.min(...spans.map((s) => s.from), now) - 1);
  const max = Math.ceil(Math.max(...spans.map((s) => s.to + 1), now) + 1);
  const at = (year: number) => ((year - min) / (max - min)) * 100;
  const status = new Map(check?.roles.map((r) => [r.id, r.status]));

  return (
    <div>
      <div className="relative pt-14">
        <ol className="relative">
          {person.roles.map((role, i) => {
            const { from, to, end } = spans[i];
            const now = status.get(role.id);
            return (
              <li key={role.id} className="py-2">
                <p className={cn("relative z-10 w-fit bg-paper pr-2 text-[0.95rem]", now ? "font-semibold" : "text-ink/75")}>
                  {tidy(role.value)} <span className="font-normal text-ink/65">{period(role)}</span>
                </p>
                <div className="relative mt-1.5 h-3 rounded-full bg-ink/[0.06]">
                  {end !== null && (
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
                    className={cn(
                      "absolute inset-y-0 min-w-1.5 rounded-full transition-colors duration-200",
                      now ? STATUS[now].bar : "bg-steel",
                    )}
                    style={{ left: `${at(from)}%`, width: `${at(to) - at(from)}%`, maskImage: fade(role, to - from) }}
                  />
                </div>
              </li>
            );
          })}
        </ol>

        <div aria-hidden className="pointer-events-none absolute inset-y-0" style={{ left: `${at(now)}%` }}>
          <span className="absolute top-12 bottom-0 -ml-px w-0.5 rounded-full bg-ink" />
          <span
            className="absolute top-0 z-10 rounded-2xl bg-ink px-3.5 py-2 text-[0.95rem] font-semibold whitespace-nowrap text-paper shadow-[0_8px_20px_-8px_var(--color-ink)]"
            style={{ transform: `translateX(-${at(now)}%)` }}
          >
            {say(date)}
          </span>
        </div>
        <input
          type="range"
          aria-label="Date to check"
          aria-valuetext={say(date)}
          className="date-line absolute inset-0 z-20 h-full w-full rounded-2xl"
          min={min}
          max={max}
          step={1 / 12}
          value={now}
          onChange={(e) => onDate(fromYear(Number(e.target.value) + 0.001))}
        />
      </div>

      <div aria-hidden className="relative mt-2 h-6 text-sm text-ink/65">
        {ticks(min, max).map((year) => (
          <span key={year} className="absolute -translate-x-1/2" style={{ left: `${at(year)}%` }}>
            {year}
          </span>
        ))}
      </div>
      <p className="mt-4 max-w-[70ch] text-[0.95rem] text-ink/75">
        Drag the date line to check another day. Faded ends mean the source gives only a year or month, or no date at all.
        The striped part is the 12 months after a post ends.
      </p>
    </div>
  );
}
