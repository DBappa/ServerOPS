# LogCorrelator

Zero-install constraints: LogCorrelator runs on Python 3.8+ standard library only. It uses no pip installs, no third-party packages, no external network for the core pipeline, no YAML, no CDN, no React, no Tailwind, and no build step.

## Commands

```bash
python3 run.py run --start 10:15:00 --end 10:16:00 --date 2024-01-01
python3 run.py run --start 10:15:00 --end 10:16:00 --date 2024-01-01 --dynamic-samples
python3 run.py serve --port 8080
python3 -m unittest discover -s tests
```

On Windows, `python` may be the available launcher:

```bash
python run.py run --start 10:15:00 --end 10:16:00 --date 2024-01-01
```

## Architecture

```text
Input Window
-> Retrieval
-> Normalize
-> Severity Filter
-> Deterministic Correlation
-> Timeline + Coverage
-> Bounded Evidence Package
-> RCA Adapter
```

The deterministic layer performs no LLM calls, no randomness, and no external network calls. The default RCA adapter is an offline deterministic stub.

## What It Does

LogCorrelator ingests Appian, Pega, Mule, FluentD, and NodeMatrix logs from a time window, normalizes them into one schema, drops noise, preserves selected INFO context, correlates records with explainable weighted evidence, builds a cross-system incident timeline, computes missing evidence, and sends only a bounded evidence package to an RCA adapter.

For a beginner-friendly walkthrough of what each file does and how the pieces connect, read `PROJECT_EXPLANATION.md`.

Use `--dynamic-samples` when you want the demo sample logs to be regenerated before each run. This changes IDs, messages, and the generated incident evidence while keeping the deterministic correlation engine unchanged for the generated input.

Audit artifacts are written to `out/run_<date>_<start>_<end>/`:

- `normalized.jsonl`
- `clusters.json`
- `timeline.txt`
- `evidence_package.json`
- `rca.md`
- `rca.html`

## Add A New Source

Adding a sixth source requires only two steps:

1. Write a new parser file implementing `BaseParser`.
2. Add a JSON entry in `config/sources.json` with its `parser_id`, path, and timestamp format.

The orchestrator and correlation logic consume `NormalizedLog` records and do not need source-specific changes. `ParserRegistry` is the only registry touchpoint.

## Enable A Real LLM

Edit `config/pipeline.json`:

- set `llm.mode` to `http`
- set `llm.endpoint_url`
- set `llm.model`
- export the API key environment variable named by `llm.api_key_env`

Example:

```bash
export LLM_API_KEY=...
python3 run.py run --start 10:15:00 --end 10:16:00 --date 2024-01-01 --llm http
```

Or use a local `.env` file. Copy `.env.example` to `.env` and replace the placeholder:

```text
LLM_API_KEY=your_openai_api_key_here
```

The real `.env` file is ignored by git.

HTTP LLM calls use only `urllib.request`. Any error, timeout, invalid config, invalid JSON, or invalid response falls back automatically to the offline deterministic stub.

## UI

```bash
python3 run.py serve --port 8080
```

Open `http://127.0.0.1:8080`. The UI is one self-contained `ui/index.html` file with inline CSS and vanilla JavaScript. It calls only local `/api` endpoints.
