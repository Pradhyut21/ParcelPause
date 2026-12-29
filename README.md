# ParcelPause

**Two merchants see the same timeout. Only one needs a new shipping label.** ParcelPause lets support agents share a lesson about where to verify a purchase. Each agent still checks the merchant’s current transaction before taking action.

Built for [ContextCon · Challenge 02, Never Solve It Twice](https://www.hackerearth.com/lp/challenges/contextcon). All tickets, merchants, carriers and purchases are synthetic. The project can connect to Meko Cloud for shared knowledge and conversation traces.

[Try the interactive replay](https://pradhyut21.github.io/ParcelPause/) · [Watch the 75-second walkthrough](https://pradhyut21.github.io/ParcelPause/#watch)

The browser preview lets you compare two outcomes, switch carriers and toggle reviewed guidance. It replays 60 precomputed traces from the Python solver. Run `python preview.py` to rebuild `out/index.html` without credentials. The hosted version also includes the release video and captions. For fresh investigations and shared Meko knowledge, use the full app below.

## Run the demo

From the project directory, with Python 3.11–3.13 and Node.js 22.18+ with npm installed, run

```sh
python run.py
```

The launcher creates a private environment, installs dependencies, builds the Next.js export on first use, and serves it with FastAPI. Open [ParcelPause](http://127.0.0.1:8787/) or [API docs](http://127.0.0.1:8787/docs). Use `--port 8788` for another port and `--rebuild` after source or dependency changes. The first build needs network access to package registries.

The local demo starts with one sample Northstar lesson and a pending Swiftline lesson. Local rules choose tools, SQLite persists the workspace, and the simulator owns the hidden transaction state. The settings panel identifies the active connections.

1. In **Twin tickets**, choose purchased with a lost response and confirmed failure. Run the comparison. A recovers the original and B buys one replacement after confirmation.
2. Select **View decision trace** and step through the evidence. Change one scenario to an unconfirmed failure to see escalation.
3. In **Review queue**, inspect the tests for Swiftline. Approve the lesson to share the receipt check. Search for Swiftline in **Inbox** and investigate an untouched case.
4. In **Benchmarks**, test the handoff, run the local comparison and download the JSON evidence. The local coverage study uses independent simulated approvals.
5. To test historical correction, run a pending Northstar ticket, retire its lesson in **Shared memory**, then check **Review queue**. A new proposal can replace it with the transaction check.

## Live Meko

Create a dedicated datapack in [Meko Cloud](https://cloud.mekodata.ai/). Use the owner or maintainer key for the reviewer. Copy `.env.example` to a private file outside Git, set `MEKO_API_KEY` and `MEKO_DATAPACK_ID`, then run

```sh
python run.py --env-file /path/to/parcelpause.env
```

Alternatively, place an ignored `.env` in the project directory. Restart after changing credentials. Local and live workspaces use separate SQLite files under `state/`. A database is bound to one datapack. Keep its version registry when rotating the key.

On a fresh live workspace, open **Review queue** and inspect Northstar. Only approve if you intend to move that lesson from private memory to shared knowledge for every member of the datapack. The app records the lesson, uploads its test results as an artifact, promotes it and checks for shared readback in a fresh Nova conversation. Allow time for indexing. On an interrupted approval, retry from the same proposal. The app checks existing records before retrying promotion. A lesson becomes eligible locally after readback succeeds. [Meko tools](https://docs.mekodata.ai/reference/mcp-server/) · [Promotion](https://docs.mekodata.ai/concepts/how-meko-learns/learnings/)

- **Test handoff** uses two new sessions and the same synthetic incident. Atlas has the approved shortcut withheld, while Nova can use a matching version. The default uses distinct agent IDs on one account. Set `MEKO_READER_KEY` for a separate Nova member who has access to this datapack.
- **Postgres** is optional. Supply the complete `DATABASE_URL` with the SSL settings from an AMP database and a role allowed to create the `pp_records` table. [AMP connection guide](https://docs.mekodata.ai/use-meko/amp/)
- **Model planning** is optional. Set `LLM_API_KEY`, `LLM_BASE_URL` and `LLM_MODEL` for an OpenAI-compatible chat completions provider supporting JSON output. The model chooses the first read from four allowed tools. Rules control purchases. Usage comes from the provider and is reported through Meko when the session exists. Without a planner, token usage is shown as N/A.
- **Live data flow** sends synthetic ticket text, reviewed instructions, proposed actions, evidence and diagnostic metadata to configured services. Keep this single-operator demo bound to localhost. Use a dedicated synthetic workspace.

## Tests and benchmark

After setup, run these commands on Windows. On Linux and macOS replace `.venv/Scripts/python.exe` with `.venv/bin/python`.

```sh
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe evaluate.py
```

The second command writes a reproducible local study to `state/results.json`. Its seed is one Northstar lesson. The dashboard uses the active lessons at run time. The optional `evaluate.py --live --env-file /path/to/parcelpause.env` runs 480 decisions, including 240 Meko-assisted sessions and, if configured, 480 model calls. This uses service quotas. The **Test handoff** button is the smaller live check.

## What we measured

A local run used ten scenarios, twelve phrasings and three carriers. Each strategy saw the same 120 tickets. The baseline tries each source in a fixed order. The static guide starts with transaction status. Shared memory prioritizes a reviewed carrier check. Recheck adds another read before retrying. All strategies retain the same core purchase guard.

| Strategy | Correct | Provider calls | Duplicate purchases |
| --- | ---: | ---: | ---: |
| No lesson | 120/120 | 432 | 0 |
| Static guide | 120/120 | 396 | 0 |
| Shared, Northstar only | 120/120 | 400 | 0 |
| Shared with recheck | 120/120 | 412 | 0 |

The single lesson reduced checks relative to the fixed-order baseline. The static guide made four fewer calls than shared memory at this coverage. In a separate local study, one successful training case per carrier produced candidate checks that passed four tests. Simulated approval for zero, one, two and three carriers yielded 432, 400, 336 and 244 calls respectively. The last run used **43.5% fewer simulated provider calls** than the zero-lesson run. The scenario rules and simulator are aligned by design. This measures work inside a controlled simulation.

A live Meko handoff with two agent IDs under one account produced two carrier reads in 7.02 seconds for Atlas and one read in 9.39 seconds for Nova. Both recovered the existing label. One paired run establishes transfer. Network overhead dominated elapsed time. The measurement covers lookup through resolution, excluding subsequent trace persistence. The full four-way study ran locally. Model planning, AMP and the Docker build remain unverified in this environment.

## Architecture

```mermaid
flowchart LR
  UI[Next.js console] --> API[FastAPI]
  API --> A[Atlas or Nova]
  A --> M[Meko MCP]
  M --> K[Shared knowledge and conversations]
  A --> I[Investigation]
  I --> P[Synthetic carrier]
  P --> R[Resolution policy]
  R --> S[(SQLite or AMP Postgres)]
  S --> Q[Specialist review]
  Q --> T[Four scenario checks]
  T --> M
```

| Module | Responsibility |
| --- | --- |
| `parcel/provider.py` | Generates synthetic tickets and simulates ten outcomes, including a late confirmation and a racing purchase. |
| `parcel/agents.py` | Selects evidence checks, gates purchase decisions, creates lessons and tests counterexamples. |
| `parcel/context.py` | Discovers MCP schemas, retrieves approved versions and records traces. Also handles the optional model planner. |
| `parcel/store.py` | Stores decisions, ticket receipts, lessons and review records transactionally. |
| `app.py` | Serves the UI and API, serializes reviews, deduplicates repeated requests and rechecks retired lessons. |
| `parcel/benchmark.py` | Compares final action and label state to a held-out scenario key. |
| `web/app/` | Implements the inbox, ticket comparison, review workflow, React Flow traces and Recharts benchmark. |

The UI replays saved events without making new purchases. Retirement blocks a version in this application. The original shared content remains in Meko. Historical checks consult the last committed synthetic ledger. A real integration would need fresh carrier queries, authenticated roles and a durable job queue for remote writes. The current server runs one worker with serialized operations. Partial external writes can survive a failure before the local transaction commits.

## Docker alternative

```sh
docker build -t parcelpause .
docker run --rm -p 127.0.0.1:8787:8787 -v parcelpause-state:/app/state parcelpause
```

For live mode add `--env-file /path/to/parcelpause.env` before the image name.

## References

The recovery scenarios draw on documented ambiguous outcomes and status checks. [Shippo request status](https://docs.goshippo.com/api-reference/automations/get-request-status) · [YoPrint label recovery](https://developer.yoprint.com/reference/shipping-labels/v2-shipment-label-create-goshippo/)

The evaluation draws on comparisons between retrieval configurations, simulated tool failures, final-state scoring and clean-session transfer. [Provenant](https://github.com/shreyash-sharma/provenant) · [AgentRetry](https://github.com/MHKhan50/ambiguous-tool-outcome-recovery) · [τ-Bench](https://github.com/sierra-research/tau2-bench) · [Yugabyte LangChain example](https://github.com/yugabyte/langchain-meko)

See [the demo script](DEMO.md) for a walkthrough under four minutes.
