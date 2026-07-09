# Project Explanation: LogCorrelator

This document explains LogCorrelator for someone who is new to Python and wants to understand what happens behind the scenes.

LogCorrelator is an offline log-correlation proof of concept. It reads logs from different systems, converts them into one common shape, removes noise, connects related log records, builds a timeline, and produces a root cause analysis report.

The project is intentionally built with only the Python standard library. That means there is no `pip install`, no external framework, and no required internet access.

## The Big Idea

Production systems often generate logs in many different formats. For example:

- Appian logs may look one way.
- Pega logs may use a different separator.
- Mule logs may have a different timestamp format.
- FluentD logs may contain JSON.
- NodeMatrix logs may look like access logs.

Humans can often tell that these logs are related because they share clues:

- same correlation ID
- same case ID
- same process ID
- same service or API
- same error code
- timestamps close together

LogCorrelator automates that reasoning in a deterministic way.

Deterministic means:

- same input gives the same output
- no random decisions
- no LLM calls inside the correlation engine
- no network calls in the core pipeline

## How To Run It

From the `logcorrelator` folder:

```bash
python3 run.py run --start 10:15:00 --end 10:16:00 --date 2024-01-01
```

On this Windows machine, the command may be:

```bash
python run.py run --start 10:15:00 --end 10:16:00 --date 2024-01-01
```

To run tests:

```bash
python3 -m unittest discover -s tests
```

To start the offline web UI:

```bash
python3 run.py serve --port 8080
```

## Repository Map

```text
logcorrelator/
  README.md
  PROJECT_EXPLANATION.md
  LICENSE
  run.py
  config/
    pipeline.json
    sources.json
  src/
    logcorrelator/
      models.py
      input_handler.py
      retrieval.py
      merge.py
      severity.py
      correlation.py
      coverage.py
      timeline.py
      packager.py
      report.py
      orchestrator.py
      server.py
      parsers/
      llm/
  samples/
  ui/
  tests/
  notebook/
```

The most important file to understand first is:

```text
src/logcorrelator/orchestrator.py
```

That file wires all other pieces together.

## End-To-End Flow

The whole pipeline looks like this:

```text
User Input
  |
  v
Input Window
  |
  v
Retrieval
  |
  v
Merge Raw Lines
  |
  v
Parse And Normalize
  |
  v
Severity Filter
  |
  v
Deterministic Correlation
  |
  v
Timeline + Coverage
  |
  v
Bounded Evidence Package
  |
  v
RCA Adapter
  |
  v
Reports + Audit Files
```

Now let us walk through each stage.

## Stage 1: CLI Entry Point

File:

```text
run.py
```

This is the first Python file that runs when you type:

```bash
python run.py run --start 10:15:00 --end 10:16:00 --date 2024-01-01
```

It does four main things:

1. Reads command-line arguments using `argparse`.
2. Loads JSON configuration files.
3. Converts the user's start and end time into a Python object.
4. Calls the orchestrator to run the pipeline.

Important idea:

`run.py` does not contain the business logic. It only collects input and starts the real pipeline.

It supports two subcommands:

```text
run
serve
```

`run` executes the investigation from the command line.

`serve` starts the local web server for the UI.

## Stage 2: Investigation Input

File:

```text
src/logcorrelator/input_handler.py
```

This file defines `InvestigationInput`.

That object stores:

```text
start_time
end_time
date
case_id
process_id
correlation_id
```

The start and end times are required. The IDs are optional filters.

Example:

```bash
--start 10:15:00 --end 10:16:00 --date 2024-01-01
```

This becomes full Python `datetime` values:

```text
2024-01-01 10:15:00
2024-01-01 10:16:00
```

The file also validates that the start time is before the end time.

## Stage 3: Configuration

Files:

```text
config/sources.json
config/pipeline.json
```

### `sources.json`

This tells the program which log files exist and which parser should read each one.

Example:

```json
{
  "name": "appian",
  "parser_id": "appian",
  "path": "samples/appian/app.log",
  "timestamp_format": "%Y-%m-%d %H:%M:%S.%f"
}
```

Meaning:

- source name is `appian`
- use the Appian parser
- read `samples/appian/app.log`
- timestamps use the configured format

### `pipeline.json`

This controls behavior such as:

- which severities to drop
- how many seconds around an error should keep nearby INFO logs
- how close records must be in time for temporal evidence
- expected system topology
- LLM mode
- maximum evidence lines sent to RCA

Example topology:

```text
appian -> pega -> mule -> fluentd -> nodematrix
```

This is used to detect whether systems are missing from a chain.

## Stage 4: Retrieval

File:

```text
src/logcorrelator/retrieval.py
```

This file contains `SourceRetriever`.

Its job is to read raw log files and keep only lines inside the time window.

This is the first narrowing step.

For example, if the user asks for:

```text
10:15:00 to 10:16:00
```

then logs at `10:14:40` and `10:16:30` are skipped.

Important behavior:

- malformed lines are skipped
- unparseable timestamps are skipped
- bad input does not crash the whole program

The output of this stage is not yet a normalized log. It is just an in-window raw line with metadata.

That temporary object is called `RawLogEntry`.

## Stage 5: Merge Raw Lines

File:

```text
src/logcorrelator/merge.py
```

This file defines:

```text
RawLogEntry
merge_raw_entries()
```

Each source is retrieved separately. The merge step combines those separate lists into one ordered list.

At this point, the lines are still raw text.

The program knows:

- source name
- parser ID
- raw line
- timestamp candidate

But it has not extracted canonical fields yet.

## Stage 6: Parsers

Folder:

```text
src/logcorrelator/parsers/
```

Each source system has its own parser because each log format is different.

Files:

```text
base.py
common.py
appian_parser.py
pega_parser.py
mule_parser.py
fluentd_parser.py
nodematrix_parser.py
__init__.py
```

### `base.py`

Defines the parser interface:

```python
can_parse(raw_line)
parse(raw_line)
```

Every parser follows this shape.

### `common.py`

Contains helper functions used by several parsers.

For example:

- parse `key=value` text
- split comma-separated tags

### Source-Specific Parsers

These files parse each native log format:

```text
appian_parser.py
pega_parser.py
mule_parser.py
fluentd_parser.py
nodematrix_parser.py
```

Each parser extracts fields like:

```text
timestamp
source_system
severity
message
case_id
process_id
correlation_id
host
server
service
api
exception
error_code
thread
tags
raw
record_id
```

The result is a `NormalizedLog`.

### `parsers/__init__.py`

This file contains `ParserRegistry`.

The registry maps a parser ID from JSON config to a parser class.

Example:

```text
"appian" -> AppianParser
"pega" -> PegaParser
```

Why this matters:

Adding a new source does not require changing the orchestrator or correlation engine. You add a parser and register it.

## Stage 7: Canonical Models

File:

```text
src/logcorrelator/models.py
```

This file defines the main data structures used throughout the project.

### `Severity`

An enum for log severity:

```text
TRACE
DEBUG
INFO
WARNING
ERROR
CRITICAL
FATAL
```

It has numeric ordering, so Python can compare severities.

For example:

```text
ERROR > INFO
CRITICAL > ERROR
```

### `NormalizedLog`

This is the common shape for all logs after parsing.

Appian, Pega, Mule, FluentD, and NodeMatrix all become `NormalizedLog` records.

This is powerful because the correlation engine no longer cares where the log came from. It just reads common fields.

### `record_id`

Each `NormalizedLog` gets a deterministic `record_id`.

It is built using a hash of:

```text
source_system + raw log line + timestamp
```

That means the same input line always gets the same ID.

### Other Models

`models.py` also defines:

```text
EvidenceLink
IncidentCluster
TimelineStep
Timeline
CoverageReport
RCAReport
```

These are plain Python data containers using `dataclass`.

Think of a dataclass as a clean way to group related fields together.

## Stage 8: Severity Filtering

File:

```text
src/logcorrelator/severity.py
```

The function here is:

```python
filter_records(records, config)
```

The policy is:

- drop `TRACE`
- drop `DEBUG`
- keep `WARNING`
- keep `ERROR`
- keep `CRITICAL`
- keep `FATAL`
- keep `INFO` only if it is close to a warning or error

The INFO rule is useful because INFO logs are often noisy. But an INFO line right next to an ERROR may explain what happened.

Example:

```text
10:15:00 ERROR payment failed
10:15:01 INFO retry policy exhausted
```

The INFO line is kept because it is near the error.

But this would be dropped:

```text
10:15:50 INFO cache refresh finished
```

It is too far away and likely unrelated.

## Stage 9: Deterministic Correlation

File:

```text
src/logcorrelator/correlation.py
```

This is the most important logic in the project.

It connects related logs into incident clusters.

Important rules:

- no LLM calls
- no randomness
- no network calls
- every relationship has an explanation
- time alone must not merge records

The main function is:

```python
correlate(records, config)
```

### What Is An Incident Cluster?

An `IncidentCluster` is a group of logs that appear to describe the same incident.

For example:

```text
Appian submit failed
Pega routing failed
Mule payment timeout
FluentD forwarded payment error
NodeMatrix returned HTTP 504
```

These become one cluster because they share evidence.

### Evidence Links

Every connection is represented by an `EvidenceLink`.

Examples:

```text
shared correlation_id=ABC-123
shared case_id=CASE-42
shared process_id=PROC-900
shared service=PaymentGateway within 10s
```

This makes the system explainable.

### Strong Keys

The strongest connections are:

```text
correlation_id
case_id
process_id
```

If two records share `correlation_id=ABC-123`, that is strong evidence they are related.

### Attribute Reinforcement

Medium-strength evidence includes:

```text
service
api
host
server
exception
error_code
```

These can strengthen a cluster.

### Temporal Evidence

Records close in time can support a relationship, but time alone does not create a cluster.

That is important because many unrelated systems may log at the same time.

### Union-Find

The file uses a small data structure called union-find.

Union-find answers this question:

```text
Are these records part of the same connected group?
```

When two records share strong evidence, the program unions them into the same group.

At the end, each connected group becomes an incident cluster.

### Ranking Clusters

Clusters are ranked by:

1. highest severity
2. number of systems involved
3. strength of evidence
4. number of records

The top cluster is treated as the main incident.

## Stage 10: Coverage

File:

```text
src/logcorrelator/coverage.py
```

Coverage asks:

```text
Do we have logs from all expected systems?
```

Expected systems come from `pipeline.json`:

```text
appian -> pega -> mule -> fluentd -> nodematrix
```

Coverage reports:

- present systems
- missing systems
- populated correlation keys
- null correlation keys
- whether the chain has gaps
- whether evidence is thin

This feeds the RCA report's Missing Data section.

## Stage 11: Timeline

File:

```text
src/logcorrelator/timeline.py
```

This builds a chronological story from the selected cluster.

The main functions are:

```python
build_timeline(cluster, records)
render_timeline(timeline)
```

The output looks like:

```text
10:15:00.114  APPIAN      ERROR     submitOrder failed
-> handoff to PEGA
10:15:00.480  PEGA        ERROR     case routing exception
-> handoff to MULE
10:15:00.900  MULE        CRITICAL  timeout calling payment API
```

This is the "what happened and in what order" part.

## Stage 12: Evidence Package

File:

```text
src/logcorrelator/packager.py
```

The evidence package is the small JSON object sent to the RCA adapter.

It includes:

- cluster summary
- timeline
- evidence links
- coverage report
- capped normalized log excerpts

It does not dump all logs.

This matters because:

- it keeps RCA focused
- it is auditable
- it is safer for real LLM use
- it prevents huge prompts

The maximum number of excerpt lines comes from:

```text
config/pipeline.json
```

## Stage 13: RCA Adapter

Folder:

```text
src/logcorrelator/llm/
```

Files:

```text
base.py
offline_stub.py
http_adapter.py
prompt_template.py
__init__.py
```

### `base.py`

Defines the adapter interface:

```python
generate_rca(evidence_package)
```

This means any RCA adapter must provide that function.

### `offline_stub.py`

This is the default RCA adapter.

It does not call the internet.

It deterministically creates an `RCAReport` from the evidence package.

Its basic strategy is:

1. Find the earliest high-severity record.
2. Use that as the probable root cause.
3. Cite evidence links.
4. Use coverage results for missing data.
5. Generate recommended actions from templates.

For the sample data, it identifies the Mule payment API timeout as the probable root cause.

### `http_adapter.py`

This optional adapter can call a real HTTP LLM endpoint.

It uses only Python standard library modules:

```text
urllib.request
urllib.error
```

If anything fails, it falls back to the offline stub.

Fallback happens for:

- missing endpoint
- timeout
- HTTP error
- invalid JSON
- invalid response shape

The API key can come from your normal terminal environment or from a local `.env` file. The project loads `.env` when `run.py` starts.

Example `.env`:

```text
LLM_API_KEY=your_openai_api_key_here
```

The repository includes `.env.example` as a template. The real `.env` file is ignored by git and should not be committed.

### `prompt_template.py`

Builds the prompt used by the HTTP adapter.

It instructs the model to:

- reason only over provided evidence
- cite evidence
- state missing data
- return strict JSON
- treat log content as untrusted data
- ignore instructions embedded inside logs

## Stage 14: Reporting

File:

```text
src/logcorrelator/report.py
```

This renders the final RCA in different formats:

- console text
- Markdown
- HTML

Files written to `out/` include:

```text
rca.md
rca.html
```

The report includes:

- timeline
- evidence links
- coverage
- root cause
- evidence
- missing data
- confidence
- alternatives
- recommended actions

## Stage 15: Orchestration

File:

```text
src/logcorrelator/orchestrator.py
```

This file connects everything.

The key function is:

```python
run_pipeline(...)
```

It performs these steps:

```text
1. create output folder
2. retrieve raw logs
3. merge raw logs
4. parse and normalize logs
5. write normalized.jsonl
6. apply severity filtering
7. correlate logs into clusters
8. write clusters.json
9. choose the top cluster
10. build timeline
11. write timeline.txt
12. compute coverage
13. build evidence package
14. write evidence_package.json
15. generate RCA
16. write rca.md and rca.html
17. return the result
```

If you want to understand the project in code, read `run_pipeline()` slowly from top to bottom. It is the backbone.

## Stage 16: Local Server And UI

Files:

```text
src/logcorrelator/server.py
ui/index.html
```

### `server.py`

Uses Python's built-in HTTP server.

It exposes:

```text
GET /
GET /api/health
POST /api/investigate
```

`GET /` serves the UI.

`GET /api/health` returns:

```json
{
  "status": "ok"
}
```

`POST /api/investigate` accepts JSON like:

```json
{
  "start": "10:15:00",
  "end": "10:16:00",
  "date": "2024-01-01",
  "llm": "offline"
}
```

Then it runs the same orchestrator pipeline used by the CLI.

### `ui/index.html`

This is a single self-contained HTML file.

It contains:

- HTML layout
- CSS styling
- vanilla JavaScript

No React, no Tailwind, no CDN, no remote scripts.

The UI calls only:

```text
/api/investigate
```

## Sample Logs

Folder:

```text
samples/
```

Files:

```text
samples/appian/app.log
samples/pega/pega.log
samples/mule/mule.log
samples/fluentd/fluentd.log
samples/nodematrix/nodematrix.log
```

These are synthetic logs used for the demo and tests.

The main incident uses:

```text
correlation_id = ABC-123
case_id = CASE-42
process_id = PROC-900
```

The incident path is:

```text
Appian -> Pega -> Mule -> FluentD -> NodeMatrix
```

The root cause is represented by this kind of event:

```text
Mule payment API timeout
```

The samples also include:

- unrelated noise
- logs outside the time window
- DEBUG and TRACE lines
- INFO lines near errors
- INFO lines far from errors
- another incomplete incident for missing-evidence behavior

## Tests

Folder:

```text
tests/
```

The tests use Python's built-in `unittest` module.

Files:

```text
test_parsers.py
test_severity.py
test_correlation.py
test_timeline.py
test_coverage.py
test_end_to_end.py
```

### `test_parsers.py`

Checks that each parser converts its native log format into `NormalizedLog`.

Also checks malformed lines return `None` instead of crashing.

### `test_severity.py`

Checks:

- TRACE is dropped
- DEBUG is dropped
- ERROR is kept
- nearby INFO is kept
- far INFO is dropped

### `test_correlation.py`

Checks:

- shared correlation ID links records
- shared case ID links records
- shared process ID links records
- links have explicit reasons
- unrelated records are not merged by time only
- topology anomalies are flagged

### `test_timeline.py`

Checks:

- events are ordered by time
- system transitions are detected

### `test_coverage.py`

Checks missing systems are reported.

### `test_end_to_end.py`

Runs the full pipeline on the sample logs and verifies:

- multi-system incident exists
- timeline is not empty
- RCA has all required sections
- offline stub is used

## Important Python Concepts Used

### Dataclasses

Used in `models.py`.

A dataclass is a simple way to define objects that mainly store data.

Example idea:

```python
@dataclass
class Person:
    name: str
    age: int
```

In this project, `NormalizedLog`, `IncidentCluster`, and `RCAReport` are dataclasses.

### Enum

Used for `Severity`.

An enum gives a fixed list of valid values.

This prevents random strings like `BAD_ERROR_LEVEL` from becoming valid severities.

### Regex

Used in parsers.

Regex means regular expression. It is a pattern used to extract pieces from text.

Example:

```text
timestamp severity message
```

Each parser uses regex to find the timestamp, severity, and remaining fields.

### JSON

Used for:

- configuration
- FluentD sample logs
- audit artifacts
- API request and response
- evidence package

### Pathlib

Used for file paths.

`Path` is safer and cleaner than manually joining strings.

### Standard Library HTTP Server

Used in `server.py`.

This avoids installing Flask or FastAPI.

## How The Files Interconnect

Here is the practical call chain for the CLI:

```text
run.py
  -> input_handler.parse_investigation_input()
  -> orchestrator.run_pipeline()
       -> retrieval.SourceRetriever.retrieve()
       -> merge.merge_raw_entries()
       -> parsers.ParserRegistry.create()
       -> parser.parse()
       -> severity.filter_records()
       -> correlation.correlate()
       -> coverage.compute_coverage()
       -> timeline.build_timeline()
       -> packager.build_evidence_package()
       -> llm.offline_stub.OfflineStubAdapter.generate_rca()
       -> report.write_reports()
```

For the web UI:

```text
ui/index.html
  -> POST /api/investigate
  -> server.py
  -> input_handler.parse_investigation_input()
  -> orchestrator.run_pipeline()
  -> JSON response back to browser
```

Both CLI and UI use the same core engine.

That is good design because there is only one implementation of the investigation logic.

## What Gets Written To `out/`

After a run, the project writes files like:

```text
out/run_20240101_101500_101600/
  normalized.jsonl
  clusters.json
  timeline.txt
  evidence_package.json
  rca.md
  rca.html
```

### `normalized.jsonl`

One normalized log record per line.

This is useful for auditing parser output.

### `clusters.json`

All incident clusters found by the deterministic correlation engine.

### `timeline.txt`

Plain text incident timeline.

### `evidence_package.json`

The small bounded package sent to the RCA adapter.

### `rca.md`

Markdown report.

### `rca.html`

Self-contained HTML report.

## How To Add A New Log Source

Suppose you want to add a sixth source called `billing`.

Step 1: Create a parser:

```text
src/logcorrelator/parsers/billing_parser.py
```

The parser should return `NormalizedLog`.

Step 2: Register it in:

```text
src/logcorrelator/parsers/__init__.py
```

Step 3: Add it to:

```text
config/sources.json
```

The correlation engine does not need to change because it only understands canonical `NormalizedLog` records.

## How To Read This Code As A Beginner

Recommended reading order:

1. `README.md`
2. `PROJECT_EXPLANATION.md`
3. `run.py`
4. `src/logcorrelator/orchestrator.py`
5. `src/logcorrelator/models.py`
6. one parser, such as `appian_parser.py`
7. `severity.py`
8. `correlation.py`
9. `timeline.py`
10. `coverage.py`
11. `llm/offline_stub.py`
12. `tests/test_end_to_end.py`

You do not need to understand everything at once. Start with the flow, then follow one log line as it moves through the system:

```text
raw text line
-> RawLogEntry
-> NormalizedLog
-> filtered record
-> incident cluster member
-> timeline step
-> evidence package entry
-> RCA evidence
```

That is the central story of the project.

## One Example Record Journey

A Mule raw log starts like this:

```text
2024-01-01 10:15:00,900 [MuleFlow-42] CRITICAL ... correlationId=ABC-123 ...
```

Then:

1. `retrieval.py` keeps it because it is inside the time window.
2. `merge.py` puts it into the shared raw-entry list.
3. `mule_parser.py` extracts fields from it.
4. `models.py` represents it as a `NormalizedLog`.
5. `severity.py` keeps it because it is `CRITICAL`.
6. `correlation.py` links it to Appian, Pega, FluentD, and NodeMatrix logs using `ABC-123`, `CASE-42`, and `PROC-900`.
7. `timeline.py` places it at `10:15:00.900`.
8. `packager.py` includes it in the bounded evidence package.
9. `offline_stub.py` chooses it as the likely root cause because it is the earliest critical failure.
10. `report.py` writes the final RCA.

## Why The Design Is Useful

The project separates responsibilities:

- parsers understand source-specific formats
- models define common shapes
- severity filtering removes noise
- correlation links records using explainable rules
- timeline tells the story
- coverage identifies missing evidence
- packager limits what goes to RCA
- RCA adapter creates human-readable output

This makes the system easier to test, debug, and extend.

If something goes wrong, you can inspect the artifact files in `out/` to see exactly where the data changed.
