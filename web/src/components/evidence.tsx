import type { Page, Post } from "@/lib/api";
import { period } from "@/lib/dates";
import { cn } from "@/lib/utils";
import { POST, around, link, title } from "@/lib/words";

export function Quote({ post, page }: { post: Post; page: Page }) {
  const [before, name, after] = around(post);
  const source = page.documents.find((d) => d.id === post.document)?.title ?? "Removed document";
  if (!post.quote) return <p className="text-ink/85">No single sentence names this post. Check it in: {source}.</p>;
  return (
    <blockquote className="max-w-[68ch] leading-relaxed text-ink/85">
      “{before}
      {name && <mark className="rounded-md bg-rose/30 px-1 text-ink">{name}</mark>}
      {after}” <cite className="block text-[0.95rem] text-ink/75 not-italic">{source}</cite>
      {!post.dated && <span className="block text-[0.95rem] text-unclear">This sentence names the post, not its dates. Check them in the document.</span>}
    </blockquote>
  );
}

const CHOICES = [
  { counts: true, label: "Public office" },
  { counts: false, label: "Not public office" },
];

type Props = { post: Post; page: Page; busy: boolean; onMark: (counts: boolean | null) => void };

export function PostCard({ post, page, busy, onMark }: Props) {
  const standing = post.standing && POST[post.standing];
  return (
    <li className="border-t border-ink/12 py-6">
      <p className={cn("font-semibold", standing ? standing.text : "text-ink/75")}>{standing ? standing.label : "Begins later"}</p>
      <div className="mt-2 flex flex-wrap items-start justify-between gap-x-8 gap-y-4">
        {/* the path through the graph: person, dated relation, post */}
        <p className="flex flex-wrap items-center gap-y-2 text-[1.05rem]">
          <span className="rounded-2xl bg-white px-4 py-2 font-semibold ring-1 ring-ink/10">{page.name}</span>
          <span className="h-px w-4 bg-ink/40" aria-hidden />
          <span className="px-2 text-ink/75">
            {link(post)}, {period(post)}
          </span>
          <span className="h-px w-4 bg-ink/40" aria-hidden />
          <span className="rounded-2xl bg-white px-4 py-2 font-semibold ring-1 ring-ink/10">{post.value}</span>
        </p>
        <div role="group" aria-label={`Does this count: ${title(post)}`} className="flex rounded-2xl bg-ink/[0.06] p-1">
          {CHOICES.map(({ counts, label }) => (
            <button
              key={label}
              type="button"
              disabled={busy}
              aria-pressed={post.counts === counts}
              onClick={() => onMark(post.counts === counts ? null : counts)}
              className={cn(
                "min-h-11 cursor-pointer rounded-xl px-4 text-[0.95rem] font-semibold transition-colors",
                post.counts === counts ? "bg-ink text-paper" : "text-ink/80 hover:bg-white",
              )}
            >
              {label}
            </button>
          ))}
        </div>
      </div>
      <div className="mt-3">
        <Quote post={post} page={page} />
      </div>
    </li>
  );
}
