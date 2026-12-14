import { fromYear, say, toYear } from "@/lib/dates";

type Props = { date: string; min: number; max: number; onDate: (date: string) => void; label: string };

/** The chosen day as a line across the bars behind it. Drag it, or use the arrow keys, to check another day. */
export function DayLine({ date, min, max, onDate, label }: Props) {
  const now = toYear(date);
  const at = ((now - min) / (max - min)) * 100;
  return (
    <>
      <div aria-hidden className="pointer-events-none absolute inset-y-0 z-10" style={{ left: `${at}%` }}>
        <span className="absolute top-9 bottom-0 -ml-px w-0.5 rounded-full bg-ink" />
        <span
          className="absolute top-0 rounded-2xl bg-ink px-3.5 py-2 text-[0.95rem] font-semibold whitespace-nowrap text-paper shadow-[0_8px_20px_-8px_var(--color-ink)]"
          style={{ transform: `translateX(-${at}%)` }}
        >
          {say(date)}
        </span>
      </div>
      <input
        type="range"
        aria-label={label}
        aria-valuetext={say(date)}
        className="date-line absolute inset-0 z-20 h-full w-full rounded-2xl"
        min={min}
        max={max}
        step={1 / 12}
        value={now}
        onChange={(e) => onDate(fromYear(Number(e.target.value) + 0.001))}
      />
    </>
  );
}

export function Years({ years, min, max }: { years: number[]; min: number; max: number }) {
  return (
    <div aria-hidden className="relative h-6 text-sm text-ink/65 tabular-nums">
      {years.map((year) => (
        <span key={year} className="absolute -translate-x-1/2" style={{ left: `${((year - min) / (max - min)) * 100}%` }}>
          {year}
        </span>
      ))}
    </div>
  );
}
