import { AnimatePresence, LayoutGroup, motion, useInView, useReducedMotion } from "framer-motion";
import { useEffect, useRef, useState } from "react";
import { toYear } from "@/lib/dates";
import { cn } from "@/lib/utils";

/**
 * What Graise does, on one real example. The dates marked in the sentence become the bar on the timeline.
 * Facts and answer are the demo's own: ask it about Joan Clos on 1 May 2001.
 */
const STEPS = [
  { name: "Read", text: "A language model finds the posts in a text, with their dates.", ms: 4200 },
  { name: "Store", text: "HydraDB keeps each post as a link from the person, with a start and an end.", ms: 4400 },
  { name: "Ask", text: "You name a person and a day. The sentence never mentions 2001.", ms: 4200 },
  { name: "Answer", text: "That day falls between the two dates, so the answer is yes, with the sentence it came from.", ms: 6500 },
];
const LAST = STEPS.length - 1;

const POSTS = [
  { name: "mayor of Barcelona", start: "1997-09", end: "2006-09" },
  { name: "Minister of Industry, Tourism and Trade", start: "2006-09", end: "2008-07" },
  { name: "Spanish Ambassador in Turkey and Azerbaijan", start: "2008-07", end: "2010-10-18" },
];
const FROM = 1994;
const TO = 2012;
const at = (year: number) => `${((year - FROM) / (TO - FROM)) * 100}%`;
const DAY = at(toYear("2001-05-01"));

const glide = { duration: 1.1, ease: [0.65, 0, 0.2, 1] } as const;

function Words({ step }: { step: number }) {
  if (step < 2)
    return (
      <p className="text-[1.15rem] leading-[1.75] sm:text-[1.3rem]">
        “Joan Clos … is a Spanish politician who was{" "}
        <mark className="rounded-md bg-rose/30 box-decoration-clone px-1 py-0.5 text-ink">mayor of Barcelona</mark>, Spain from{" "}
        <span className="relative inline-block leading-snug">
          {step === 0 && (
            <motion.span
              layoutId="dates"
              className="absolute -inset-x-1 inset-y-0 bg-steel/45"
              style={{ borderRadius: 8 }}
              initial={{ opacity: 0 }}
              animate={{ opacity: 1 }}
              transition={{ ...glide, opacity: { delay: 0.9, duration: 0.5 } }}
            />
          )}
          <span className="relative">September 1997 to September 2006</span>
        </span>
        .”
      </p>
    );
  return (
    <div>
      <p className={cn("font-semibold tracking-tight transition-[font-size] duration-300", step === 2 ? "text-[1.5rem] leading-snug sm:text-[1.8rem]" : "text-[1.1rem]")}>
        Did Joan Clos hold a post on <span className="whitespace-nowrap">1 May 2001?</span>
      </p>
      {step === LAST && (
        <motion.div initial={{ opacity: 0 }} animate={{ opacity: 1 }} transition={{ delay: 0.5, duration: 0.4 }}>
          <p className="mt-1 text-[1.5rem] leading-snug font-semibold tracking-tight text-held sm:text-[1.8rem]">Yes, as mayor of Barcelona.</p>
          <p className="mt-1.5 leading-normal text-ink/80">“… mayor of Barcelona, Spain from September 1997 to September 2006.” Wikipedia</p>
        </motion.div>
      )}
    </div>
  );
}

function Stage({ step }: { step: number }) {
  return (
    <div aria-hidden>
      <div className="min-h-[13rem] sm:min-h-[9rem]">
        <AnimatePresence mode="popLayout" initial={false}>
          <motion.div key={step < 2 ? "text" : "question"} initial={{ opacity: 0 }} animate={{ opacity: 1 }} exit={{ opacity: 0 }} transition={{ duration: 0.35 }}>
            <Words step={step} />
          </motion.div>
        </AnimatePresence>
      </div>

      <div className="relative mt-4 pt-11">
        <ol className="space-y-3">
          {POSTS.map((post, i) => {
            const bar = { left: at(toYear(post.start)), right: `calc(100% - ${at(toYear(post.end, true))})` };
            const hit = step === LAST && i === 0;
            return (
              <li key={post.name}>
                <motion.p
                  className={cn("relative z-10 w-fit bg-white pr-2 text-[0.95rem]", hit ? "font-semibold" : "text-ink/75")}
                  animate={{ opacity: step ? 1 : 0 }}
                  transition={{ delay: step === 1 ? 0.6 + i * 0.45 : 0, duration: 0.4 }}
                >
                  {post.name}
                </motion.p>
                <div className="relative mt-1.5 h-3 rounded-full bg-ink/[0.06]">
                  {i === 0
                    ? step > 0 && (
                        <motion.span
                          layoutId="dates"
                          className={cn("absolute inset-y-0 transition-colors delay-300 duration-300", hit ? "bg-held" : "bg-steel")}
                          style={{ ...bar, borderRadius: 8 }}
                          transition={glide}
                        />
                      )
                    : (
                        <motion.span
                          className="absolute inset-y-0 origin-left rounded-full bg-steel"
                          style={bar}
                          initial={false}
                          animate={{ scaleX: step ? 1 : 0 }}
                          transition={{ delay: step === 1 ? 0.8 + i * 0.45 : 0, duration: 0.5 }}
                        />
                      )}
                </div>
              </li>
            );
          })}
        </ol>

        <motion.div
          className="pointer-events-none absolute inset-y-0 z-[5]"
          initial={false}
          animate={{ left: step < 2 ? "15%" : DAY, opacity: step < 2 ? 0 : 1 }}
          transition={{ left: step === 2 ? { ...glide, delay: 0.3, duration: 1.5 } : { duration: 0 }, opacity: { duration: 0.3 } }}
        >
          <span className="absolute top-8 bottom-0 -ml-px w-0.5 rounded-full bg-ink" />
          <span className="absolute top-0 -translate-x-1/2 rounded-2xl bg-ink px-3 py-1.5 text-[0.95rem] font-semibold whitespace-nowrap text-paper">
            1 May 2001
          </span>
        </motion.div>
      </div>

      <div className="relative mt-2 h-6 text-sm text-ink/65 tabular-nums">
        {[1995, 2000, 2005, 2010].map((year) => (
          <span key={year} className="absolute -translate-x-1/2" style={{ left: at(year) }}>
            {year}
          </span>
        ))}
      </div>
    </div>
  );
}

export function Explainer() {
  const still = useReducedMotion();
  const box = useRef<HTMLDivElement>(null);
  const seen = useInView(box, { amount: 0.35 });
  const [step, setStep] = useState(0);
  const [round, setRound] = useState(0);
  const [paused, setPaused] = useState(false);
  const playing = !still && !paused;

  // Someone who asked for less motion gets the finished picture, and can still step through it.
  useEffect(() => {
    if (still) setStep(LAST);
  }, [still]);

  useEffect(() => {
    if (!playing || !seen) return;
    const timer = setTimeout(() => {
      setStep(step === LAST ? 0 : step + 1);
      if (step === LAST) setRound(round + 1);
    }, STEPS[step].ms);
    return () => clearTimeout(timer);
  }, [playing, seen, step, round]);

  return (
    <div ref={box} role="group" aria-label="How Graise works" className="rounded-[2rem] bg-white p-5 shadow-[0_30px_70px_-45px_var(--color-ink)] ring-1 ring-ink/10 sm:p-8">
      <p className="sr-only">
        Example: a text says Joan Clos was mayor of Barcelona from September 1997 to September 2006. Graise stores that post with
        its dates. Asked whether Joan Clos held a post on 1 May 2001, it answers yes and shows the sentence.
      </p>
      <LayoutGroup id={`round-${round}`}>
        <Stage key={round} step={step} />
      </LayoutGroup>

      <div className="mt-5 flex items-center justify-between border-t border-ink/10 pt-4">
        <ol className="-ml-2 flex">
          {STEPS.map((s, i) => (
            <li key={s.name}>
              <button
                type="button"
                aria-current={i === step ? "step" : undefined}
                onClick={() => {
                  setStep(i);
                  setPaused(true);
                }}
                className={cn(
                  "min-h-11 cursor-pointer rounded-2xl px-2.5 font-semibold transition-colors sm:px-3.5",
                  i === step ? "bg-ink text-paper" : "text-ink/70 hover:bg-ink/[0.06]",
                )}
              >
                {s.name}
              </button>
            </li>
          ))}
        </ol>
        {!still && (
          <button
            type="button"
            aria-label={paused ? "Play the animation" : "Pause the animation"}
            onClick={() => setPaused(!paused)}
            className="grid size-11 cursor-pointer place-items-center rounded-2xl text-ink/75 hover:bg-ink/[0.06]"
          >
            <svg aria-hidden viewBox="0 0 16 16" className="size-4 fill-current">
              {paused ? <path d="M4 2.6v10.8a1 1 0 0 0 1.5.86l9-5.4a1 1 0 0 0 0-1.72l-9-5.4A1 1 0 0 0 4 2.6Z" /> : <path d="M4 2h2.4v12H4zM9.6 2H12v12H9.6z" />}
            </svg>
          </button>
        )}
      </div>
      <p className="mt-2 min-h-[4.9rem] sm:min-h-[3.4rem] max-w-[60ch] leading-relaxed text-ink/85">{STEPS[step].text}</p>
    </div>
  );
}
