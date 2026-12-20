#!/usr/bin/env python3
"""Deploy ESP32 MicroPython files from the esp32 directory using mpremote."""

from __future__ import annotations

import argparse
import logging
import subprocess
import sys
import time
from pathlib import Path

DEFAULT_MANIFEST_PATH = Path(__file__).with_name("deploy_manifest.txt")
FAILED_FILES = Path(".failed_files.txt")
OPTIONAL_LOCAL_FILES = {"secrets.py"}


def load_manifest(path: Path) -> list[str]:
    """Read paths in order, ignoring comments and empty lines."""
    files = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        name = raw.partition("#")[0].strip()
        if name:
            files.append(name)
    if not files:
        raise ValueError(f"No deployment files in {path}")
    return files


def get_required_directories(file_paths: list[str]) -> set[str]:
    """Find the top-level directories used by the board."""
    return {name.split("/", 1)[0] for name in file_paths if "/" in name}


def parse_arguments(argv: list[str]) -> argparse.Namespace:
    """Read the deployment mode, input files and serial port."""
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("positional_port", nargs="?", help="Serial port")
    parser.add_argument("--port", help="Serial port (default: auto)")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--clean", action="store_true", help="Remove project Python files before replacing them")
    mode.add_argument("--retry", action="store_true", help="Retry failed files from the previous deployment")
    mode.add_argument("--list", dest="list_files", action="store_true", help="List files on the board")
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST_PATH, help="Deployment manifest")
    parser.add_argument("--files", nargs="+", default=[], help="Additional files to deploy")
    parser.add_argument("-v", "--verbose", action="count", default=0)
    return parser.parse_args(argv)


def mpremote(port: str, *args: str, timeout: int = 10, retries: int = 2) -> str:
    """Retry transient serial errors and surface unsuccessful commands to the caller."""
    command = ["mpremote", "connect", port, *args]
    for attempt in range(retries + 1):
        if attempt:
            print(f"Retry {attempt}/{retries}...")
            time.sleep(0.5)
        logging.info("Running %s", command)
        try:
            result = subprocess.run(command, capture_output=True, text=True, timeout=timeout)
        except subprocess.TimeoutExpired:
            error = f"timeout after {timeout}s"
            continue
        if result.returncode == 0:
            return result.stdout
        error = result.stderr.strip() or result.stdout.strip() or f"exit {result.returncode}"
        if "could not enter raw repl" not in error.lower() and "timeout" not in error.lower():
            break
    raise RuntimeError(f"mpremote {args[0]} failed: {error}")


def list_entries(port: str, directory: str = "") -> set[str]:
    """Read the filename after the byte count in mpremote ls output."""
    listing = mpremote(port, "ls", directory) if directory else mpremote(port, "ls")
    names = set()
    for line in listing.splitlines():
        if not line.strip() or line.startswith("ls :"):
            continue
        fields = line.split(maxsplit=1)
        if len(fields) != 2 or not fields[0].isdigit():
            raise ValueError(f"Unexpected mpremote listing: {line}")
        names.add(fields[1])
    return names


def deployment_files(args: argparse.Namespace) -> list[str]:
    """Check every requested local file before contacting the board."""
    if args.retry:
        files = load_manifest(FAILED_FILES)
    else:
        files = [
            path for path in load_manifest(args.manifest) if path not in OPTIONAL_LOCAL_FILES or Path(path).is_file()
        ] + args.files
    if not files:
        raise ValueError("No local files to deploy")
    missing = [name for name in files if not Path(name).is_file()]
    if missing:
        raise ValueError(f"Missing files: {', '.join(missing)}")
    return list(dict.fromkeys(files))


def target_path(source: str) -> str:
    """Keep firmware package paths and install standalone files at the root."""
    return source if source.startswith(("lib/", "utils/")) else Path(source).name


def deploy_files(port: str, files: list[str], clean: bool) -> list[str]:
    """Prepare directories and copy files, tracking incomplete transfers for retry."""
    targets = [target_path(source) for source in files]
    entries = list_entries(port)
    for directory in sorted(get_required_directories(targets)):
        if directory + "/" not in entries:
            mpremote(port, "mkdir", directory, timeout=5, retries=1)
        elif clean:
            entries.update(f"{directory}/{name}" for name in list_entries(port, directory))

    failed = []
    for source, target in zip(files, targets):
        print(f"Deploying {source} to :{target}")
        try:
            # Never clean credentials, settings, or unrelated files on the board.
            if clean and target in entries and target.endswith(".py") and target not in OPTIONAL_LOCAL_FILES:
                mpremote(port, "rm", target, timeout=5, retries=1)
            size_kb = Path(source).stat().st_size / 1024
            timeout = min(120, 15 + int(2 * (size_kb - 10))) if size_kb > 10 else 15
            mpremote(port, "cp", source, f":{target}", timeout=timeout)
        except (OSError, RuntimeError) as exc:
            print(f"Failed to deploy {source}: {exc}")
            failed.append(source)
    print(f"Copied {len(files) - len(failed)}/{len(files)} files")
    return failed


def main() -> int:
    """Report success only after the complete transfer and final soft reset."""
    args = parse_arguments(sys.argv[1:])
    logging.basicConfig(level=logging.WARNING - 10 * min(args.verbose, 2))
    port = args.port or args.positional_port or "auto"
    try:
        if args.list_files:
            print(mpremote(port, "ls"))
            return 0
        if args.retry and not FAILED_FILES.exists():
            print("No failed files to retry.")
            return 0
        files = deployment_files(args)
        failed = deploy_files(port, files, args.clean)
        if failed:
            FAILED_FILES.write_text("\n".join(failed), encoding="utf-8")
            print(f"Retry with: python deploy.py --port {port} --retry")
            return 1
        mpremote(port, "soft-reset", timeout=5, retries=1)
        FAILED_FILES.unlink(missing_ok=True)
    except (OSError, RuntimeError, ValueError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1
    print("Deployment successful!")
    print(f"To monitor output: mpremote connect {port} repl")
    return 0


if __name__ == "__main__":
    sys.exit(main())
