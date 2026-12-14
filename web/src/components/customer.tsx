import { type ReactNode, useCallback, useEffect, useState } from "react";
import { DayField } from "@/components/day-field";
import { DocumentForm } from "@/components/document-form";
import { PostCard } from "@/components/evidence";
import { Timeline } from "@/components/timeline";
import { Button } from "@/components/ui/button";
import { type Customer as Data, type Outcome, type Post, addDocument, decide, getCustomer, mark, removeCustomer, removeDocument } from "@/lib/api";
import { period, say } from "@/lib/dates";
import { cn } from "@/lib/utils";
import { OUTCOME, STANDING, checks, count, headline, title } from "@/lib/words";

const ARTICLE_45 = "https://www.springlex.eu/en/packages/aml/amlr-regulation/article-45/";
const field = "mt-2 block w-full rounded-2xl bg-white px-4 py-3 text-lg ring-1 ring-ink/20";

function Section({ name, children }: { name: string; children: ReactNode }) {
  return (
    <section className="mt-16">
      <h2 className="text-2xl font-semibold tracking-tight">{name}</h2>
      {children}
    </section>
  );
}

/** Asks once more in place: what is removed cannot be brought back. */
function Remove({ what, busy, onRemove }: { what: string; busy: boolean; onRemove: () => void }) {
  const [sure, setSure] = useState(false);
  if (!sure)
    return (
      <button type="button" onClick={() => setSure(true)} className="min-h-11 cursor-pointer rounded-2xl px-3 text-[0.95rem] font-medium text-recent underline underline-offset-4">
        Remove {what}
      </button>
    );
  return (
    <span className="flex flex-wrap items-center gap-2">
      <Button type="button" size="sm" disabled={busy} onClick={onRemove}>
        {busy ? "Removing…" : `Yes, remove ${what}`}
      </Button>
      <Button type="button" size="sm" variant="quiet" onClick={() => setSure(false)}>
        Keep
      </Button>
    </span>
  );
}

function Disputes({ page }: { page: Data }) {
  if (!page.disputes.length) return null;
  const posts = new Map(page.posts.map((p) => [p.id, p]));
  const source = (post: Post) => page.documents.find((d) => d.id === post.document)?.title;
  return (
    <div className="mt-8 max-w-3xl rounded-3xl bg-white p-6 ring-1 ring-unclear/40">
      <p className="text-lg font-semibold text-unclear">Two documents give different dates for what looks like one post</p>
      {page.disputes.map((pair) => (
        <dl key={pair.join()} className="mt-4 grid gap-x-8 gap-y-4 sm:grid-cols-2">
          {pair.map((id) => {
            const post = posts.get(id)!;
            return (
              <div key={id}>
                <dt className="text-[0.95rem] text-ink/75">{source(post)}</dt>
                <dd className="mt-1 font-semibold">
                  {title(post)}
                  <span className="block font-normal">{period(post)}</span>
                </dd>
              </div>
            );
          })}
        </dl>
      ))}
    </div>
  );
}

function DecisionForm({ page, onDone }: { page: Data; onDone: () => void }) {
  const [outcome, setOutcome] = useState<Outcome | null>(null);
  const [note, setNote] = useState("");
  const [analyst, setAnalyst] = useState(() => localStorage.getItem("graise-analyst") ?? "");
  const [error, setError] = useState("");
  const open = page.to_mark.length;
  if (open)
    return (
      <p className="mt-4 max-w-[65ch] text-lg text-ink/85">
        {count(open, "post")} above {open === 1 ? "matters" : "matter"} on this day and {open === 1 ? "has" : "have"} no mark yet. Mark{" "}
        {open === 1 ? "it" : "them"} as public office or not, then decide here.
      </p>
    );
  return (
    <form
      className="mt-5 max-w-3xl space-y-5"
      onSubmit={async (e) => {
        e.preventDefault();
        if (!outcome) return setError("Choose to clear the match or to keep the extra checks.");
        try {
          await decide(page, outcome, note.trim(), analyst.trim());
          localStorage.setItem("graise-analyst", analyst.trim());
          setOutcome(null);
          setNote("");
          setError("");
          onDone();
        } catch (e) {
          setError((e as Error).message);
        }
      }}
    >
      <div role="group" aria-label="Decision" className="flex w-fit flex-wrap rounded-2xl bg-ink/[0.06] p-1">
        {(Object.keys(OUTCOME) as Outcome[]).map((key) => (
          <button
            key={key}
            type="button"
            aria-pressed={outcome === key}
            onClick={() => setOutcome(key)}
            className={cn("min-h-12 cursor-pointer rounded-xl px-5 font-semibold transition-colors", outcome === key ? "bg-ink text-paper" : "text-ink/80 hover:bg-white")}
          >
            {OUTCOME[key].action}
          </button>
        ))}
      </div>
      <label className="block font-semibold">
        Your reason
        <textarea className={`${field} min-h-28`} required maxLength={4000} value={note} onChange={(e) => setNote(e.target.value)} />
      </label>
      <label className="block font-semibold">
        Your name
        <input className={field} required maxLength={120} value={analyst} onChange={(e) => setAnalyst(e.target.value)} />
      </label>
      <Button type="submit">Save the decision for {say(page.date)}</Button>
      {error && (
        <p role="alert" className="font-medium text-recent">
          {error}
        </p>
      )}
    </form>
  );
}

type Props = { id: string; date: string; onDate: (date: string) => void };

export function Customer({ id, date, onDate }: Props) {
  const [page, setPage] = useState<Data | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [adding, setAdding] = useState(false);

  const load = useCallback(
    (signal?: AbortSignal) =>
      getCustomer(id, date, signal).then(
        (found) => {
          setPage(found);
          setError("");
        },
        (e) => signal?.aborted || setError(e.message),
      ),
    [id, date],
  );

  useEffect(() => {
    const stop = new AbortController();
    const timer = setTimeout(() => load(stop.signal), 80);
    return () => {
      clearTimeout(timer);
      stop.abort();
    };
  }, [load]);

  async function change(work: () => Promise<unknown>, then?: () => void) {
    setBusy(true);
    try {
      await work();
      if (then) then();
      else await load();
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }

  const alert = error && (
    <p role="alert" className="mt-6 max-w-[65ch] rounded-2xl bg-white px-5 py-4 ring-1 ring-recent/40">
      {error}
    </p>
  );
  if (!page) return <div className="mx-auto min-h-[70svh] w-full max-w-5xl px-5 pt-32">{alert}</div>;

  const matters = page.posts.filter((p) => p.standing && p.standing !== "past");
  const others = page.posts.filter((p) => !matters.includes(p));
  const card = (post: Post) => (
    <PostCard key={post.id} post={post} page={page} busy={busy} onMark={(counts) => change(() => mark(page, post.id, counts))} />
  );

  return (
    <div className="mx-auto w-full max-w-5xl px-5 pt-32 pb-24">
      <a href="#/" className="inline-flex min-h-11 items-center font-medium underline underline-offset-4">
        All customers
      </a>
      <div className="mt-3 flex flex-wrap items-center justify-between gap-x-8 gap-y-4">
        <h1 className="text-[clamp(2.2rem,5vw,3.6rem)] leading-tight font-semibold tracking-[-0.035em]">{page.name}</h1>
        <DayField className="rounded-2xl bg-white px-4 py-2 text-xl font-semibold ring-1 ring-ink/15" date={date} onDate={onDate} />
      </div>
      <p aria-live="polite" className={cn("mt-4 max-w-[32ch] text-[clamp(1.5rem,3vw,2.1rem)] leading-snug font-semibold tracking-tight", STANDING[page.standing].text)}>
        {headline(page)}
      </p>
      {checks(page) && (
        <p className="mt-3 max-w-[65ch] text-lg text-ink/85">
          {checks(page)} Posts without a mark count until you say otherwise.{" "}
          <a className="underline underline-offset-4" href={ARTICLE_45}>
            Regulation 2024/1624, Article 45
          </a>
        </p>
      )}
      {alert}
      <Disputes page={page} />
      {page.posts.length > 0 && (
        <div className="mt-10">
          <Timeline page={page} date={date} onDate={onDate} />
        </div>
      )}

      <Section name="Posts that matter on this day">
        {matters.length ? (
          <>
            <p className="mt-3 max-w-[65ch] text-ink/85">Mark each one: does it count as public office?</p>
            <ul className="mt-5">{matters.map(card)}</ul>
          </>
        ) : (
          <p className="mt-4 max-w-[65ch] text-lg text-ink/85">
            No post covers this day or ended in the 12 months before it. The documents may leave one out.
          </p>
        )}
        {others.length > 0 && (
          <details className="border-t border-ink/12 pt-4">
            <summary className="min-h-11 cursor-pointer font-semibold">{count(others.length, "other post")}</summary>
            <ul className="mt-3">{others.map(card)}</ul>
          </details>
        )}
      </Section>

      <Section name="Decision">
        <DecisionForm page={page} onDone={load} />
        {page.decisions.length > 0 && (
          <ul className="mt-8 max-w-3xl">
            {page.decisions.map((d) => (
              <li key={d.id} className="border-t border-ink/12 py-5">
                <p className="text-lg font-semibold">
                  {OUTCOME[d.outcome].done} for {say(d.date)}
                </p>
                <p className="mt-1 whitespace-pre-line text-ink/85">{d.note}</p>
                <p className="mt-1 text-[0.95rem] text-ink/75">
                  {d.analyst}, {say(d.made.slice(0, 10))}
                </p>
                {d.stale && <p className="mt-1 font-medium text-recent">Documents or marks changed after this decision.</p>}
                <Button asChild size="sm" variant="quiet" className="mt-3">
                  <a href={`#/case/${encodeURIComponent(page.id)}/${d.id}`}>Open the case file</a>
                </Button>
              </li>
            ))}
          </ul>
        )}
      </Section>

      <Section name="Documents">
        <ul className="mt-5">
          {page.documents.map((d) => (
            <li key={d.id} className="flex flex-wrap items-start justify-between gap-x-6 gap-y-2 border-t border-ink/12 py-4">
              <details className="min-w-0 flex-1 basis-80">
                <summary className="min-h-11 cursor-pointer py-2 font-semibold">{d.title}</summary>
                <p className="max-w-[70ch] pb-3 leading-relaxed text-ink/85">{d.text}</p>
              </details>
              {!page.saved && <Remove what="document" busy={busy} onRemove={() => change(() => removeDocument(page.id, d.id))} />}
              {d.unread > 0 && (
                <p className="w-full font-medium text-recent">
                  {count(d.unread, "part")} of this document could not be read, so posts may be missing. Remove it and add it again.
                </p>
              )}
            </li>
          ))}
        </ul>
        {page.saved ? (
          <p className="mt-3 max-w-[65ch] text-ink/80">This public copy cannot read new documents. Run Graise yourself with make demo to add some.</p>
        ) : adding ? (
          <div className="mt-6">
            <DocumentForm
              customer={page.name}
              onRead={async (_, title, text) => {
                await addDocument(page.id, title, text);
                setAdding(false);
                await load();
              }}
            />
          </div>
        ) : (
          <Button type="button" size="sm" className="mt-3" onClick={() => setAdding(true)}>
            Add a document
          </Button>
        )}
      </Section>

      {!page.saved && (
        <div className="mt-16 border-t border-ink/12 pt-5">
          <Remove what="customer" busy={busy} onRemove={() => change(() => removeCustomer(page.id), () => (location.hash = "#/"))} />
          <p className="mt-1 text-[0.95rem] text-ink/75">Deletes the documents, posts and decisions from this computer.</p>
        </div>
      )}
      <p className="mt-10 text-[0.95rem] text-ink/75">
        {page.ms === null ? "These posts were saved from HydraDB." : `HydraDB returned these posts in ${page.ms} ms.`}
      </p>
    </div>
  );
}
