English · [繁體中文](README.zh-TW.md)

# Incident Lab | A read-only AI operations assistant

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

## Reproduce offline

Use Python 3.10+ and .NET 10 SDK 10.0.302 with a compatible patch version. Run from this repository's root. The first restore requires NuGet access. The verification command builds in Release, runs xUnit and Python tests, checks expected failures and regenerates the frozen report without a model or credentials.

```sh
python verify.py
python -B pilot/wire.py
python -B report.py docs/pilot.jsonl
```

## Design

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

## Limits

The controls are intentionally conservative. Three alerts share identical text. Four paired events, one decision per arm and provisional labels cannot measure real-world effectiveness. The support check tests cited IDs and structured evidence, not natural-language entailment. No human decision, deployment, full 20-event evaluation or automatic recovery action is implied. See [the method and failure cases](docs/method.md).
