"""Install a private environment once, build the static dashboard and run the service."""

import argparse
import os
import shutil
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--env-file", type=Path, default=ROOT / ".env")
    parser.add_argument("--rebuild", action="store_true")
    parser.add_argument("--port", type=int, default=8787)
    args = parser.parse_args()
    env_file = args.env_file.resolve()
    os.chdir(ROOT)
    os.environ["NEXT_TELEMETRY_DISABLED"] = "1"
    env = ROOT / ".venv"
    python = env / ("Scripts/python.exe" if os.name == "nt" else "bin/python")
    if not python.exists():
        venv.create(env, with_pip=True)
    probe = subprocess.run(
        [python, "-c", "import fastapi, uvicorn, mcp, psycopg, dotenv"],
        stderr=subprocess.DEVNULL,
        check=False,
    )
    if args.rebuild or probe.returncode:
        subprocess.check_call([python, "-m", "ensurepip", "--upgrade"])
        subprocess.check_call(
            [python, "-m", "pip", "install", "-r", "requirements.txt"]
        )
    if args.rebuild or not (ROOT / "web/out/index.html").exists():
        npm = shutil.which("npm.cmd" if os.name == "nt" else "npm")
        if not npm:
            sys.exit("Install Node.js 22.18+ with npm to build the dashboard.")
        subprocess.check_call([npm, "ci", "--no-audit", "--no-fund"], cwd=ROOT / "web")
        subprocess.check_call([npm, "run", "build"], cwd=ROOT / "web")
    command = [
        python,
        "-m",
        "uvicorn",
        "app:create_app",
        "--factory",
        "--host",
        "127.0.0.1",
        "--port",
        str(args.port),
    ]
    if env_file.is_file():
        command.extend(["--env-file", str(env_file)])
    subprocess.check_call(command)


if __name__ == "__main__":
    main()
