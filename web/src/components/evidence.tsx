import type { Check, Person } from "@/lib/api";
import { OPEN, period } from "@/lib/dates";
import { cn } from "@/lib/utils";
import { STATUS, around, tidy } from "@/lib/words";

const ARTICLE_45 = "https://www.springlex.eu/en/packages/aml/amlr-regulation/article-45/";

export function Evidence({ person, check }: { person: Person; check: Check }) {
  return (
    <div>
      {check.verdict === "recent" && (
        <p className="mt-4 max-w-[65ch] text-lg">
          If it was a prominent public post, EU rules keep the extra checks going for at least 12 months after the person
          leaves it (
          <a className="underline underline-offset-4" href={ARTICLE_45}>
            Regulation 2024/1624, Article 45
          </a>
          ).
        </p>
      )}
      {check.verdict === "none" && (
        <p className="mt-4 max-w-[65ch] text-lg">
          No dated post covers this day or ended in the 12 months before it. That is not proof that {person.name} held
          none: the source may leave it out.
        </p>
      )}
      <ul className="mt-8 space-y-8">
        {check.roles.map((role) => {
          const [before, name, after] = around(role);
          const dated = [role.start, role.end].some((d) => d !== OPEN && role.source.includes(d.slice(0, 4)));
          return (
            <li key={role.id}>
              <p className={cn("font-semibold", STATUS[role.status].text)}>{STATUS[role.status].label}</p>
              {/* the path through the graph: person, dated relation, role */}
              <p className="mt-2 flex flex-wrap items-center gap-y-2 text-[1.05rem]">
                <span className="rounded-2xl bg-white px-4 py-2 font-semibold ring-1 ring-ink/10">{person.name}</span>
                <span className="h-px w-4 bg-ink/40" aria-hidden />
                <span className="px-2 text-ink/75">held, {period(role)}</span>
                <span className="h-px w-4 bg-ink/40" aria-hidden />
                <span className="rounded-2xl bg-white px-4 py-2 font-semibold ring-1 ring-ink/10">{tidy(role.value)}</span>
              </p>
              {role.source ? (
                <blockquote className="mt-3 max-w-[68ch] leading-relaxed text-ink/85">
                  “{tidy(before)}
                  {name && <mark className="rounded-md bg-rose/30 px-1 text-ink">{tidy(name)}</mark>}
                  {tidy(after)}”{" "}
                  <a className="whitespace-nowrap underline underline-offset-4" href={person.url}>
                    Wikipedia
                  </a>
                  {!dated && <span className="mt-1 block text-ink/75">This sentence names the post, not its dates. Check them on the page.</span>}
                </blockquote>
              ) : (
                <p className="mt-3 max-w-[68ch] text-ink/85">
                  No single sentence contains this wording, so check it{" "}
                  <a className="underline underline-offset-4" href={person.url}>
                    on the page
                  </a>
                  .
                </p>
              )}
            </li>
          );
        })}
      </ul>
    </div>
  );
}
