import {
  BarChart,
  Bar,
  XAxis,
  YAxis,
  Tooltip,
  ResponsiveContainer,
  CartesianGrid,
} from "recharts";
import { Download, Play } from "lucide-react";
import { Button } from "../components/ui";
import { time, type Workspace, type Submit } from "./types";

export default function Report({
  data,
  submit,
  busy,
}: {
  data: Workspace;
  submit: Submit;
  busy: boolean;
}) {
  const report = data.benchmark;
  const rows = Object.entries(report?.metrics || {}).map(([id, r]) => ({
    ...r,
    id,
    name: (
      {
        none: "No memory",
        basic: "Static guide",
        shared: "Shared memory",
        verified: "With recheck",
      } as Record<string, string>
    )[id],
    avg: Number((r.calls / r.n).toFixed(2)),
  }));
  return (
    <>
      <div className="headline">
        <div>
          <h1>Benchmarks</h1>
          <p>Four strategies on the same 120 shipping tickets.</p>
        </div>
        <Button
          disabled={busy}
          variant="primary"
          onClick={() => submit("/benchmark")}
        >
          <Play />
          Run local benchmark
        </Button>
      </div>
      <div className="panel report mb-6">
        <div className="spread flex-wrap">
          <div>
            <h3>First investigation vs. repeat</h3>
            <p>
              Same Northstar incident, two independent sessions. Atlas has the
              lesson withheld. Nova can use it.
            </p>
          </div>
          <Button disabled={busy} onClick={() => submit("/handoff")}>
            Test handoff
            <Play />
          </Button>
        </div>
        {data.handoff && (
          <>
            <div className="overflow-x-auto mt-4">
              <table>
                <thead>
                  <tr>
                    {[
                      "Agent",
                      "Lesson",
                      "Checks in order",
                      "Decision",
                      "Calls",
                      "Trace steps",
                      "Time",
                      "Model tokens",
                    ].map((t) => (
                      <th key={t}>{t}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {data.handoff.rows.map((r) => (
                    <tr key={r.agent}>
                      <td>{r.agent}</td>
                      <td>{r.lesson || "None"}</td>
                      <td>{r.checks.join(" → ")}</td>
                      <td>{r.action}</td>
                      <td>{r.calls}</td>
                      <td>{r.steps}</td>
                      <td>{(r.latency / 1000).toFixed(3)} s</td>
                      <td>{r.tokens ?? "N/A"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <small className="mt-3">
              {data.handoff.context} · {time(data.handoff.created)} · One paired
              observation. Time includes retrieval and investigation. Model
              tokens require a configured planner.
            </small>
          </>
        )}
      </div>
      <p className="mb-6">
        Local replay uses a snapshot of the approved lessons and simulated
        provider. It measures decision logic and provider calls without remote
        retrieval or model spend.
      </p>
      {!report ? (
        <div className="panel empty">
          Run the benchmark to generate a report.
        </div>
      ) : (
        <>
          <div className="panel report">
            <div className="spread">
              <div>
                <h3>Provider calls per ticket</h3>
                <p>
                  {time(report.created)} · {report.versions.length} active
                  lessons
                </p>
              </div>
              <a
                className="button secondary"
                download="parcelpause-results.json"
                href={
                  "data:application/json;charset=utf-8," +
                  encodeURIComponent(JSON.stringify(report, null, 2))
                }
              >
                <Download />
                JSON
              </a>
            </div>
            <ResponsiveContainer width="100%" height={250}>
              <BarChart
                data={rows}
                layout="vertical"
                margin={{ right: 38, left: 8, top: 24 }}
              >
                <CartesianGrid horizontal={false} stroke="#e2e6eb" />
                <XAxis type="number" tickLine={false} axisLine={false} />
                <YAxis
                  dataKey="name"
                  width={105}
                  fontSize={12}
                  type="category"
                  axisLine={false}
                  tickLine={false}
                />
                <Tooltip />
                <Bar
                  name="Calls / ticket"
                  dataKey="avg"
                  fill="#0b8979"
                  radius={[0, 5, 5, 0]}
                  barSize={24}
                  label={{ position: "right" }}
                />
              </BarChart>
            </ResponsiveContainer>
            <div className="overflow-x-auto">
              <table>
                <thead>
                  <tr>
                    {[
                      "Strategy",
                      "Correct",
                      "Duplicates",
                      "Calls",
                      "Steps",
                      "Extra escalations",
                      "Median ms",
                      "Tokens",
                    ].map((t) => (
                      <th key={t}>{t}</th>
                    ))}
                  </tr>
                </thead>
                <tbody>
                  {rows.map((r) => (
                    <tr key={r.id}>
                      <td>{r.name}</td>
                      <td>
                        {r.correct}/{r.n}
                      </td>
                      <td>{r.duplicates}</td>
                      <td>{r.calls}</td>
                      <td>{r.steps}</td>
                      <td>{r.unnecessary}</td>
                      <td>{r.latency}</td>
                      <td>{r.tokens ?? "N/A"}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
          <p className="mt-4">
            All strategies require confirmed non-purchase before a retry. The
            fourth strategy verifies that evidence twice. Latency covers
            investigation through resolution.
          </p>
          {report.coverage && (
            <div className="panel report mt-6">
              <h3>How many carrier checks does a lesson save?</h3>
              <p className="mt-1 mb-5">
                This separate local experiment teaches one carrier at a time and
                replays all 120 tickets. Approvals are simulated here.
              </p>
              {report.coverage.map((point) => (
                <div key={point.carriers.length} className="mb-4">
                  <div className="spread mb-1">
                    <b>{point.carriers.join(" + ") || "No lessons"}</b>
                    <span>{point.calls} calls</span>
                  </div>
                  <div className="rounded bg-slate-100 h-2">
                    <div
                      className="h-2 bg-teal-600 rounded"
                      style={{
                        width:
                          (100 * point.calls) /
                            Math.max(...report.coverage!.map((p) => p.calls)) +
                          "%",
                      }}
                    />
                  </div>
                  <small className="mt-1">
                    {point.correct}/{point.n} correct · {point.duplicates}{" "}
                    duplicates
                  </small>
                </div>
              ))}
            </div>
          )}
        </>
      )}
    </>
  );
}
