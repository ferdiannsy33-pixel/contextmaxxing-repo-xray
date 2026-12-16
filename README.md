# Repo Xray

Audit a whole repository in one SubQ Savant request. No chunking, no RAG.

## Why long context is the product

A bounty hunter tracing a bug needs two kinds of proof. The first is a path
that exists across many files, for example an entry point in one contract, a
missing check in a second, and a token transfer in a third. The second is a
path that does not exist anywhere, for example no second withdrawal route
that skips the owner check. Retrieval over chunks can suggest the first and
can never prove the second, because the missing chunk might hold the answer.
Savant reads up to 4M tokens in one request, so Repo Xray packs the entire
repository, with line numbers, and asks for both kinds of proof in one pass.

## How Savant is used

Savant does the core long context work. The tool packs every text file in
the repo into a single Chat Completions request to `subq-savant-1.4` at
`https://api.subq.ai/v1`, with a prompt that demands file and line citations
for entry points, money paths, asymmetries between parallel paths, absent
paths, and ranked findings with proof of concept sketches. Local code only
packs files, excludes likely secrets, counts auth, money, and external call
signals for the manifest, and writes the report. No other model is used.

## Usage

```bash
export SUBQ_API_KEY=your_key_from_console_subq_ai
python3 xray.py /path/to/repo --out report.md
```

Dry run without a key, which packs the repo and prints the manifest:

```bash
python3 xray.py /path/to/repo --dry-run --out examples/dry-run.md
```

The API key is read from the environment only. It is never written to disk,
never logged, and files that look like they contain secrets are excluded
from the pack and listed in the manifest.

Reasoning effort defaults to `high`. For a large repo, pass
`--reasoning-effort low`: high effort reasoning over 100k tokens can outlast
the gateway response window, while low effort finishes the same whole repo
audit in minutes.

The request is streamed. A full repo audit takes minutes to reason, and a
non streaming request is cut off after about 270 seconds with no response
at all. Streaming keeps tokens flowing so the connection stays alive, and
progress lines show chunks and characters received while it runs.

## Audited: Euler Vault Kit

This repo ships a real audit of the Euler Vault Kit source (62 Solidity files, 76,727 tokens, one Savant request). The full report is in audit-euler-vault-kit.md. Savant mapped every auth path and money path, found 5 asymmetries, and ranked 4 findings. The top finding is a zero repay liquidation that can seize collateral while repaying nothing, rated High/Critical, with a proof of concept sketch and the exact lines to confirm it. The other findings are an IRMSynth rate anyone can mutate (Medium/Low), a withdraw/redeem path that skips special owner checks (Low), and initialization that never validates the oracle or unit of account (Low).

## Proof this ran

This is a real Savant call, not a mock. On 16 Dec 2026 the tool sent one streaming request to subq-savant-1.4 with the whole Euler Vault Kit src pack, 62 Solidity files, 76,727 tokens. It ran 959 seconds and came back with the report in audit-euler-vault-kit.md. Usage: 78,203 prompt tokens (0 cached), 51,513 completion tokens (47,304 reasoning), 129,716 total. The full terminal recording is in demo_terminal_recording.typescript, and the screenshot is demo-screenshot.png. To reproduce it, export SUBQ_API_KEY and run python3 xray.py on the same repo.

## Built by

Ferdiannsy, admin of a 642 member Web3 education community in Indonesia and
a bug bounty hunter. The audit questions come from real bounty work, where
the expensive mistakes are parallel paths that skip a check and absence
claims made from partial reading.
