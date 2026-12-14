import { useState } from "react";
import example from "../../../demo/example.txt?raw";
import { Button } from "@/components/ui/button";

const field = "mt-2 block w-full rounded-2xl bg-white px-4 py-3 text-lg ring-1 ring-ink/20";
const MOST = 60000;

type Props = { customer?: string; onRead: (name: string, title: string, text: string) => Promise<void> };

/** Name, source and text of a document. Without a customer it also asks for the name. */
export function DocumentForm({ customer, onRead }: Props) {
  const [name, setName] = useState("");
  const [title, setTitle] = useState("");
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");

  async function read() {
    setBusy(true);
    setError("");
    try {
      await onRead(name, title, text);
    } catch (e) {
      setError((e as Error).message);
      setBusy(false);
    }
  }

  return (
    <form
      className="max-w-3xl space-y-6"
      onSubmit={(e) => {
        e.preventDefault();
        read();
      }}
    >
      {!customer && (
        <label className="block font-semibold">
          Customer’s full name
          <input className={field} required maxLength={120} value={name} onChange={(e) => setName(e.target.value)} />
        </label>
      )}
      <label className="block font-semibold">
        Where the document comes from
        <input
          className={field}
          required
          maxLength={160}
          placeholder="For example: parliament register, 3 May 2026"
          value={title}
          onChange={(e) => setTitle(e.target.value)}
        />
      </label>
      <div>
        <label className="block font-semibold">
          Text about {customer ?? "this person"}
          <textarea className={`${field} min-h-56 leading-relaxed`} required value={text} onChange={(e) => setText(e.target.value)} />
        </label>
        <p className={`mt-2 text-[0.95rem] ${text.length > MOST ? "font-medium text-recent" : "text-ink/75"}`}>
          {text.length.toLocaleString("en")} of at most {MOST.toLocaleString("en")} characters. The text is sent to the language model set in .env.
        </p>
      </div>
      <div className="flex flex-wrap items-center gap-3">
        <Button type="submit" disabled={busy || text.length > MOST}>
          {busy ? "Reading the document…" : "Read the document"}
        </Button>
        <Button asChild variant="quiet" size="sm" className="focus-within:outline-3 focus-within:outline-steel">
          <label>
            Open a .txt file
            <input
              type="file"
              accept=".txt,text/plain"
              className="sr-only"
              onChange={async (e) => {
                const file = e.target.files?.[0];
                if (!file) return;
                setText(await file.text());
                if (!title) setTitle(file.name);
              }}
            />
          </label>
        </Button>
        {!customer && (
          <Button
            type="button"
            variant="quiet"
            size="sm"
            onClick={() => {
              setName("Mara Ellison");
              setTitle("Invented example");
              setText(example.trim());
            }}
          >
            Use an example, no key needed
          </Button>
        )}
      </div>
      {error && (
        <p role="alert" className="max-w-[65ch] rounded-2xl bg-white px-5 py-4 ring-1 ring-recent/40">
          {error}
        </p>
      )}
    </form>
  );
}
