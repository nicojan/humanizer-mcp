# mcp-humanizer

MCP server providing psycholinguistic, lexical, structural, and discourse-level rules for producing naturally human-sounding written content.

## Install

You need [uv](https://docs.astral.sh/uv/) first. Nothing else: no clone, no Python setup, no data directory. Claude Code starts the server itself over stdio, from a commit you pin. Add this to your project's `.mcp.json` (or to your Claude Code settings), with a full 40-character commit SHA from this repo:

```json
{
  "mcpServers": {
    "humanizer": {
      "command": "uvx",
      "args": ["--python", "3.12", "--from", "git+https://github.com/nicojan/humanizer-mcp@<commit-sha>", "humanizer-mcp"]
    }
  }
}
```

Keep `--python 3.12`. Without it uv picks the newest Python on your machine, and where `pydantic-core` has no prebuilt wheel for that Python the install falls back to a Rust source build and fails. Every runtime dependency is pinned to an exact version, so a given commit installs the same packages every time. On an M-series Mac with nothing cached, the first launch from a built wheel took about 9 seconds, Python 3.12 download included (measured 2026-12-19). A launch from a git commit also pays for the clone and the build.

What it does once connected: the server's instructions ask Claude to run a check-and-fix loop on prose it writes. Claude drafts, calls `humanizer_check_text`, fixes what it flags, and checks again. The server only reads its own rule files and analyzes the text it is sent. It stores nothing, and the server itself makes no network calls.

## Demo

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/media/checker-demo-dark.png" />
  <img src="docs/media/checker-demo-light.png" width="820" alt="humanizer_check_text output on a stock marketing paragraph: flagged words are underlined and numbered, a panel reports prohibitions_clear = false with 2 hard blocks and 7 findings to clear, and a numbered list gives each finding a severity and a fix." />
</picture>

Real output from `humanizer_check_text` on a stock piece of marketing copy. Two hard blocks, seven findings to clear, each with a fix. The server flags and suggests; it never rewrites the text.

**[Try it live in your browser →](https://nicojan.github.io/humanizer-mcp/)** The checker is ported to TypeScript and runs entirely client-side, with no server and no network. It is verified to produce the same findings as the Python engine (see [`web/`](web/)).

## What It Does

The reference Claude consults when writing or revising content that needs to read as human-authored. It supplies rules, patterns, substitutions, and before/after examples. It does **not** rewrite text itself.

## Data Dimensions

| File | Contents |
|---|---|
| `foundation.json` | Absolute rules (AR-001/002/003), core principle, two axes, priority hierarchy, application protocol |
| `lexical_patterns.json` | Flagged words, substitutions, vocabulary rules |
| `structural_patterns.json` | Sentence length, syntax, punctuation, POS targets |
| `sentiment_tone.json` | Neutral bias, emotional layering, subjectivity |
| `discourse_cohesion.json` | Transitions, markers, cohesive devices, repetition |
| `psycholinguistic_texture.json` | Cognitive load, self-monitoring, retrieval |
| `content_profiles.json` | Per-content-type adjustments |
| `anti_patterns.json` | Before/after AI → human rewrites |
| `caveats.json` | ESL, detector brittleness, ethical considerations |
| `self_review.json` | Human-likeness self-review rubric the calling model runs on its own draft (the `manual_review` list) |

## Tools

This is a **public read-only** MCP. There are no runtime write tools. Data updates flow through a git push to this repo, then a container restart on the host. There is no tool-level auth.

**Reference readers (12):** `humanizer_get_guide` (full composite; about 40k tokens, so it accepts an optional `part` of `'core'`, `'lexical'`, `'anti_patterns'` or `'caveats'` for clients that cap tool output), `humanizer_get_summary` (lightweight), `humanizer_get_application_protocol` (ordered traversal plan), `humanizer_get_foundation`, `humanizer_get_lexical_patterns`, `humanizer_get_structural_patterns`, `humanizer_get_sentiment_tone`, `humanizer_get_discourse_cohesion`, `humanizer_get_psycholinguistic_texture`, `humanizer_get_content_profile`, `humanizer_get_anti_patterns`, `humanizer_get_caveats`

**Checker (1):** `humanizer_check_text` runs a deterministic compliance check. Hard violations (block `prohibitions_clear`): em-dashes, stacked punctuation, banned phrases. Clearable findings (`must_clear`): comma splices and other punctuation issues, flagged terms, sentence-level banned structures (the `BS-*` regex/heuristic tells), document-level budget overruns for structures that are ordinary once and a tic three times, rule-of-three density, cross-section uniformity, and reality-assertion (credibility) density. An optional `content_type` of `'label'` or `'notes'` tunes the report for headings, worksheet cells and other short-form copy: sentence-length numbers are reported under `metrics` and are never findings, and segment-uniformity is not reported as a finding, since sentence-length variance is undefined at that length; every other layer still runs. The report's `manual_review` carries one short line per self-review item for the content type; pass `rubric="full"` on the last check of the assembled document for each item's full text. Read-only with respect to server state: it analyzes the supplied text and returns a findings report; it does not rewrite or store anything.

## Run over HTTP (a container or a host)

```bash
pip install -r requirements.lock
PORT=8016 PUBLIC_HOST=your.domain python -m humanizer_mcp.server --transport http
```

## Running the checker locally

The rule files load from the repo's `data/` automatically when `/app/data` (the container path) doesn't exist, so a local checkout needs no setup. Set `HUMANIZER_DATA_DIR` only to point at a different data directory.

```bash
PYTHONPATH=. python -c "from humanizer_mcp.checker import run_checks; import json; print(json.dumps(run_checks('Your draft here.'), indent=2))"
```

## Regenerating the lock file

`requirements.txt` is the human-edited input with loose top-level bounds. `requirements.lock` is the deploy artifact and is what the Dockerfile installs. The deployed image runs Python 3.12, so the lock **must** be resolved against Python 3.12. A lock generated under a different Python version can pin wheels that don't exist for cp312, which breaks the Docker build.

Recommended (`uv` handles the Python version explicitly):

```bash
uv pip compile --python-version 3.12 requirements.txt -o requirements.lock
```

Then regenerate the pinned closure in `pyproject.toml` with `uv pip compile pyproject.toml --universal --python-version 3.12 --no-header --no-annotate -c requirements.lock`; `tests/test_packaging.py` fails when the two disagree.

Alternative (`pip-tools`, which must run inside a Python 3.12 environment):

```bash
python3.12 -m venv .venv-3.12
source .venv-3.12/bin/activate
pip install pip-tools
pip-compile --output-file=requirements.lock requirements.txt
deactivate
```

## Deployment

See `docs/DEPLOYMENT.md` for the Docker Compose plus reverse-proxy or tunnel
setup. The server is stateless and read-only, so it also runs fine as a single
local container for development.

## Endpoint

Once deployed, connect any MCP client to `https://<your-host>/mcp` with no auth.
