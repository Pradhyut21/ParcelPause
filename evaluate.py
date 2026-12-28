"""Run the matched benchmark with the configured integrations, outside the GUI."""

import argparse
import json
from pathlib import Path

from dotenv import load_dotenv

from parcel.agents import LocalContext, candidate, now
from parcel.benchmark import benchmark
from parcel.context import Meko, Planner, configured
from parcel.store import Store


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--live",
        action="store_true",
        help="Use the configured Meko and optional model providers.",
    )
    parser.add_argument("--env-file", default=".env")
    parser.add_argument("--output", type=Path, default=Path("state/results.json"))
    args = parser.parse_args()
    if args.live:
        load_dotenv(args.env_file)
        ctx = configured()
        provider = ctx.context if isinstance(ctx, Planner) else ctx
        if not isinstance(provider, Meko):
            parser.error("--live needs Meko credentials.")
        with Store().transaction() as data:
            setup = data.get("control", "setup")
            if not setup or setup["target"] != provider.pack:
                parser.error("First run the app and approve a lesson in this datapack.")
            active = {
                x["carrier"]: x for x in data.all("lessons") if x["state"] == "active"
            }
            if not active:
                parser.error("No active shared lessons in the workspace.")
    else:
        ctx = LocalContext()
        active = {"Northstar": candidate("Northstar", "transaction", "Benchmark seed")}
    report = {
        "created": now(),
        "context": ctx.name,
        "versions": [x["id"] for x in active.values()],
        "metrics": benchmark(ctx, active),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(report, indent=2), encoding="utf-8")
    for name, record in report["metrics"].items():
        print(name, {key: value for key, value in record.items() if key != "rows"})


if __name__ == "__main__":
    main()
