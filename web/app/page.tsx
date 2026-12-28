"use client";
import { useEffect, useState } from "react";
import {
  Archive,
  ArrowRight,
  Boxes,
  ChartNoAxesColumn,
  Check,
  ChevronRight,
  CircleHelp,
  ClipboardCheck,
  Database,
  FileClock,
  GitCompareArrows,
  Inbox,
  LoaderCircle,
  Menu,
  Package,
  Plus,
  Search,
  Settings2,
  ShieldCheck,
  X,
} from "lucide-react";
import dynamic from "next/dynamic";
import { Button, Drawer } from "../components/ui";
import Twins from "./twins";
import {
  time,
  type Workspace,
  type Lesson,
  type Run,
  type Submit,
} from "./types";

const Report = dynamic(() => import("./report"), { ssr: false });
const Trace = dynamic(() => import("./trace"), { ssr: false });
const nav = [
  {
    group: "Workspace",
    items: [
      { name: "Twin tickets", icon: GitCompareArrows },
      { name: "Inbox", icon: Inbox },
      { name: "Decisions", icon: FileClock },
    ],
  },
  {
    group: "Knowledge",
    items: [
      { name: "Shared memory", icon: Boxes },
      { name: "Review queue", icon: ClipboardCheck },
    ],
  },
  {
    group: "Insights",
    items: [{ name: "Benchmarks", icon: ChartNoAxesColumn }],
  },
];
const pages = nav.flatMap((g) => g.items).map((i) => i.name);
function currentPage() {
  const key = decodeURIComponent(location.hash.slice(1));
  return pages.includes(key) ? key : pages[0];
}
async function request(route: string, data?: object) {
  const res = await fetch(
    "/api" + route,
    data
      ? {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify(data),
        }
      : { cache: "no-store" },
  );
  if (!res.ok) {
    const error = await res.json().catch(() => ({}));
    throw Error(
      typeof error.detail === "string"
        ? error.detail
        : "Request failed. Try again.",
    );
  }
  return res.json();
}

export default function Page() {
  const [page, setPage] = useState("Twin tickets");
  const [data, setData] = useState<Workspace>();
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const [panel, setPanel] = useState("");
  const [run, setRun] = useState<Run>();
  const [item, setItem] = useState<Lesson>();
  const [query, search] = useState("");
  const [menu, openMenu] = useState(false);
  const [carrier, setCarrier] = useState("Northstar");
  const [tool, setTool] = useState("transaction");
  const reload = async () => setData(await request("/state"));
  useEffect(() => {
    const change = () => {
      setPage(currentPage());
      search("");
      setPanel("");
      openMenu(false);
    };
    change();
    window.addEventListener("hashchange", change);
    reload().catch((e) => setError(e.message));
    return () => window.removeEventListener("hashchange", change);
  }, []);
  const submit: Submit = async (route, body = {}, after) => {
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      const result = await request(route, body);
      await reload();
      after?.(result);
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  };
  const inspect = (r: Run) => {
    setRun(r);
    setPanel("Decision trace");
  };
  const review = (l: Lesson) => {
    setItem(l);
    setPanel("Review lesson");
  };
  const close = () => {
    setPanel("");
    setError("");
  };
  const jump = (name: string) => {
    openMenu(false);
    location.hash = encodeURIComponent(name);
  };
  if (!data)
    return (
      <div className="loading">
        {error ? (
          <>
            <p>{error}</p>
            <Button onClick={() => location.reload()}>Retry</Button>
          </>
        ) : (
          <>
            <LoaderCircle className="animate-spin" />
            Loading workspace…
          </>
        )}
      </div>
    );
  const pending = data.library.filter((l) => l.state === "pending");
  const count =
    pending.length + data.reviews.filter((r) => r.state === "open").length;
  const history = (key: string) =>
    inspect(data.history.find((r) => r.id === key)!);
  const match = (text: string) =>
    text.toLowerCase().includes(query.trim().toLowerCase());
  const inbox = data.inbox.filter((t) =>
    match(t.id + " " + t.message + " " + t.carrier),
  );
  const decisions = data.history.filter((r) =>
    match(
      [r.ticket.id, r.title, r.agent, r.evidence, r.ticket.carrier].join(" "),
    ),
  );
  const isLive = data.context === "Meko Cloud";
  const isQueue = page === "Review queue";
  const lessonRows = isQueue
    ? pending
    : data.library.filter((l) => l.state !== "pending").reverse();
  const lessonAction = (op: string) =>
    submit("/lessons/" + item?.id + "/" + op, {}, close);
  const notice = error ? (
    <div role="alert" className="error spread">
      {error}
      <button aria-label="Dismiss" onClick={() => setError("")}>
        <X size={17} />
      </button>
    </div>
  ) : null;
  return (
    <div className="shell">
      {menu && (
        <button
          aria-label="Close navigation"
          className="overlay"
          onClick={() => openMenu(false)}
        />
      )}
      <aside className={menu ? "opened" : ""}>
        <a
          href="#Twin%20tickets"
          onClick={() => openMenu(false)}
          className="brand"
        >
          <span>
            <Package strokeWidth={2.25} size={24} />
          </span>
          ParcelPause
        </a>
        <nav>
          {nav.map((g) => (
            <section key={g.group}>
              <div className="eyebrow">{g.group}</div>
              {g.items.map((i) => (
                <a
                  key={i.name}
                  href={"#" + encodeURIComponent(i.name)}
                  onClick={() => openMenu(false)}
                  aria-current={i.name === page ? "page" : undefined}
                >
                  <i.icon size={18} />
                  {i.name}
                  {i.name === "Review queue" && count > 0 && <em>{count}</em>}
                </a>
              ))}
            </section>
          ))}
        </nav>
        <div className="navBottom">
          <button
            onClick={() => {
              openMenu(false);
              setPanel("Workspace settings");
            }}
          >
            <Settings2 />
            Workspace settings
          </button>
          <div className="identity">
            <span>PP</span>
            <div>
              ParcelPause<small>Support operations</small>
            </div>
          </div>
        </div>
      </aside>
      <main>
        <header className="spread">
          <div className="crumb">
            <button
              aria-label="Open navigation"
              className="mobile"
              onClick={() => openMenu(true)}
            >
              <Menu />
            </button>
            <span className="desktop">
              {nav.find((g) => g.items.some((i) => i.name === page))?.group}
            </span>
            <ChevronRight className="desktop" size={14} />
            <b>{page}</b>
          </div>
          <div className="line">
            <button
              className="connection"
              onClick={() => setPanel("Workspace settings")}
            >
              <i />
              {isLive ? "Meko Cloud" : "Local simulator"}
            </button>
            <button
              title="Demo guide"
              className="iconBtn"
              aria-label="Demo guide"
              onClick={() => setPanel("Demo guide")}
            >
              <CircleHelp size={19} />
            </button>
          </div>
        </header>
        <div className="workspace">
          {!panel && notice}
          {page === "Twin tickets" && (
            <Twins
              data={data}
              busy={busy}
              submit={submit}
              inspect={inspect}
              library={() => jump("Shared memory")}
            />
          )}
          {(page === "Inbox" || page === "Decisions") && (
            <>
              <div className="headline">
                <div>
                  <h1>{page}</h1>
                  <p>
                    {page === "Inbox"
                      ? "Investigate 120 synthetic shipping tickets across three carriers."
                      : "Open any decision to inspect the evidence and replay its trace."}
                  </p>
                </div>
                <label className="search">
                  <Search size={17} />
                  <input
                    aria-label="Search tickets"
                    placeholder="Search tickets"
                    value={query}
                    onChange={(e) => search(e.target.value)}
                  />
                </label>
              </div>
              <div className="panel list">
                {page === "Inbox"
                  ? inbox.map((t) => (
                      <div className="listItem" key={t.id}>
                        <div>
                          <div className="line">
                            <b>{t.id}</b>
                            <small>{t.carrier}</small>
                          </div>
                          <p>{t.message}</p>
                        </div>
                        {t.run ? (
                          <Button onClick={() => history(t.run!)}>
                            View trace
                            <ChevronRight />
                          </Button>
                        ) : (
                          <Button
                            disabled={busy}
                            onClick={() =>
                              submit("/inbox/" + t.id, {}, inspect)
                            }
                          >
                            Investigate
                            <ArrowRight />
                          </Button>
                        )}
                      </div>
                    ))
                  : decisions.map((r) => (
                      <button
                        className="listItem"
                        key={r.id}
                        onClick={() => inspect(r)}
                      >
                        <div>
                          <b>{r.title}</b>
                          <p>
                            {r.ticket.id} · {r.ticket.carrier} · {r.agent} ·{" "}
                            {time(r.created)}
                          </p>
                        </div>
                        <ChevronRight size={18} />
                      </button>
                    ))}
                {!(page === "Inbox" ? inbox : decisions).length && (
                  <p className="empty">No matching tickets</p>
                )}
              </div>
            </>
          )}
          {(page === "Shared memory" || isQueue) && (
            <>
              <div className="headline">
                <div>
                  <h1>{page}</h1>
                  <p>
                    {isQueue
                      ? "Check proposed lessons and revisit affected transactions."
                      : "Versioned instructions for investigating label purchases."}
                  </p>
                </div>
                <Button
                  variant="primary"
                  onClick={() => setPanel("Teach a lesson")}
                >
                  <Plus />
                  Teach a lesson
                </Button>
              </div>
              <div className="lessonGrid">
                {lessonRows.map((l) => (
                  <button
                    key={l.id}
                    className="panel lessonCard"
                    onClick={() => review(l)}
                  >
                    <div className="spread">
                      <span className={"tag " + l.state}>{l.state}</span>
                      <small>Version {l.version}</small>
                    </div>
                    <h3>
                      {l.carrier} · {l.tool}
                    </h3>
                    <p>{l.text}</p>
                    <div className="spread">
                      <small>{l.source}</small>
                      <ArrowRight size={17} />
                    </div>
                  </button>
                ))}
              </div>
              {!lessonRows.length && (
                <div className="panel empty">
                  {isQueue ? "No pending lessons" : "No reviewed lessons yet"}
                </div>
              )}
              {!isQueue && pending.length > 0 && (
                <Button className="mt-4" onClick={() => jump("Review queue")}>
                  Review proposals ({pending.length})<ArrowRight />
                </Button>
              )}
              {isQueue && (
                <>
                  <h2 className="mt-8 mb-4">Historical checks</h2>
                  <div className="panel list">
                    {data.reviews.map((r) => (
                      <div key={r.id} className="listItem">
                        <button
                          className="text-left"
                          onClick={() => history(r.id)}
                        >
                          <b>
                            {r.ticket} · {r.lesson}
                          </b>
                          <p>{r.reason} · View trace</p>
                        </button>
                        {r.state === "open" ? (
                          <Button
                            disabled={busy}
                            onClick={() =>
                              submit("/reviews/" + r.id + "/close")
                            }
                          >
                            Mark reviewed
                          </Button>
                        ) : (
                          <span className="tag">{r.state}</span>
                        )}
                      </div>
                    ))}
                    {!data.reviews.length && (
                      <div className="empty">
                        Retiring a lesson rechecks the transactions that used
                        it.
                      </div>
                    )}
                  </div>
                </>
              )}
            </>
          )}
          {page === "Benchmarks" && (
            <Report data={data} submit={submit} busy={busy} />
          )}
        </div>
      </main>
      {panel && (
        <Drawer title={panel} close={close}>
          {notice}
          {busy && (
            <div className="line mb-4">
              <LoaderCircle size={16} className="animate-spin" />
              Working…
            </div>
          )}
          {panel === "Decision trace" && run && (
            <Trace
              run={run}
              teach={() => {
                setCarrier(run.ticket.carrier);
                setTool(run.tool || "transaction");
                setPanel("Teach a lesson");
              }}
            />
          )}
          {panel === "Teach a lesson" && (
            <div className="stack">
              <p>
                Choose the most reliable first check for a label timeout. The
                proposed lesson must pass four tests before approval.
              </p>
              <label>
                Carrier
                <select
                  value={carrier}
                  onChange={(e) => setCarrier(e.target.value)}
                >
                  {data.carriers.map((c) => (
                    <option key={c}>{c}</option>
                  ))}
                </select>
              </label>
              <label>
                First check
                <select value={tool} onChange={(e) => setTool(e.target.value)}>
                  {data.tools.map((t) => (
                    <option key={t}>{t}</option>
                  ))}
                </select>
              </label>
              <Button
                variant="primary"
                disabled={busy}
                onClick={() => submit("/lessons", { carrier, tool }, review)}
              >
                Test proposal
                <ArrowRight />
              </Button>
            </div>
          )}
          {panel === "Review lesson" && item && (
            <div className="stack">
              <div className="spread">
                <h3>
                  {item.carrier} · v{item.version}
                </h3>
                <span className={"tag " + item.state}>{item.state}</span>
              </div>
              <p>{item.text}</p>
              <h3>Scenario checks</h3>
              <div className="panel list">
                {item.tests.map((t) => (
                  <div key={t.name} className="listItem">
                    <div>
                      {t.name}
                      <small>{t.observation}</small>
                    </div>
                    {t.passed ? (
                      <Check color="teal" size={19} />
                    ) : (
                      <X color="crimson" size={19} />
                    )}
                  </div>
                ))}
              </div>
              {item.state === "pending" && (
                <>
                  <p>
                    {isLive
                      ? "Approval moves this lesson and its reference from private memory to shared knowledge for all members of this Meko datapack. Promotion is permanent."
                      : "Approval shares this lesson with both local agents."}
                  </p>
                  <div className="actions">
                    <Button
                      disabled={busy}
                      onClick={() => lessonAction("reject")}
                    >
                      Reject
                    </Button>
                    <Button
                      variant="primary"
                      disabled={busy || item.tests.some((t) => !t.passed)}
                      onClick={() => lessonAction("approve")}
                    >
                      <ShieldCheck />
                      Approve & share
                    </Button>
                  </div>
                </>
              )}
              {item.state === "active" && (
                <>
                  <p>
                    Retiring this version stops future use in ParcelPause and
                    rechecks decisions that used it. Shared Meko history stays
                    available.
                  </p>
                  <Button
                    disabled={busy}
                    variant="danger"
                    onClick={() => lessonAction("retire")}
                  >
                    <Archive />
                    Retire & recheck
                  </Button>
                </>
              )}
            </div>
          )}
          {panel === "Workspace settings" && (
            <div className="stack">
              <h3 className="line">
                <Database size={18} /> Connections
              </h3>
              {[
                ["Context", data.context],
                ["Operations", data.database],
                ["Planning", data.model],
                ["Shipping provider", "Simulated"],
              ].map(([k, v]) => (
                <div className="spread rule" key={k}>
                  {k}
                  <b>{v}</b>
                </div>
              ))}
              <p>
                Set connections in the server environment and restart the app.
                Use a dedicated database for each datapack.
              </p>
            </div>
          )}
          {panel === "Demo guide" && (
            <div className="stack">
              <h3>1. Compare the same complaint</h3>
              <p>
                Choose a provider response for each ticket. Run a comparison to
                send Atlas and Nova into independent sessions.
              </p>
              <h3>2. Inspect the evidence</h3>
              <p>
                Open either decision trace. Check which lesson the agent found,
                what the carrier returned and why a purchase was allowed or
                held.
              </p>
              <h3>3. Teach a second carrier</h3>
              <p>
                Approve the Swiftline receipt check in the review queue, then
                investigate a Swiftline ticket in the inbox.
              </p>
              <h3>4. Change the rule</h3>
              <p>
                Run a pending scenario, retire the Northstar lesson and review
                the unresolved decisions. The benchmark compares four strategies
                on matched cases.
              </p>
            </div>
          )}
        </Drawer>
      )}
      {busy && !panel && page !== "Twin tickets" && (
        <div className="toast">
          <LoaderCircle className="animate-spin" size={16} />
          Running investigation…
        </div>
      )}
    </div>
  );
}
