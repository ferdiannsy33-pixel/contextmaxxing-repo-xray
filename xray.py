#!/usr/bin/env python3
"""Repo Xray: pack a whole repository into one Savant request.

The point is the opposite of chunking and retrieval. A bounty hunter
usually has to trace one value across many files: where auth is checked,
where money moves, where a check is missing on a second path. Retrieval
finds similar text. It does not prove a path is absent everywhere.
Savant reads up to 4M tokens in one request, so this tool sends the
entire repo at once and asks for cross file paths with file and line
evidence, plus explicit statements about paths that do not exist.
"""
import argparse
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

SKIP_DIRS = {".git", "node_modules", "vendor", "dist", "build", "__pycache__", ".venv", "venv", "target", ".next"}
TEXT_EXT = {".py", ".js", ".mjs", ".ts", ".tsx", ".jsx", ".sol", ".rs", ".go", ".java", ".rb", ".php", ".c", ".h", ".cpp", ".md", ".txt", ".json", ".toml", ".yaml", ".yml", ".sh"}
SECRET_RE = re.compile(r"(?i)(api[_-]?key|secret|password|private[_-]?key|mnemonic|seed phrase)\s*[:=]\s*[\"'][^\"']{8,}[\"']")
SIGNALS = {
    "auth": re.compile(r"(?i)\b(auth|login|session|token|permission|owner|admin|onlyOwner|msg\.sender)\b"),
    "money": re.compile(r"(?i)\b(transfer|withdraw|deposit|mint|burn|approve|allowance|balance|payable|sendValue|call\{value)\b"),
    "external": re.compile(r"(?i)\b(http|fetch\(|axios|request\(|delegatecall|call\(|oracle|priceFeed)\b"),
}

PROMPT = """You are auditing the entire repository below, which is included in full in this single request. Do not assume files exist beyond what is shown.

Tasks:
1. Map every authentication and authorization path. For each entry point, state who can call it and cite file and line.
2. Map every path where money or tokens move. Trace the value from entry to exit across files, citing file and line at each hop.
3. Find asymmetries: a check present on one path but missing on a parallel path that reaches the same state change. These are the highest value findings.
4. State explicitly which dangerous paths do NOT exist anywhere in the repo. Absence claims are only valid because you saw the whole repo.
5. Rank findings by exploitability. For each, give a concrete proof of concept sketch and what evidence would confirm it. Never claim a bug you cannot tie to cited lines.

Output sections: Entry points, Money paths, Asymmetries, Absent paths, Ranked findings.
"""


def collect(root: Path, max_bytes: int):
    files, skipped, total = [], [], 0
    for path in sorted(root.rglob("*")):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if not path.is_file() or path.suffix.lower() not in TEXT_EXT:
            continue
        try:
            text = path.read_text(encoding="utf-8", errors="strict")
        except (UnicodeDecodeError, OSError):
            skipped.append(str(path.relative_to(root)))
            continue
        if SECRET_RE.search(text):
            skipped.append(str(path.relative_to(root)) + " (possible secret, excluded)")
            continue
        size = len(text.encode())
        if total + size > max_bytes:
            skipped.append(str(path.relative_to(root)) + " (over budget)")
            continue
        total += size
        files.append((str(path.relative_to(root)), text))
    return files, skipped, total


def signals(files):
    out = {}
    for name, pattern in SIGNALS.items():
        hits = []
        for rel, text in files:
            for i, line in enumerate(text.splitlines(), 1):
                if pattern.search(line):
                    hits.append(f"{rel}:{i}")
        out[name] = hits
    return out


def pack(files):
    parts = []
    for rel, text in files:
        numbered = "\n".join(f"{i:5d} {line}" for i, line in enumerate(text.splitlines(), 1))
        parts.append(f"\n===== FILE {rel} =====\n{numbered}")
    return "\n".join(parts)


def call_savant(prompt, repo_text, model, reasoning_effort="high"):
    key = os.environ.get("SUBQ_API_KEY")
    if not key:
        return None
    body = json.dumps({
        "model": model,
        "messages": [
            {"role": "system", "content": "You are a precise security auditor. Cite file and line for every claim."},
            {"role": "user", "content": prompt + "\n" + repo_text},
        ],
        "reasoning_effort": reasoning_effort,
        "stream": True,
    }).encode()
    req = urllib.request.Request(
        "https://api.subq.ai/v1/chat/completions",
        data=body,
        headers={"Authorization": "Bearer " + key, "Content-Type": "application/json"},
    )
    # Stream the answer: a full-repo audit takes minutes to reason, and a
    # non-streaming request is cut off after ~270s with no response at all.
    # Streaming keeps tokens flowing so the connection stays alive, and the
    # partial answer is visible as it arrives. A chunk can carry an empty
    # choices list (for example the final usage chunk), so never index it
    # blindly. On any mid-stream failure the accumulated answer is returned
    # instead of crashing, so the report is still written.
    import time
    started = time.time()
    parts = []
    reasoning_chars = 0
    chunks = 0
    usage = None
    try:
        with urllib.request.urlopen(req, timeout=1800) as resp:
            for raw in resp:
                line = raw.decode("utf-8", errors="replace").strip()
                if not line.startswith("data:"):
                    continue
                payload = line[len("data:"):].strip()
                if payload == "[DONE]":
                    break
                try:
                    event = json.loads(payload)
                except json.JSONDecodeError:
                    continue
                if isinstance(event.get("usage"), dict):
                    usage = event["usage"]
                choices = event.get("choices") or []
                if not choices:
                    continue
                delta = choices[0].get("delta", {}) or {}
                text = delta.get("content")
                if text:
                    parts.append(text)
                reasoning = delta.get("reasoning_content")
                if reasoning:
                    reasoning_chars += len(reasoning)
                chunks += 1
                if chunks % 100 == 0:
                    print(f"[{time.time() - started:.0f}s] streamed {chunks} chunks, "
                          f"{sum(len(p) for p in parts)} answer chars, "
                          f"{reasoning_chars} reasoning chars so far", flush=True)
    except Exception as exc:
        print(f"[{time.time() - started:.0f}s] stream interrupted ({exc}); "
              f"returning {sum(len(p) for p in parts)} partial answer chars",
              flush=True)
    print(f"[{time.time() - started:.0f}s] stream done, {chunks} chunks, "
          f"{sum(len(p) for p in parts)} answer chars, "
          f"{reasoning_chars} reasoning chars", flush=True)
    if usage is not None:
        print(f"usage: {json.dumps(usage)}", flush=True)
    return "".join(parts)


def main():
    ap = argparse.ArgumentParser(description="Audit a whole repo in one Savant request")
    ap.add_argument("repo", help="path to repository")
    ap.add_argument("--out", default="report.md")
    ap.add_argument("--model", default="subq-savant-1.4")
    ap.add_argument("--reasoning-effort", default="high", choices=["low", "high", "max"],
                    help="Savant reasoning effort. Use low for large repos: high effort can outlast the gateway response window (two high-effort runs on a 100k-token repo were cut at ~270s), low finishes in minutes.")
    ap.add_argument("--max-mb", type=float, default=12.0, help="packing budget, roughly 3M tokens")
    ap.add_argument("--dry-run", action="store_true", help="pack and report stats without calling Savant")
    args = ap.parse_args()

    root = Path(args.repo).expanduser().resolve()
    if not root.is_dir():
        sys.exit(f"not a directory: {root}")
    files, skipped, total = collect(root, int(args.max_mb * 1024 * 1024))
    sig = signals(files)
    repo_text = pack(files)
    est_tokens = len(repo_text) // 4
    manifest = {
        "repo": str(root),
        "files_included": len(files),
        "bytes": total,
        "estimated_tokens": est_tokens,
        "context_window_tokens": 4194304,
        "fits_one_request": est_tokens < 3900000,
        "signal_hits": {k: len(v) for k, v in sig.items()},
        "skipped": skipped,
    }
    print(json.dumps(manifest, indent=2))

    if args.dry_run:
        Path(args.out).write_text(
            "# Repo Xray dry run\n\n```json\n" + json.dumps(manifest, indent=2) + "\n```\n\n"
            "No Savant call was made. Set SUBQ_API_KEY and rerun without the dry run flag "
            "to send the whole repo in one request.\n",
            encoding="utf-8",
        )
        return
    answer = call_savant(PROMPT, repo_text, args.model, args.reasoning_effort)
    if answer is None:
        sys.exit("SUBQ_API_KEY is not set. Create a key at console.subq.ai, export it, and rerun. "
                 "The key is read from the environment only and is never written to disk by this tool.")
    Path(args.out).write_text("# Repo Xray report\n\n" + answer + "\n", encoding="utf-8")
    print(f"wrote {args.out}")


if __name__ == "__main__":
    main()
