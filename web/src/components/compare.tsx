import type { Person } from "@/lib/api";
import { tidy } from "@/lib/words";

function Reply({ text, correct }: { text: string; correct: boolean }) {
  return (
    <>
      <span className="block">{text ? tidy(text) : "No answer"}</span>
      <span className={correct ? "font-semibold text-held" : "font-semibold text-recent"}>{correct ? "Match" : "No match"}</span>
    </>
  );
}

export function Compare({ person }: { person: Person }) {
  return (
    <section className="mt-24">
      <h2 className="text-3xl font-semibold tracking-tight">Benchmark questions about {person.name}</h2>
      <p className="mt-3 max-w-[68ch] text-ink/80">
        Recorded answers to practice questions from both systems, given the same pages and the same language model. “Match” means the wording is
        the same as the benchmark’s answer, so a right answer worded differently counts as no match.
      </p>
      <div className="mt-6 overflow-x-auto rounded-3xl bg-white ring-1 ring-ink/10">
        <table className="w-full min-w-[46rem] text-left text-[0.95rem]">
          <thead>
            <tr className="text-ink/70">
              {["Question", "Benchmark’s answer", "Vector RAG", "Graise"].map((h) => (
                <th key={h} scope="col" className="px-5 pt-5 pb-2 font-medium">
                  {h}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {person.questions.map((q, i) => (
              <tr key={i} className="border-t border-ink/10 align-top">
                <td className="max-w-[18rem] px-5 py-4">{q.question}</td>
                <td className="px-5 py-4">{q.expected.length ? tidy(q.expected.join(", or ")) : "No answer"}</td>
                <td className="px-5 py-4">
                  <Reply text={q.rag} correct={q.rag_correct} />
                </td>
                <td className="px-5 py-4">
                  <Reply text={q.graise} correct={q.graise_correct} />
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </section>
  );
}
