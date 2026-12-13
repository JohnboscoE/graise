import { useEffect, useState } from "react";
import { MONTHS, isDate } from "@/lib/dates";

/** Day, month by name, year. A browser date box shows 04/12/2007, which is two different days depending on country. */
export function DayField({ date, onDate, className }: { date: string; onDate: (date: string) => void; className: string }) {
  const [parts, setParts] = useState(() => date.split("-"));
  const [year, month, day] = parts;
  const typed = `${year.padStart(4, "0")}-${month}-${day.padStart(2, "0")}`;
  const wrong = !isDate(typed);

  useEffect(() => setParts(date.split("-")), [date]);

  function change(next: string[]) {
    setParts(next);
    const value = `${next[0]}-${next[1]}-${next[2].padStart(2, "0")}`;
    if (isDate(value)) onDate(value);
  }
  const digits = (text: string, most: number) => text.replace(/\D/g, "").slice(0, most);
  const box = "bg-transparent rounded-xl outline-offset-0";

  return (
    <span role="group" aria-label="Date" className={`${className} relative inline-flex items-center gap-x-[0.28em]`}>
      <input
        aria-label="Day"
        aria-invalid={wrong}
        inputMode="numeric"
        required
        className={`${box} w-[1.45em] text-center leading-none`}
        value={String(Number(day) || day)}
        onChange={(e) => change([year, month, digits(e.target.value, 2)])}
      />
      <select
        aria-label="Month"
        className={`${box} fit cursor-pointer appearance-none leading-[1.25]`}
        value={month}
        onChange={(e) => change([year, e.target.value, day])}
      >
        {MONTHS.map((name, i) => (
          <option key={name} value={String(i + 1).padStart(2, "0")} className="text-lg">
            {name}
          </option>
        ))}
      </select>
      <input
        aria-label="Year"
        aria-invalid={wrong}
        inputMode="numeric"
        required
        className={`${box} w-[2.6em] leading-none`}
        value={year}
        onChange={(e) => change([digits(e.target.value, 4), month, day])}
      />
      {wrong && (
        <span role="alert" className="absolute top-full left-3 mt-1.5 text-base font-medium tracking-normal text-recent">
          That day does not exist. Check the day and year.
        </span>
      )}
    </span>
  );
}
