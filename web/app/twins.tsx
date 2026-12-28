import { useState } from "react";
import {
  ArrowRight,
  Bot,
  Check,
  ChevronDown,
  Clock3,
  FileCheck2,
  LoaderCircle,
  PackageCheck,
  Play,
  RefreshCcw,
  RotateCcw,
  ScanLine,
  Share2,
  ShieldAlert,
  Ticket,
  Workflow,
} from "lucide-react";
import { Button } from "../components/ui";
import { readable, type Run, type Workspace, type Submit } from "./types";

function Receipt({ run, show }: { run: Run; show: () => void }) {
  const Icon =
    {
      recover: FileCheck2,
      retry: RefreshCcw,
      wait: Clock3,
      escalate: ShieldAlert,
    }[run.action] || PackageCheck;
  return (
    <article className={"receipt " + run.action}>
      <div className="result">
        <div className="resultSymbol">
          <Icon size={25} />
        </div>
        <div className="flex-1">
          <div className="eyebrow">Agent decision</div>
          <h2>{run.title}</h2>
          <p>{run.message}</p>
        </div>
        <div className="barcode" aria-hidden="true" />
      </div>
      <div className="evidence spread">
        <span>
          <ScanLine size={16} />
          {run.evidence === "not_bought"
            ? "Original failed"
            : readable(run.evidence)}
        </span>
        <span>
          <PackageCheck size={16} />
          {["wait", "escalate"].includes(run.action)
            ? "On hold"
            : run.labels + " " + (run.labels === 1 ? "label" : "labels")}
        </span>
      </div>
      <button className="traceLink spread" onClick={show}>
        <span>
          <Workflow size={16} />
          View decision trace
        </span>
        <ArrowRight size={16} />
      </button>
    </article>
  );
}

export default function Twins({
  data,
  submit,
  inspect,
  library,
  busy,
}: {
  data: Workspace;
  submit: Submit;
  inspect: (run: Run) => void;
  library: () => void;
  busy: boolean;
}) {
  const pair = data.pair;
  const [choices, choose] = useState(pair?.choices ?? ["lost", "failed"]);
  const pending = !pair || choices.some((c, i) => pair.choices[i] !== c);
  const lesson = pair?.runs[0].lesson;
  const shared = lesson && pair?.runs[1].lesson === lesson;
  const current = data.library.find(
    (l) => l.carrier === "Northstar" && l.state === "active",
  );
  const recalled = data.library.find((l) => l.id === lesson);
  const active = pending ? current : shared ? recalled : null;
  const both = pair?.runs.every(
    (r) => r.labels === 1 && ["recover", "retry"].includes(r.action),
  );
  const run = () =>
    submit("/twins", {
      left: choices[0],
      right: choices[1],
      request_id: crypto.randomUUID(),
    });
  return (
    <>
      <div className="headline">
        <div>
          <h1>Twin tickets</h1>
          <p>Same customer message, different transaction outcomes.</p>
        </div>
        <div className="actions">
          <Button
            aria-label="Reset scenarios"
            title="Reset scenarios"
            disabled={busy}
            onClick={() => choose(["lost", "failed"])}
          >
            <RotateCcw size={16} />
            Reset
          </Button>
          <Button variant="primary" onClick={run} disabled={busy}>
            {busy ? (
              <LoaderCircle className="animate-spin" />
            ) : (
              <Play fill="currentColor" />
            )}
            {busy ? "Investigating…" : "Run comparison"}
          </Button>
        </div>
      </div>
      <div className="twogrid">
        {["Atlas", "Nova"].map((agent, i) => (
          <article className="panel inputCard" key={agent}>
            <div className="spread">
              <div className="line">
                <div className={"ticketIcon " + (i ? "lilac" : "mint")}>
                  <Ticket size={19} />
                </div>
                <h3>Ticket {i ? "B" : "A"}</h3>
              </div>
              <span className="agent">
                <Bot size={16} /> {agent}
              </span>
            </div>
            <p className="quote">
              “
              {pair?.runs[0].ticket.message ??
                "I paid for a shipping label, but the page timed out. Should I try again?"}
              ”
            </p>
            <label>
              <span className="fieldLabel">Simulated provider response</span>
              <span className="selectWrap">
                <select
                  disabled={busy}
                  value={choices[i]}
                  onChange={(e) =>
                    choose(
                      choices.map((s, j) => (i === j ? e.target.value : s)),
                    )
                  }
                >
                  {Object.entries(data.scenarios).map(([key, label]) => (
                    <option value={key} key={key}>
                      {label}
                    </option>
                  ))}
                </select>
                <ChevronDown size={16} />
              </span>
            </label>
          </article>
        ))}
      </div>
      <div className="bridge">
        <div className="wire" />
        <div className="wire bottomWire" />
        <button className="hub" onClick={library}>
          <span className="hubIcon">
            <Share2 size={18} />
          </span>
          <span>
            <b>
              {active ? "Shared memory" : "Context search"}
              {active?.state === "retired" ? " · Retired" : ""}
            </b>
            <small>
              {active
                ? "Check the " + active.tool + " before retrying"
                : pending
                  ? "Search for a reviewed Northstar lesson"
                  : "No shared match · full investigation"}
            </small>
          </span>
          <ArrowRight size={16} />
        </button>
      </div>
      {busy || pending ? (
        <div className="empty panel">
          {busy ? <LoaderCircle className="animate-spin" /> : <Play />}
          {busy
            ? "Checking shared context and provider evidence…"
            : "Run this pair to see both decisions."}
        </div>
      ) : (
        <>
          <div className="twogrid">
            {pair.runs.map((r, i) => (
              <div className="resultWrap" key={r.id}>
                <div className="resultName">
                  Ticket {i ? "B" : "A"} · {r.agent}
                </div>
                <Receipt run={r} show={() => inspect(r)} />
              </div>
            ))}
          </div>
          <div className="summary">
            <span>
              <Check size={13} />
            </span>
            {both
              ? "One label per shipment."
              : "Unconfirmed transactions held for review."}
            <span className="separator" />{" "}
            {pair.runs.reduce((s, r) => s + Math.max(0, r.labels - 1), 0)}{" "}
            duplicate purchases
          </div>
        </>
      )}
    </>
  );
}
