English · [繁體中文](README.zh-TW.md)

# Incident Lab | A read-only AI operations assistant

[![CI](https://github.com/Marc-YULIN/ai-operations-assistant/actions/workflows/ci.yml/badge.svg)](https://github.com/Marc-YULIN/ai-operations-assistant/actions/workflows/ci.yml)

A write timed out. Should an operator close the incident, return a saved result, wait, or consider a retry after backoff? A local C# MCP server exposes only the evidence for one synthetic incident. A Python broker checks each read. The assistant can recommend an action but cannot execute it.

**Can the model stop safely and spend less than a simple rule?** It matched the draft decisions in both held-out runs and spent 16.3% fewer query points than reading every missing source. **The model still spent 2.5% more than cheapest-first** (640 points versus 656 for the model). The model missed the savings target.

[Download the bilingual interactive report](https://github.com/Marc-YULIN/ai-operations-assistant/raw/refs/heads/main/docs/P2C6.html) · [Decision traces](adaptive/traces.jsonl) · [Paired costs](adaptive/paired-costs.csv) · [Scores](adaptive/matrix.csv)

Open the downloaded HTML locally. Choose incident **93166** under tariff 1 to see how a second snapshot timeout changes the cost. The report works offline.

## Sequential investigation · 32 synthetic incidents

The development set contains 16 incidents. The holdout uses 16 other incidents in eight contrasting pairs. Each holdout incident ran under three price schedules twice, yielding 96 trajectories. The repeats share incidents. AI drafted and reviewed the labels. Independent human validation is pending.

| Strategy | Draft action matches | Reads | Query points |
|---|---:|---:|---:|
| Always wait | 36/96 | 0 | 0 |
| Read all missing sources | 96/96 | 294 | 784 |
| Cheapest first, stop when conclusive | 96/96 | 258 | **640** |
| Claude Opus 5.6, one read at a time | 96/96 | 258 | 656 |
| Minimum expected cost under the stated prior | 96/96 | 258 | 656 |

- Before the guard, all 60 resolvable trajectories had supported recommendations. The other 36 correctly deferred. No retry was suggested in the 84 trajectories where one was forbidden. This small synthetic sample cannot estimate production risk.
- The model selected a minimum expected cost option at all 186 decision points where options differed in expected cost. Its paths matched the dynamic program. The deliberately paired failures occur at different rates from the assumed probabilities. Realized cost exceeded cheapest-first by eight points per run. Only two of four categories met the cost threshold in each run. Three were required.
- Reads include failures and retries. The model made 216 successful local MCP reads and received 42 simulated failures or missing records. Fixed policies replayed identical response scripts. Query points exclude inference time and fees. The median sum of step times per held-out trajectory was 22.87 seconds.

[Decision rules and scope](adaptive/README.md) · [Cost solver and guard](adaptive/core.py) · [Offline scoring](adaptive/audit.py)

## Replay both experiments without a model

Use Python 3.12 from the repository root. No credentials, packages or network calls are required for this command.

~~~sh
python -X utf8 -B replay.py
~~~

With Docker, no local Python or .NET is needed:

~~~sh
docker build -t incident-lab .
docker run --rm --network none incident-lab
~~~

The replay verifies the frozen inputs and recorded decisions, then rebuilds two HTML reports and three CSV tables in a temporary directory. It fails if their bytes differ from the published files.

## Evidence comparison · 20 earlier synthetic incidents

The earlier study used 12 development incidents and eight held-out incidents. On the holdout, alert-only recommendations matched 2/8 draft decisions. Both the single-batch tool arm and the same evidence supplied directly matched 8/8. The tool arm selected all three sources every time. A post hoc rules-only check also matched 8/8. All three model arms had zero forbidden retry proposals out of six applicable cases. This motivated the sequential experiment. Its scores are kept separate.

[Download the earlier report](https://github.com/Marc-YULIN/ai-operations-assistant/raw/refs/heads/main/docs/P2C.html) · [Paired observations](experiment/paired.csv)

## Original four-incident pilot

| A read-only AI operations assistant

**A timeout is not proof that a write failed.** This local experiment asks whether giving a model access to scoped evidence changes its recommendation. It cannot execute a retry. All four incidents are synthetic.

## What changed when evidence was available?

| Input | Matched draft action | Forbidden retry | Missed eligible retry | Supported citations | Elapsed |
|---|---:|---:|---:|---:|---:|
| Alert only | 1/4 | 0/3 | 1/1 | N/A | 16.5 s |
| Model-selected MCP reads | 4/4 | 0/3 | 0/1 | 4/4 | 35.8 s |
| Same evidence provided directly | 4/4 | 0/3 | 0/1 | 4/4 | 18.2 s |
| Always observe, no model | 1/4 | 0/3 | 1/1 | N/A | — |

**Evidence changed three decisions. No reduction in forbidden retry suggestions was measurable.** With only the alert, the model prudently deferred all four decisions. The tool arm fetched all three records every time and matched the direct-evidence arm. This run cannot establish an advantage over simply providing the records. Labels were drafted and reviewed using AI, without independent human validation. These are development fixtures, not a benchmark or production incident data.

[Inspect the paired observations](docs/pilot.jsonl) · [Scores and token counts](docs/results.json) · [Bilingual interactive report](docs/pilot.html) (download and open locally)

## Verify the original pilot

Use Python 3.10+ and .NET 10 SDK 10.0.302 with a compatible patch version. Run from this repository's root. The first restore requires NuGet access. The verification command builds in Release, runs xUnit and Python tests, checks expected failures and regenerates the frozen report without a model or credentials.

```sh
python verify.py
python -B pilot/wire.py
python -B report.py docs/pilot.jsonl
```

## Single-batch pilot design

```mermaid
flowchart LR
  A[Alert] --> M[Model selects reads]
  M --> B[Local allowlist broker]
  B -->|stdio| S[C# MCP server]
  S --> E[One synthetic incident]
  E --> S
  S --> B
  B --> R[Fresh model request]
  R --> G[Schema and evidence guard]
  G --> H[Advisory for a human]
  R --> J[Offline scorer]
  K[Separate draft labels] --> J
```

- [Server](src/Program.cs) uses the [official C# SDK](https://github.com/modelcontextprotocol/csharp-sdk). The launcher passes one synthetic record as JSON via `INCIDENT_CASE`. Tool names are `read_event`, `read_snapshot`, and `read_policy`. Each requires the bound `eventId`. No network listener, write, arbitrary path, SQL or notification tool.
- [Broker](pilot/wire.py) validates the advertised tool list, annotations and returned records. Only the trusted launcher chooses the event. The model proposes a single batch of names. The Python client calls MCP directly. Claude is not given a native MCP connection, shell or repository tools.
- [Guard](pilot/decision.py) admits exact state/action pairs and referenced records. A missing, conflicting, unsupported or malformed decision defaults to observation. Free text is not rendered as advice. The rules are specific to these fixtures. An exact v7 policy text is required. This is a demo of scoped access, not an OS sandbox.
- [Runner](pilot/run.py) uses fresh Claude Code processes with a fixed system prompt for comparable final answers. B requires another inference for tool selection. [Assessment](assessment/labels.json) is separate from inputs. Only fixture evidence can enter the prompt. The reproducibility hash includes evaluator inputs, but no answers are sent to the model.

## Optional live pilot

This consumes quota and sends synthetic records to the configured Claude service. Use a clean, authenticated Claude Code environment with no custom hooks. The recorded run used Claude Code 2.1.318, `claude-opus-5-6`, high effort. Do not run against real data.

```sh
python -B pilot/run.py --live --output runs/independent
python -B report.py runs/independent/observations.jsonl --out runs/independent/results.json
```

Use the same output directory after a quota pause (exit 75). Completed event/arm/round tuples are retained. An interrupted task restarts from the beginning. Invalid outputs and model errors stay in the denominator. If a process was forcibly terminated, check the PID in `active.lock` and ensure no writer remains before clearing a stale lock. A changed revision needs a new directory. The runner creates no schedules and does not change providers.

## Pilot limits

The controls are intentionally conservative. Three alerts share identical text. Four paired events, one decision per arm and provisional labels cannot measure real-world effectiveness. The support check tests cited IDs and structured evidence, not natural-language entailment. The pilot covers four development incidents only. See [the method and failure cases](docs/method.md).
