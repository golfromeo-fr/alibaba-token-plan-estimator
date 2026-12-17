# What one Alibaba Token Plan credit really buys — measured, not guessed

*Independent measurements on a live Token Plan (Personal Edition, Lite, Singapore region),
December 2026. All numbers come from this repo's `probe.py` reading the plan's own quota
ledger around controlled calls. Data: [`results/`](../results/). Prices and windows were
current on 2026-12-17; Alibaba changes these without much notice.*

## TL;DR

- **Credits are opaque**: the API exposes only a full-precision *percentage* of your
  monthly quota — no per-model price list, no absolute credits. We measured the missing
  table ourselves: credits burned per call, from the ledger's own deltas.
- **One credit ≈ $0.0015 of official list price** (~5× its $6-per-20,000 face value),
  and the factor is consistent across models — the plan effectively resells list prices
  at a deep, uniform-ish discount.
- **Night really is cheaper, and the clock is Singapore's, not yours**: 22:00–08:00
  UTC+8 = **15:00–01:00 CET**. Verified at both boundaries by watching the cost rise
  exactly at 01:00 CET. Qwen models: ×0.40. DeepSeek v4: ×0.50. GLM/qwen4-max: no
  discount.
- **Savings hierarchy**: prompt caching (×~0.12 of fresh input) > night window (×0.4–0.5)
  > model choice (13× spread).
- **Billing is deterministic**: two identical calls cost the same credit to the last
  digit. The ledger posts each call's cost as one lump sum ~7 s after it returns.

## The measured price table

Credits per 1M tokens through the Token Plan gateway (Anthropic protocol), thinking off
(except GLM, which only accepts thinking-on). "Cached input" = tokens the gateway served
from its prompt cache on a repeated prompt. Day = 08:00–22:00 UTC+8, night = 22:00–08:00
UTC+8. Night values marked *measured* come from runs inside the verified window; others
are projections (day × documented discount) and matched measurement within 0.3% where
checked.

| Model | Output (day) | Input (day) | Cached input (day) | rel | Night output | Night input |
|---|---:|---:|---:|---:|---:|---:|
| qwen3.8-flash | **277.7** | 82.2 | 10.2 | 1.00× | 111.1 *(measured)* | 32.9 *(measured)* |
| deepseek-v4.1-flash-1017 | 822.2 | 205.7 | – | 2.96× | 411.1 *(projected)* | 102.9 *(projected)* |
| deepseek-v4.1-flash-1214 | 822.2 | 205.7 | 4.4 | 2.96× | 410.8 *(measured)* | 102.5 *(measured)* |
| deepseek-v4-pro-0813 | 2,774.2 | 924.7 | – | 9.99× | 1,387.1 *(projected)* | 462.4 *(projected)* |
| glm-5.3 ¹ | 2,876.7 | 822.2 | – | 10.36× | = day (no discount) | = day |
| glm-5.4 ¹ | 2,878.9 | 821.5 | – | 10.37× | = day | = day |
| qwen4-max | 3,271.5 | 1,090.5 | – | 11.78× | = day | = day |
| qwen3.8-max | 3,599.4 | 1,199.6 | – | 12.96× | 1,439.8 *(projected)* | 479.8 *(projected)* |

¹ GLM cannot run thinking-off on this gateway (HTTP 400 "enable_thinking ... restricted
to True"), so its output rate includes thinking tokens.

**Same model, different builds**: deepseek-v4.1-flash-1017 and -1214 cost *identically*
— build upgrades within a family are currently free.

## What a typical coding-agent turn costs

Assume one agent turn: 20,000 input tokens (18,000 of them cached — the normal situation
once a session warms up) + 2,000 output tokens. Values in plan credits; "×0.4/×0.5" is
the night multiplier:

| Model | Cached day | Cached night | Uncached day | Uncached night |
|---|---:|---:|---:|---:|
| qwen3.8-flash | 0.90 | 0.36 | 2.20 | 0.88 |
| deepseek-v4.1-flash-1214 | 2.14 | 1.07 | 5.76 | 2.88 |
| glm-5.3 | 22.2 ² | 22.2 | 22.2 | 22.2 |
| qwen4-max | 28.4 ² | 28.4 | 28.4 | 28.4 |
| qwen3.8-max | 31.2 ² | 12.5 | 31.2 | 12.5 |

² Cache not measured for these models (0 for now — treat as upper bound; caching likely
works and would lower them). Uncached = all input at the fresh rate.

On a Lite plan (20,000 credits/month), that's roughly **22,000 cached flash turns per
month**, or ~710 cached qwen4-max turns, or ~640 cached qwen3.8-max turns at night.

## The night window: how we know it's Singapore time

The plan documents "22:00–08:00 (UTC+8)" but never says whose 22:00. We bracketed both
boundaries with sentinel probes (qwen3.8-flash + deepseek-v4.1-flash-1214, identical
calls each time):

| Time (CET) | UTC+8 | Result |
|---|---|---|
| 12:40 / 14:30 (Dec 16) | 19:40 / 21:30 | full price |
| 16:04 | 23:04 | **−60% / −50%** (window opened at 15:00 CET = 22:00 UTC+8) |
| 00:00 / 00:50 (Dec 17) | 07:00 / 07:50 | still discounted |
| **01:10** | **08:10** | **cost rises** — full price |
| 01:30 | 08:30 | full price |

Under a Europe-time window, 16:04 CET would be mid-afternoon (full price) and 01:10 CET
still night (discounted). We observed the opposite at both points. The window follows
**UTC+8**: cheap hours in France are 15:00–01:00, i.e. your afternoon and evening —
Alibaba selling its Chinese nighttime idle capacity (classic peak-load pricing) to
Europe at a discount.

## The three levers, ranked

1. **Prompt caching** — cached input billed at ~12% of fresh input (qwen3.8-flash) and
   ~2% (deepseek-v4.1-flash-1214). The gateway caches in fixed blocks (2,048 tokens on
   Qwen, 1,792 on DeepSeek); prompts under the block size are not cached.
2. **Night window** — ×0.4 / ×0.5 on discounted models, applied to input, output and
   cached tokens alike.
3. **Model choice** — 13× spread from flash to qwen3.8-max; qwen3.8-max is the worst
   value (most expensive *and* weaker than qwen4-max on public coding benchmarks), and
   qwen4-max is ~8% cheaper than qwen3.8-max.

## Gotchas we hit (so you don't have to)

- **Billing follows the key type.** Ordinary `sk-` keys bill each model's *free tier*
  first (1M tokens/model) and never touch the plan. Only `sk-sp-` keys (the ones coding
  agents get from "My Subscriptions") bill plan credits. A frozen plan ledger during
  active use means you're on the wrong key.
- **The ledger lags ~7 s.** A call's cost posts as one lump sum ~7 s after the call
  returns. Reading the ledger immediately after a call undercounts it — this biased our
  first measurement pass 25–33% low before we caught it.
- **The quota API exposes only a percentage** (full precision) plus reset time.
  Credits = pct × plan size; it matches the console's absolute figure exactly.
- **The gateway injects a per-model preamble** (~27–90 tokens) into every prompt.
- **Video/image models settle asynchronously** and cost far more; we did not measure
  them.
- **ToS**: the plan is for interactive use in coding agents; scripted bulk probing is
  technically outside it — keep volume modest (our whole study cost ~0.4% of a Lite
  month).

## Reproduce it

```bash
python3 probe.py probe --models qwen3.8-flash,deepseek-v4.1-flash-1214 \
    --plan-credits 20000 --budget-credits 6     # sentinels, ~2 credits
python3 probe.py report                          # markdown table
```

Details in the [README](../README.md). The workbook
[`results/token-plan-costs.xlsx`](../results/token-plan-costs.xlsx) holds the same data
with official list prices and public benchmark scores for reference.
