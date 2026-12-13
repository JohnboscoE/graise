export type Status = "held" | "unclear" | "open" | "recent";

export type Role = {
  id: string;
  value: string;
  start: string; // YYYY, YYYY-MM, YYYY-MM-DD, or ".." when the source does not say
  end: string;
  low: number;
  high: number;
  source: string;
};

export type Question = {
  question: string;
  expected: string[];
  rag: string;
  graise: string;
  rag_correct: boolean;
  graise_correct: boolean;
};

export type Person = { id: string; name: string; url: string; roles: Role[]; questions: Question[] };

export type Check = { verdict: Status | "none"; roles: (Role & { status: Status })[]; ms: number | null };

async function get<T>(path: string, signal?: AbortSignal): Promise<T> {
  const reply = await fetch(path, { signal });
  if (!reply.ok) throw new Error(`${path} answered ${reply.status}`);
  return reply.json();
}

export const getPeople = () => get<Person[]>("/api/people");

export const getCheck = (person: string, date: string, signal: AbortSignal) =>
  get<Check>(`/api/check?person=${encodeURIComponent(person)}&date=${date}`, signal);
