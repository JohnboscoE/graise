import { useEffect, useState } from "react";
import { Quote } from "@/components/evidence";
import { Button } from "@/components/ui/button";
import { type CaseFile as Data, getCustomer } from "@/lib/api";
import { period, say, today } from "@/lib/dates";
import { OUTCOME, POST, checks, headline, title } from "@/lib/words";

/** One decision with what it rested on, as it was when it was made. Prints on paper or to PDF. */
export function CaseFile({ id, decision }: { id: string; decision: string }) {
  const [file, setFile] = useState<Data | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    getCustomer(id, today()).then(
      (page) => {
        const found = page.decisions.find((d) => String(d.id) === decision);
        if (found) setFile(found);
        else setError("This decision is not on record here.");
      },
      (e) => setError(e.message),
    );
  }, [id, decision]);

  if (!file) return <p role={error ? "alert" : undefined} className="mx-auto min-h-[70svh] w-full max-w-4xl px-5 pt-36">{error}</p>;
  const { page } = file;
  const disputed = new Set(page.disputes.flat());
  const began = page.posts.filter((p) => p.standing);

  return (
    <div className="mx-auto w-full max-w-4xl px-5 pt-32 pb-24 print:max-w-none print:p-0">
      <div className="mb-6 flex flex-wrap items-center justify-between gap-4 print:hidden">
        <a href={`#/customer/${encodeURIComponent(id)}`} className="inline-flex min-h-11 items-center font-medium underline underline-offset-4">
          Back to {page.name}
        </a>
        <Button size="sm" onClick={() => window.print()}>
          Print or save as PDF
        </Button>
      </div>
      <article className="rounded-3xl bg-white p-8 ring-1 ring-ink/10 sm:p-12 print:rounded-none print:p-0 print:ring-0">
        <h1 className="text-3xl font-semibold tracking-tight">Case file: {page.name}</h1>
        {page.sample && <p className="mt-1 text-ink/75">Sample: an invented person with invented documents.</p>}
        {file.stale && <p className="mt-3 font-medium text-recent">Documents or marks changed after this decision. This file shows what it was based on.</p>}

        <h2 className="mt-8 text-xl font-semibold">Decision</h2>
        <p className="mt-2 text-lg">
          {OUTCOME[file.outcome].done}, as of {say(file.date)}.
        </p>
        <p className="mt-2 max-w-[70ch] whitespace-pre-line">{file.note}</p>
        <p className="mt-2 text-ink/80">
          {file.analyst}, {say(file.made.slice(0, 10))} at {file.made.slice(11, 16)} UTC
        </p>

        <h2 className="mt-8 text-xl font-semibold">What the documents support</h2>
        <p className="mt-2">{headline(page)}</p>
        {checks(page) && <p className="mt-1">{checks(page)}</p>}

        <h2 className="mt-8 text-xl font-semibold">Posts and sources</h2>
        {!began.length && <p className="mt-2">The documents give no dated post that began by this day.</p>}
        <ul>
          {began.map((post) => (
            <li key={post.id} className="mt-4 break-inside-avoid border-t border-ink/15 pt-4">
              <p className="font-semibold">
                {title(post)}, {period(post)}
              </p>
              <p className="text-[0.95rem] text-ink/80">
                {POST[post.standing!].label}. {post.counts === null ? "Not marked, so it counts." : post.counts ? "Marked as public office." : "Marked as not public office."}
                {disputed.has(post.id) && post.standing !== "disputed" && " Another document gives different dates."}
              </p>
              <div className="mt-2">
                <Quote post={post} page={page} />
              </div>
            </li>
          ))}
        </ul>

        <h2 className="mt-8 text-xl font-semibold">Documents read</h2>
        <ul className="mt-2 list-disc pl-5">
          {page.documents.map((d) => (
            <li key={d.id}>
              {d.title}, added {say(d.added.slice(0, 10))}
              {d.unread > 0 && " (not read in full)"}
            </li>
          ))}
        </ul>
        <p className="mt-8 text-[0.95rem] text-ink/75">
          Posts and dates were found by a language model and checked against the day by Graise. The marks and the decision are the analyst’s.
        </p>
      </article>
    </div>
  );
}
