export type Run = {
  id: string;
  agent: string;
  created: string;
  context: string;
  title: string;
  action: string;
  message: string;
  ticket: { id: string; message: string; carrier: string };
  evidence: string;
  labels: number;
  tool: string | null;
  lesson: string | null;
  calls: number;
  latency: number;
  tokens: number | null;
  trace: {
    title: string;
    detail: string;
    actor: string;
    elapsed: number;
    time: string;
  }[];
};
export type Lesson = {
  id: string;
  carrier: string;
  tool: string;
  source: string;
  state: string;
  version: number;
  text: string;
  tests: { name: string; observation: string; passed: boolean }[];
};
export type Pair = {
  id: string;
  created: string;
  choices: string[];
  runs: Run[];
};
export type Metric = {
  n: number;
  correct: number;
  latency: number;
  calls: number;
  steps: number;
  duplicates: number;
  unnecessary: number;
  tokens: number | null;
};
export type Workspace = {
  pair: Pair | null;
  history: Run[];
  library: Lesson[];
  reviews: {
    id: string;
    lesson: string;
    ticket: string;
    state: string;
    reason: string;
  }[];
  inbox: { id: string; carrier: string; message: string; run: string | null }[];
  carriers: string[];
  tools: string[];
  scenarios: Record<string, string>;
  context: string;
  database: string;
  model: string;
  handoff: {
    created: string;
    context: string;
    rows: {
      agent: string;
      lesson: string | null;
      calls: number;
      action: string;
      steps: number;
      tokens: number | null;
      latency: number;
      checks: string[];
    }[];
  } | null;
  benchmark: {
    metrics: Record<string, Metric>;
    created: string;
    context: string;
    versions: string[];
    coverage?: {
      carriers: string[];
      calls: number;
      correct: number;
      n: number;
      duplicates: number;
    }[];
  } | null;
};
export const readable = (s: string) => s.replaceAll("_", " ");
export const time = (s: string) =>
  new Date(s).toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });
export type Submit = (
  route: string,
  data?: object,
  after?: (result: any) => void,
) => Promise<void>;
