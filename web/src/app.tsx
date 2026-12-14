import { useEffect, useState } from "react";
import { AddCustomer } from "@/components/add-customer";
import { CaseFile } from "@/components/case-file";
import { Customer } from "@/components/customer";
import { CustomerList } from "@/components/customer-list";
import { Trust } from "@/components/trust";
import { Button } from "@/components/ui/button";
import { today } from "@/lib/dates";

/** The page is in the address after "#/", so the back button and links work without a server. */
function useRoute(): string[] {
  const [hash, setHash] = useState(location.hash);
  useEffect(() => {
    const changed = () => setHash(location.hash);
    addEventListener("hashchange", changed);
    return () => removeEventListener("hashchange", changed);
  }, []);
  return hash.startsWith("#/") ? hash.slice(2).split("/").map(decodeURIComponent) : [hash.slice(1)];
}

export function App() {
  const [view, id, decision] = useRoute();
  const [date, setDate] = useState(today);
  const inside = view === "customer" || view === "case" || view === "add";

  useEffect(() => {
    if (view === "trust") document.getElementById("trust")?.scrollIntoView();
    else window.scrollTo({ top: 0, behavior: "instant" });
  }, [view, id, decision]);

  return (
    <>
      <header className="fixed inset-x-0 top-4 z-30 mx-auto flex w-[min(92vw,46rem)] items-center justify-between rounded-3xl bg-white/90 py-2 pr-2 pl-5 shadow-[0_16px_40px_-24px_var(--color-ink)] ring-1 ring-ink/10 backdrop-blur-md print:hidden">
        <a href="#/" className="rounded-xl text-xl font-bold tracking-tight">
          Graise
        </a>
        <nav className="flex items-center gap-1">
          <a href="#trust" className="flex min-h-11 items-center rounded-2xl px-3 font-medium hover:bg-ink/[0.06] sm:px-4">
            Why trust it
          </a>
          <Button asChild size="sm">
            <a href="#/add">Add a customer</a>
          </Button>
        </nav>
      </header>
      <main>
        {view === "customer" && <Customer key={id} id={id} date={date} onDate={setDate} />}
        {view === "case" && <CaseFile key={decision} id={id} decision={decision} />}
        {view === "add" && <AddCustomer />}
        {!inside && (
          <>
            <CustomerList date={date} onDate={setDate} />
            <Trust />
          </>
        )}
      </main>
      <footer className="mx-auto w-full max-w-6xl px-5 pb-16 text-[0.95rem] text-ink/75 print:hidden">
        <p className="max-w-[72ch]">
          Graise supports a decision and does not make one. It knows only what the documents you add say, so a missing post is
          not proof that there was none.
        </p>
      </footer>
    </>
  );
}
