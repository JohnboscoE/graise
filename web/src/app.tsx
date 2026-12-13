import { useEffect, useRef, useState } from "react";
import { Compare } from "@/components/compare";
import { DayField } from "@/components/day-field";
import { Evidence } from "@/components/evidence";
import { Explainer } from "@/components/explainer";
import { Guilloche } from "@/components/guilloche";
import { Timeline } from "@/components/timeline";
import { Button } from "@/components/ui/button";
import { type Check, type Person, getCheck, getPeople } from "@/lib/api";
import { isDate } from "@/lib/dates";
import { headline } from "@/lib/words";
import results from "@/results.json";

const EXAMPLES = [
  { label: "A minister in office", person: "/wiki/Joan_Clos", date: "2007-04-12" },
  { label: "Five months after leaving", person: "/wiki/Charles_B._Hoeven", date: "1965-06-10" },
  { label: "A source with only the year", person: "/wiki/Pete_Wilson", date: "1971-03-01" },
];

const field =
  "max-w-full rounded-[1.6rem] bg-white/85 px-5 py-1.5 leading-[1.25] font-semibold tracking-[-0.03em] text-ink shadow-[0_14px_40px_-24px_var(--color-ink)] ring-1 ring-ink/15 hover:bg-white sm:px-7 sm:py-2";

export function App() {
  const [people, setPeople] = useState<Person[]>([]);
  const [person, setPerson] = useState(EXAMPLES[0].person);
  // the same question as the explainer, so "Try Graise" carries on from it
  const [date, setDate] = useState("2001-05-01");
  const [asked, setAsked] = useState(false);
  const [check, setCheck] = useState<Check | null>(null);
  const [failed, setFailed] = useState(false);
  const answer = useRef<HTMLElement>(null);
  const who = people.find((p) => p.id === person);

  useEffect(() => {
    getPeople().then(setPeople, () => setFailed(true));
  }, []);

  useEffect(() => {
    if (!asked || !isDate(date)) return;
    const stop = new AbortController();
    const timer = setTimeout(() => {
      getCheck(person, date, stop.signal).then(
        (found) => {
          setCheck(found);
          setFailed(false);
        },
        () => stop.signal.aborted || setFailed(true),
      );
    }, 80);
    return () => {
      clearTimeout(timer);
      stop.abort();
    };
  }, [asked, person, date]);

  const shown = asked && check && who;
  useEffect(() => {
    if (shown) answer.current?.scrollIntoView();
    // only when the answer first appears
  }, [Boolean(shown)]);

  function choose(id: string) {
    if (id !== person) setCheck(null);
    setPerson(id);
  }

  return (
    <>
      <header className="fixed inset-x-0 top-4 z-20 mx-auto flex w-[min(92vw,42rem)] items-center justify-between rounded-3xl bg-white/85 py-2 pr-2 pl-5 shadow-[0_16px_40px_-24px_var(--color-ink)] ring-1 ring-ink/10 backdrop-blur-md">
        <a href="#top" className="rounded-xl text-xl font-bold tracking-tight">
          Graise
        </a>
        <nav className="flex gap-1">
          <a href="#results" className="flex min-h-11 items-center rounded-2xl px-4 font-medium hover:bg-ink/[0.06]">
            Results
          </a>
          <Button asChild size="sm">
            <a href="#ask">Try Graise</a>
          </Button>
        </nav>
      </header>

      <main>
        <section id="top" className="relative flex min-h-[92svh] items-center overflow-hidden pt-28 pb-16">
          <Guilloche />
          <div className="relative mx-auto grid w-full max-w-6xl items-center gap-x-14 gap-y-12 px-5 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.12fr)]">
            <div>
              <h1 className="text-[clamp(2.6rem,5.4vw,4.3rem)] leading-[1.04] font-semibold tracking-[-0.035em]">
                Did they hold office on that day?
              </h1>
              <p className="mt-6 max-w-[46ch] text-xl leading-relaxed text-ink/85">
                Graise turns what is written about a person into posts with dates, then checks them against the day you ask
                about. It is for teams that screen people in public office.
              </p>
              <div className="mt-8 flex flex-wrap items-center gap-3">
                <Button asChild>
                  <a href="#ask">Try Graise</a>
                </Button>
                <Button asChild variant="quiet">
                  <a href="#results">See the results</a>
                </Button>
              </div>
            </div>
            <Explainer />
          </div>
        </section>

        <section id="ask" className="mx-auto w-full max-w-5xl -scroll-mt-10 px-5 pt-20 pb-12">
          <h2 className="text-3xl font-semibold tracking-tight">Try Graise</h2>
          <p className="mt-3 max-w-[60ch] text-xl leading-relaxed text-ink/85">
            Pick one of eight people and any day. You see the dates and the sentence they come from. To check a text of
            your own,{" "}
            <a className="underline underline-offset-4" href="https://github.com/JohnboscoE/graise#try-it-on-your-own-text">
              run Graise yourself
            </a>
            .
          </p>
          <form
            className="mt-10"
            onSubmit={(e) => {
              e.preventDefault();
              if (shown) answer.current?.scrollIntoView();
              setAsked(true);
            }}
          >
            <div className="flex flex-wrap items-center gap-x-4 gap-y-4 text-[clamp(2.1rem,5.4vw,3.9rem)] leading-tight font-semibold tracking-[-0.035em] [font-stretch:112%]">
              <span>Did</span>
              <select
                aria-label="Person"
                className={`${field} fit boxed cursor-pointer appearance-none`}
                value={person}
                onChange={(e) => choose(e.target.value)}
              >
                {!people.length && <option value={person}>Joan Clos</option>}
                {people.map((p) => (
                  <option key={p.id} value={p.id} className="text-lg">
                    {p.name}
                  </option>
                ))}
              </select>
              <span>hold a post on</span>
              <span className="flex max-w-full items-center gap-x-2 whitespace-nowrap">
                <DayField className={field} date={date} onDate={setDate} />
                <span>?</span>
              </span>
            </div>
            <div className="mt-8 flex flex-wrap items-center gap-3">
              <Button type="submit" disabled={!people.length}>
                Check the date
              </Button>
              {EXAMPLES.map((x) => (
                <Button
                  key={x.label}
                  type="button"
                  variant="quiet"
                  size="sm"
                  disabled={!people.length}
                  onClick={() => {
                    choose(x.person);
                    setDate(x.date);
                    if (shown) answer.current?.scrollIntoView();
                    setAsked(true);
                  }}
                >
                  {x.label}
                </Button>
              ))}
            </div>
            {failed && (
              <p role="alert" className="mt-6 max-w-[60ch] rounded-2xl bg-white px-5 py-4 ring-1 ring-recent/40">
                The server is not answering. If you run this yourself, start it with <strong>make demo</strong>. Then reload this page.
              </p>
            )}
          </form>
        </section>

        {shown && (
          <section ref={answer} className="mx-auto w-full max-w-5xl scroll-mt-28 px-5 pt-8">
            <h2 aria-live="polite" className="max-w-[24ch] text-[clamp(1.9rem,4.2vw,3.1rem)] leading-[1.1] font-semibold tracking-[-0.025em]">
              {headline(check, who.name, date)}
            </h2>
            <div className="mt-10">
              <Timeline person={who} date={date} check={check} onDate={setDate} />
            </div>
            <Evidence person={who} check={check} />
            <p className="mt-8 max-w-[68ch] text-ink/70">
              {check.ms === null
                ? "This online copy checks facts saved from HydraDB. Run the project with make demo and HydraDB does each check live. No language model is used either way."
                : `HydraDB checked the dates in ${check.ms} ms. No language model was used.`}
            </p>
            <Compare person={who} />
          </section>
        )}

        <section id="results" className="mx-auto w-full max-w-5xl px-5 py-24">
          <h2 className="text-3xl font-semibold tracking-tight">Graise against vector RAG</h2>
          <p className="mt-3 max-w-[68ch] text-ink/80">
            {results.questions} questions on {results.pages} pages from TimeQA, a public benchmark of questions about dated
            facts. {results.label}
          </p>
          <table className="mt-6 w-full max-w-3xl text-left text-lg">
            <thead>
              <tr className="text-base text-ink/70">
                <th scope="col" className="py-2 font-medium">
                  Share of questions
                </th>
                <th scope="col" className="py-2 pl-4 text-right font-medium">
                  Vector RAG
                </th>
                <th scope="col" className="py-2 pl-4 text-right font-medium">
                  Graise
                </th>
              </tr>
            </thead>
            <tbody className="tabular-nums">
              {results.rows.map((row) => (
                <tr key={row.name} className="border-t border-ink/15">
                  <th scope="row" className="py-3 pr-4 font-normal">
                    {row.name}
                  </th>
                  {[row.rag, row.graise].map((value, i) => (
                    <td key={i} className={`py-3 pl-4 text-right ${parseFloat(value) === Math.max(parseFloat(row.rag), parseFloat(row.graise)) ? "font-bold" : ""}`}>
                      {value}
                    </td>
                  ))}
                </tr>
              ))}
            </tbody>
          </table>
        </section>
      </main>

      <footer className="mx-auto w-full max-w-5xl px-5 pb-16 text-[0.95rem] text-ink/75">
        <p className="max-w-[72ch]">
          The eight people were picked because their pages have clear dates. The text is a fixed copy of Wikipedia pages (CC
          BY-SA) that ships with TimeQA, so it is out of date. It stands in for screening files and must not be used to
          screen anyone.
        </p>
      </footer>
    </>
  );
}
