import { useEffect, useState } from "react";
import { DayField } from "@/components/day-field";
import { DayLine, Years } from "@/components/day-line";
import { Guilloche } from "@/components/guilloche";
import { Button } from "@/components/ui/button";
import { type List, type Row, getList } from "@/lib/api";
import { fade, lanes, span, ticks } from "@/lib/bars";
import { period, say, toYear, today } from "@/lib/dates";
import { cn } from "@/lib/utils";
import { OUTCOME, POST, STANDING, count, reason, standingLabel, title } from "@/lib/words";

const COLUMNS = "lg:grid lg:grid-cols-[minmax(0,1.05fr)_minmax(0,1.35fr)_minmax(0,0.95fr)] lg:gap-x-10";

function Bars({ row, now, min, max }: { row: Row; now: number; min: number; max: number }) {
  const at = (year: number) => ((Math.min(max, Math.max(min, year)) - min) / (max - min)) * 100;
  return (
    <div aria-hidden className="space-y-1">
      {lanes(row.posts.filter((p) => span(p, now).to > min), now).map((lane, i) => (
        <div key={i} className="relative h-2.5">
          {lane.map((post) => {
            const { from, to } = span(post, now);
            const colour = post.counts === false || !post.standing ? "bg-steel/45" : POST[post.standing].bar;
            return (
              <span
                key={post.id}
                className={cn("absolute inset-y-0 min-w-1 rounded-full", colour)}
                style={{ left: `${at(from)}%`, width: `${at(to) - at(from)}%`, maskImage: fade(post, now) }}
              />
            );
          })}
        </div>
      ))}
    </div>
  );
}

function Todo({ row }: { row: Row }) {
  const { decision } = row;
  if (decision?.stale) return <p className="font-medium text-recent">Changed since the decision. Review it again.</p>;
  if (decision) return <p className="text-ink/75">{OUTCOME[decision.outcome].done} for {say(decision.date)} by {decision.analyst}</p>;
  if (row.to_mark) return <p className="text-ink/75">{count(row.to_mark, "post")} to mark</p>;
  return <p className="text-ink/75">Ready for a decision</p>;
}

export function CustomerList({ date, onDate }: { date: string; onDate: (date: string) => void }) {
  const [list, setList] = useState<List | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    const stop = new AbortController();
    const timer = setTimeout(() => {
      getList(date, stop.signal).then(
        (found) => {
          setList(found);
          setError("");
        },
        (e) => stop.signal.aborted || setError(e.message),
      );
    }, 80);
    return () => {
      clearTimeout(timer);
      stop.abort();
    };
  }, [date]);

  // The axis stays put while the line is dragged, so that the bars do not move under it.
  const now = toYear(date);
  const thisYear = Number(today().slice(0, 4));
  const min = Math.min(thisYear - 16, Math.floor(now) - 1);
  const max = Math.max(thisYear + 3, Math.ceil(now) + 1);
  const rows = list?.customers ?? [];

  return (
    <>
      <section className="relative overflow-hidden pt-32 pb-12">
        <Guilloche />
        <div className="relative mx-auto w-full max-w-6xl px-5">
          <h1 className="flex flex-wrap items-center gap-x-4 gap-y-3 text-[clamp(2.1rem,4.6vw,3.6rem)] leading-[1.1] font-semibold tracking-[-0.035em]">
            <span>Who on your list held public office on</span>
            <span className="flex items-center gap-x-2 whitespace-nowrap">
              <DayField
                className="rounded-[1.4rem] bg-white/90 px-4 py-1 text-[min(1em,7.4vw)] shadow-[0_14px_40px_-24px_var(--color-ink)] ring-1 ring-ink/15"
                date={date}
                onDate={onDate}
              />
              ?
            </span>
          </h1>
          <p className="mt-6 max-w-[62ch] text-xl leading-relaxed text-ink/85">
            Graise reads the documents you hold on each customer, finds their posts with dates, and checks the whole list
            against one day. You decide which posts count, and it keeps the evidence for your auditor.
          </p>
        </div>
      </section>

      <section id="customers" aria-label="Customers" className="mx-auto w-full max-w-6xl px-5 pb-20">
        {error && (
          <p role="alert" className="mb-6 max-w-[65ch] rounded-2xl bg-white px-5 py-4 ring-1 ring-recent/40">
            {error}
          </p>
        )}
        {list && !rows.length && (
          <div className="rounded-3xl bg-white p-8 ring-1 ring-ink/10">
            <p className="text-xl font-semibold">Your list is empty.</p>
            <p className="mt-2 max-w-[55ch] text-ink/80">Add a customer with one document about them, and Graise places their posts on the timeline.</p>
            <Button asChild size="sm" className="mt-5">
              <a href="#/add">Add a customer</a>
            </Button>
          </div>
        )}
        {rows.length > 0 && (
          <>
            <div className="relative">
              <div aria-hidden className={COLUMNS}>
                <span className="hidden lg:block" />
                <div className="h-14" />
              </div>
              <ul>
                {rows.map((row) => (
                  <li key={row.id} className={cn(COLUMNS, "items-center border-t border-ink/12 py-5")}>
                    <div>
                      <a href={`#/customer/${encodeURIComponent(row.id)}`} className="text-xl font-semibold tracking-tight underline decoration-ink/25 underline-offset-4 hover:decoration-ink">
                        {row.name}
                      </a>
                      <p className="mt-1 text-[0.95rem] text-ink/75">
                        {row.post ? `${title(row.post)}, ${period(row.post)}` : "No post to show"}
                      </p>
                    </div>
                    <div className="my-4 lg:my-0">
                      <Bars row={row} now={now} min={min} max={max} />
                    </div>
                    <div>
                      <p className={cn("text-lg font-semibold", STANDING[row.standing].text)}>{standingLabel(row)}</p>
                      <p className="text-[0.95rem] text-ink/85">{reason(row)}</p>
                      <div className="mt-1 text-[0.95rem]">
                        <Todo row={row} />
                      </div>
                    </div>
                  </li>
                ))}
              </ul>
              {/* one line through every customer: the same grid, laid over the list */}
              <div className={cn(COLUMNS, "pointer-events-none absolute inset-0 hidden")}>
                <span />
                <div className="pointer-events-auto relative">
                  <DayLine date={date} min={min} max={max} onDate={onDate} label="Day to check for the whole list" />
                </div>
              </div>
            </div>
            <div className={cn(COLUMNS, "border-t border-ink/12 pt-2")}>
              <span className="hidden lg:block" />
              <Years years={ticks(min, max)} min={min} max={max} />
            </div>
            <div className="mt-6">
              <p className="max-w-[68ch] text-[0.95rem] text-ink/75">
                {list!.ms === null
                  ? "This public copy checks posts saved from HydraDB, and keeps your marks and decisions in this browser only."
                  : `HydraDB returned the posts of ${count(rows.length, "customer")} in ${list!.ms} ms. No language model was used for this check.`}
                {rows.some((r) => r.sample) && " The sample customers and their documents are invented."}
              </p>
            </div>
          </>
        )}
      </section>
    </>
  );
}
