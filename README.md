# alibaba-token-plan-estimator

**What one Alibaba Token Plan credit really buys — measured on a live plan, not guessed.**

Alibaba's Token Plan bills in "Credits" and publishes no per-model price table. This
project measured it: `probe.py` reads the plan's quota ledger, makes controlled calls
through the Token Plan gateway (the same Anthropic-compatible endpoint and `sk-sp-` key
your coding agent uses), and reads the ledger again once each call's cost has posted.

The result: a verified price table for 8 current models (output / input / cached input,
day and night), the night window proven at both boundaries, and a set of billing
behaviours Alibaba doesn't document. **Read the full report:
[`docs/FINDINGS.md`](docs/FINDINGS.md)** — or grab the workbook
[`results/token-plan-costs.xlsx`](results/token-plan-costs.xlsx).

## Headline numbers

Credits per 1M tokens, day rates (night ×0.4 on Qwen, ×0.5 on DeepSeek v4 between
15:00–01:00 CET — verified on the account, not just the docs):

| Model | Output | Input | Cached input | rel |
|---|---:|---:|---:|---:|
| qwen3.8-flash | **277.7** | 82.2 | 10.2 | 1.00× |
| deepseek-v4.1-flash-1017 / -1214 | 822.2 | 205.7 | 4.4 | 2.96× |
| deepseek-v4-pro-0813 | 2,774.2 | 924.7 | – | 9.99× |
| glm-5.3 / glm-5.4 ¹ | 2,877 | 822 | – | 10.4× |
| qwen4-max | 3,271.5 | 1,090.5 | – | 11.78× |
| qwen3.8-max | 3,599.4 | 1,199.6 | – | 12.96× |

¹ GLM cannot switch thinking off on this gateway; its output rate includes thinking
tokens.

Other findings: one credit ≈ **$0.0015 of official list price** (~5× face value);
billing is **deterministic** to the last digit; the gateway **caches prompts** in fixed
blocks; **billing follows the key type** (ordinary `sk-` keys bill the free tier first,
only `sk-sp-` keys bill the plan); the ledger posts each call's cost **~7 s after the
call**, which biased our first pass 25–33% low.

## How it works

Three call shapes, each billed per token, give three rates in credits per 1M tokens:

| Shape | Call | Rate |
|---|---|---|
| `out` | short prompt, exactly 400 output tokens | **output** |
| `in_fresh` | a ~1,300–2,800 token prompt regenerated per call | **input** |
| `in_repeat` | the same prompt again | **cached input** |

Output and input are solved together from the first two shapes, so any real usage mix
can be priced. The probe **waits for the ledger to settle around every call** (a cost
posts ~7 s after the call), always stops output at `max_tokens` (identical token mix
every run), and disables thinking unless the model refuses (GLM).

## Usage

```bash
npm i -g bailian-cli                              # official CLI, `bl` — quota reads only
bl auth login --oauth --console-site international
export ALIBABA_TOKEN_PLAN_API_KEY=sk-sp-...       # or ~/.qwen/settings.json env block

python3 probe.py probe --models qwen3.8-flash,deepseek-v4.1-flash-1214 \
    --plan-credits 20000 --budget-credits 6       # ~2 credits, ~5 min
python3 probe.py report                           # markdown rate table
python3 probe.py report --usd --json
```

Every measurement is timestamped in UTC+8 and local time with its pricing window; day
and night are never mixed. `--budget-credits` stops a run once it has spent that much.
Keep the account idle while a probe runs. A scheduled day/night check is available:
`cron_probe.sh` (sets its own PATH for cron) + `cron_cleanup.sh` (removes the schedule
after one day).

## Files

- [`probe.py`](probe.py) — the whole tool (standard library only)
- [`models.json`](models.json) — probe candidates + documented night discounts
- [`docs/FINDINGS.md`](docs/FINDINGS.md) — **the readable report**
- [`results/token-plan-costs.xlsx`](results/token-plan-costs.xlsx) — workbook: day/night
  cost reference + official prices + benchmark scores
- `results/REPORT.md` — generated rate table; `results/probe_results.json` — raw data

## Caveats

- Rates are for plain chat calls; thinking, tool calls and built-in tools bill
  differently (GLM always runs thinking-on here).
- Cached input is a remainder method and the cache block size is model-specific.
- Video/image models settle asynchronously and cost far more; not measured.
- The plan's ToS allows interactive use in coding agents only — keep probe volume
  modest (this whole study cost ~0.4% of a Lite month).
- Measured on a Lite plan, Singapore region, 2026-12-16/17; Alibaba changes prices and
  windows without much notice.
