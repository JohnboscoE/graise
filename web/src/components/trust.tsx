import { Explainer } from "@/components/explainer";
import results from "@/results.json";

const REPO = "https://github.com/JohnboscoE/graise";

export function Trust() {
  return (
    <>
      <section className="mx-auto grid w-full max-w-6xl items-center gap-x-14 gap-y-10 px-5 py-20 lg:grid-cols-[minmax(0,1fr)_minmax(0,1.15fr)]">
        <div>
          <h2 className="text-3xl font-semibold tracking-tight">How it knows</h2>
          <p className="mt-4 max-w-[50ch] text-lg leading-relaxed text-ink/85">
            Most search tools look for text that resembles the question. “2001” does not resemble “1997 to 2006”, so they can
            find the right person and still give the wrong year. Graise stores every post with its first and last day in HydraDB, and compares dates.
          </p>
        </div>
        <Explainer />
      </section>

      <section id="trust" className="mx-auto w-full max-w-6xl px-5 pb-24">
        <h2 className="text-3xl font-semibold tracking-tight">Why trust it</h2>
        <p className="mt-3 max-w-[68ch] text-lg text-ink/85">
          We tested the engine behind this list against vector RAG, the usual way to search documents, on {results.questions} questions
          about dated facts from {results.pages} Wikipedia pages. Both used the same pages and the same language model. The test plan
          was fixed beforehand and it was run once.
        </p>
        <table className="mt-6 w-full max-w-3xl text-left text-lg">
          <thead>
            <tr className="text-base text-ink/75">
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
        <p className="mt-5 max-w-[68ch] text-ink/85">
          Graise loses where the benchmark says there is no answer: it answered 14 of those 31 questions, 8 of them from a fact with
          no recorded end. In this list such a post is shown as unclear, and you decide.{" "}
          <a className="underline underline-offset-4" href={`${REPO}/blob/main/results/test/summary.md`}>
            Every number and its range
          </a>
        </p>
      </section>
    </>
  );
}
