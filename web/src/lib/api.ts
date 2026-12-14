export type PostStanding = "held" | "disputed" | "unclear" | "open" | "recent" | "past" | null;
export type Standing = "in_office" | "unclear" | "recent" | "past" | "none";
export type Why = "disputed" | "imprecise" | "open" | "not_public" | null;

export type Period = { start: string; end: string }; // YYYY, YYYY-MM, YYYY-MM-DD, or ".." when the source does not say
export type Kind = "HELD_POSITION" | "MEMBER_OF" | "EMPLOYED_BY";

export type Post = Period & {
  id: string;
  kind: Kind;
  value: string;
  quote: string;
  dated: boolean; // whether the quote gives the dates
  document: string;
  standing: PostStanding;
  counts: boolean | null; // the analyst's mark
};

export type Doc = { id: string; title: string; text?: string; unread: number; added: string };
export type Outcome = "clear" | "keep";
export type Decision = {
  id: number;
  made: string;
  date: string;
  outcome: Outcome;
  note: string;
  analyst: string;
  stale: boolean; // documents or marks changed after it was made
};

/** A customer as of a day. A decision keeps the one it was made on. */
export type Page = {
  id: string;
  name: string;
  sample: boolean;
  date: string;
  standing: Standing;
  why: Why;
  until: string | null;
  documents: Doc[];
  posts: Post[];
  rests_on: string[];
  to_mark: string[];
  disputes: [string, string][];
  fingerprint: string;
};
export type CaseFile = Decision & { page: Page };
export type Customer = Page & { decisions: CaseFile[]; ms: number | null; saved: boolean };

export type Row = Pick<Page, "id" | "name" | "sample" | "standing" | "why" | "until" | "fingerprint"> & {
  post: (Period & { kind: Kind; value: string }) | null;
  posts: (Period & { id: string; standing: PostStanding; counts: boolean | null })[];
  to_mark: number;
  disputes: number;
  decision: Decision | null;
};
export type List = { customers: Row[]; ms: number | null; saved: boolean; date: string };

/**
 * The online copy stores nothing, so there a visitor's marks and decisions stay in this browser.
 * With `make demo` this store stays empty and the server keeps them.
 */
type Local = { marks: Record<string, boolean>; decisions: Record<string, CaseFile[]> };
const KEY = "graise";

function local(): Local {
  try {
    return { marks: {}, decisions: {}, ...JSON.parse(localStorage.getItem(KEY) ?? "{}") };
  } catch {
    return { marks: {}, decisions: {} };
  }
}
const save = (change: Local) => localStorage.setItem(KEY, JSON.stringify(change));

async function reply<T>(request: Promise<Response>): Promise<T> {
  const got = await request.catch((error) => {
    if (error.name === "AbortError") throw error;
    throw new Error("Graise is not answering. If you run it yourself, start it with make demo.");
  });
  const body = await got.json().catch(() => ({}));
  if (!got.ok) throw new Error(body.error ?? `Graise answered with error ${got.status}.`);
  return body;
}

function get<T>(path: string, asked: Record<string, string>, signal?: AbortSignal): Promise<T> {
  const marks = Object.entries(local().marks);
  const side = (counts: boolean) => marks.flatMap(([id, mark]) => (mark === counts ? [id] : [])).join(",");
  const query = new URLSearchParams(asked);
  if (marks.length) {
    query.set("yes", side(true));
    query.set("no", side(false));
  }
  return reply<T>(fetch(`/api/${path}?${query}`, { signal }));
}

const kept = (id: string, fingerprint: string): CaseFile[] =>
  (local().decisions[id] ?? []).map((d) => ({ ...d, stale: d.page.fingerprint !== fingerprint }));

export async function getList(date: string, signal?: AbortSignal): Promise<List> {
  const list = await get<List>("desk", { date }, signal);
  if (list.saved) for (const row of list.customers) row.decision = kept(row.id, row.fingerprint)[0] ?? null;
  return list;
}

export async function getCustomer(id: string, date: string, signal?: AbortSignal): Promise<Customer> {
  const page = await get<Customer>("customer", { id, date }, signal);
  return page.saved ? { ...page, decisions: kept(id, page.fingerprint) } : page;
}

const post = <T>(action: string, body: object) =>
  reply<T>(fetch(`/api/${action}`, { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body) }));

export async function mark(page: Customer, id: string, counts: boolean | null) {
  if (!page.saved) return post("mark", { customer: page.id, post: id, counts });
  const store = local();
  if (counts === null) delete store.marks[id];
  else store.marks[id] = counts;
  save(store);
}

export async function decide(page: Customer, outcome: Outcome, note: string, analyst: string) {
  if (!page.saved) return post("decide", { customer: page.id, date: page.date, outcome, note, analyst });
  const store = local();
  const { decisions: _, ms: __, saved: ___, ...seen } = page;
  const made = new Date().toISOString();
  const entry = { id: Date.now(), made, date: page.date, outcome, note, analyst, stale: false, page: seen };
  store.decisions[page.id] = [entry, ...(store.decisions[page.id] ?? [])];
  save(store);
}

export type Added = { customer: string; posts: number; unread: number };
export const addCustomer = (name: string, title: string, text: string) => post<Added>("add-customer", { name, title, text });
export const addDocument = (customer: string, title: string, text: string) => post<Added>("add-document", { customer, title, text });
export const removeDocument = (customer: string, document: string) => post("remove-document", { customer, document });
export const removeCustomer = (customer: string) => post("remove-customer", { customer });
