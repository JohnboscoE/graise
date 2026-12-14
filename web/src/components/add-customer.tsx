import { useEffect, useState } from "react";
import { DocumentForm } from "@/components/document-form";
import { addCustomer, getList } from "@/lib/api";
import { today } from "@/lib/dates";

export function AddCustomer() {
  const [saved, setSaved] = useState(false);
  useEffect(() => {
    getList(today()).then((list) => setSaved(list.saved), () => {});
  }, []);

  return (
    <div className="mx-auto min-h-[80svh] w-full max-w-5xl px-5 pt-32 pb-24">
      <a href="#/" className="inline-flex min-h-11 items-center font-medium underline underline-offset-4">
        All customers
      </a>
      <h1 className="mt-3 text-[clamp(2.2rem,5vw,3.4rem)] leading-tight font-semibold tracking-[-0.035em]">Add a customer</h1>
      {saved ? (
        <div className="mt-5 max-w-[62ch] space-y-4 text-xl leading-relaxed text-ink/85">
          <p>This public copy cannot read new documents, because its host cannot keep HydraDB running. Graise on your own computer can:</p>
          <pre className="overflow-x-auto rounded-2xl bg-white p-5 text-base ring-1 ring-ink/10">
            git clone https://github.com/JohnboscoE/graise{"\n"}cd graise{"\n"}make demo
          </pre>
          <p className="text-lg">It needs Linux or WSL. An example document works without a model key.</p>
        </div>
      ) : (
        <>
          <p className="mt-4 mb-10 max-w-[62ch] text-xl leading-relaxed text-ink/85">
            Start with one document. Graise finds the posts in it, with their dates and the sentence behind each. You can add more documents afterwards.
          </p>
          <DocumentForm
            onRead={async (name, title, text) => {
              const added = await addCustomer(name, title, text);
              location.hash = `#/customer/${encodeURIComponent(added.customer)}`;
            }}
          />
        </>
      )}
    </div>
  );
}
