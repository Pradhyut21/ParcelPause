import { useState } from "react";
import { ArrowLeft, ArrowRight, BookOpen, RotateCcw } from "lucide-react";
import { ReactFlow, MarkerType } from "@xyflow/react";
import { Button } from "../components/ui";
import { type Run, time } from "./types";

export default function Trace({ run, teach }: { run: Run; teach: () => void }) {
  const [step, set] = useState(run.trace.length - 1);
  const nodes = run.trace.map((event, i) => ({
    id: String(i),
    position: { x: 0, y: i * 73 },
    data: { label: event.title },
    style: {
      width: 235,
      background: i === step ? "#086e63" : i < step ? "#effaf6" : "#f5f7fa",
      color: i === step ? "white" : "#213144",
      border: "1px solid #d1e5e3",
      borderRadius: 10,
      fontWeight: 600,
    },
  }));
  const edges = nodes
    .slice(1)
    .map((node, i) => ({
      id: "e" + i,
      source: String(i),
      target: node.id,
      markerEnd: { type: MarkerType.ArrowClosed },
      animated: i === step - 1,
    }));
  const event = run.trace[step];
  return (
    <div className="stack">
      <div>
        <h3>
          {run.ticket.id} · {run.agent}
        </h3>
        <p>
          {time(run.created)} · {run.context}
        </p>
      </div>
      <p>{run.ticket.message}</p>
      <div className="line flex-wrap">
        <span className="tag">
          {run.calls} provider {run.calls === 1 ? "call" : "calls"}
        </span>
        <span className="tag">
          {run.latency > 1000
            ? (run.latency / 1000).toFixed(2) + " s"
            : run.latency + " ms"}
        </span>
        <span className="tag">
          {run.tokens === null ? "Rule-based decision" : run.tokens + " tokens"}
        </span>
      </div>
      <div
        className="flowPanel"
        style={{ height: Math.min(470, run.trace.length * 57) }}
      >
        <ReactFlow
          fitView
          fitViewOptions={{ padding: 0.07 }}
          nodes={nodes}
          edges={edges}
          nodesDraggable={false}
          onNodeClick={(_, node) => set(Number(node.id))}
          zoomOnScroll={false}
          panOnDrag={false}
          nodesConnectable={false}
        />
      </div>
      <div className="spread">
        <div className="actions">
          <Button aria-label="Replay from start" onClick={() => set(0)}>
            <RotateCcw />
          </Button>
          <Button
            aria-label="Previous event"
            disabled={!step}
            onClick={() => set(step - 1)}
          >
            <ArrowLeft />
          </Button>
          <Button
            aria-label="Next event"
            disabled={step === run.trace.length - 1}
            onClick={() => set(step + 1)}
          >
            <ArrowRight />
          </Button>
        </div>
        <small>
          Event {step + 1} / {run.trace.length}
        </small>
      </div>
      <div className="panel p-4">
        <small>
          {event.actor} · +{event.elapsed} ms
        </small>
        <h3 className="mt-2">{event.title}</h3>
        <p>{event.detail}</p>
      </div>
      <div className="spread">
        <span>Lesson</span>
        <b>{run.lesson || "No shared match"}</b>
      </div>
      <Button onClick={teach}>
        <BookOpen />
        Propose a lesson
      </Button>
    </div>
  );
}
