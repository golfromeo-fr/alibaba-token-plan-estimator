# What one Alibaba Token Plan credit really buys — measured, not guessed

*Independent measurements on a live Token Plan (Personal Edition, Lite, Singapore
region), December 2026. All plan numbers come from this repo's `probe.py` reading the
plan's own quota ledger around controlled calls. Data: [`results/`](../results/).
Prices and windows were current on 2026-12-17; Alibaba changes these without much
notice.*

## TL;DR

- **Credits are opaque**: the API exposes only a full-precision *percentage* of your
  monthly quota — no per-model price list, no absolute credits. We measured the missing
  table: credits per 1M tokens, per model, per token class (fresh input, cached input,
  output), day and night.
- **The plan is list price through a per-model exchange rate.** For every token class
  and every model measured, one credit is worth **$0.0014–0.0018 of public API list
  price**, about 5× its $6-per-20,000 face value on Lite.
- **Real usage is almost all input.** Across ~3,400 real coding-agent calls, 91% of
  tokens were cache reads, 9% fresh input and 0.3% output. On that mix a call costs
  2.5 credits on qwen3.8-flash and 37 on qwen3.8-max; output is only 4–11% of the bill.
- **10,000 credits are worth $13.76–18.27 of public API calls by day**, and up to
  $45.69 at night — see [what 10,000 credits are worth](#what-10000-credits-are-worth-at-public-api-prices).
- **Night really is cheaper, and the clock is Singapore's, not yours**: 22:00–08:00
  UTC+8 = **15:00–01:00 CET**. Verified at both boundaries by watching the cost rise
  exactly at 01:00 CET. Qwen 3.8 models: ×0.40. DeepSeek v4: ×0.50. GLM and qwen4-max:
  no discount.
- **Savings hierarchy**: prompt caching (cached tokens cost 2–20% of fresh input,
  depending on the model) > night window (×0.4–0.5) > model choice.
- **Billing is deterministic**: two identical calls cost the same credit to the last
  digit. The ledger posts each call's cost as one lump sum ~7 s after it returns.

## The measured price table

Credits per 1M tokens through the Token Plan gateway (Anthropic protocol), thinking
off (except GLM, which only accepts thinking-on). "Cached input" = tokens the gateway
served from its prompt cache on a repeated prompt. Day = 08:00–22:00 UTC+8, night =
22:00–08:00 UTC+8.

| Model | Output (day) | Input (day) | Cached input (day) | rel (output) |
|---|---:|---:|---:|---:|
| qwen4-35b-a3b ² | **261.7** | 43.6 | 2.2 (5.0% of input) | 1.00× |
| qwen3.8-flash | 277.7 | 82.2 | 10.2 (12.4% of input) | 1.06× |
| deepseek-v4.1-flash-1017 | 822.2 | 205.7 | 4.1 † (2%) | 3.14× |
| deepseek-v4.1-flash-1214 | 822.2 | 205.7 | 4.4 (2.1%) | 3.14× |
| deepseek-v4-pro-0813 | 2,774.2 | 924.7 | 92.5 † (10%) | 10.60× |
| glm-5.3 ¹ | 2,876.7 | 822.2 | 164.4 † (20%) | 10.99× |
| glm-5.4 ¹ | 2,878.9 | 821.5 | 164.3 † (20%) | 11.00× |
| qwen4-max | 3,271.5 | 1,090.5 | 54.5 (5.0%) | 12.50× |
| qwen3.8-max | 3,599.4 | 1,199.6 | 150.0 † (12.5%) | 13.75× |

² qwen4-35b-a3b (the open-source Qwen4 35B MoE) is callable on the plan gateway since
~2026-12-18, though the help page does not list it yet. It is the cheapest model on the
plan by a wide margin — input 1.9× cheaper than flash, and 13.75× cheaper than
qwen3.8-max. Its cache block is 2,560 tokens (vs 2,048 on Qwen 3.8, 1,792 on DeepSeek).
No night discount is documented for it; night = day until measured otherwise.
† Cached rate not yet measured on the plan: the public API's published cache-hit
ratio applied to the measured input rate. Where it *has* been measured (flash,
deepseek-v4.1-flash-1214, qwen4-max, qwen4-35b-a3b) the plan matches the public ratio
to within a tenth of a percent.
¹ GLM cannot run thinking-off on this gateway (HTTP 400 "enable_thinking ...
restricted to True"), so its output rate includes thinking tokens.

**Night rates** (same order): qwen3.8-flash 111.1 / 32.9 / 4.1; deepseek-v4.1-flash
410.8 / 102.5 / 2.2 (measured, both builds priced alike); deepseek-v4-pro-0813
1,387.1 / 462.4 and qwen3.8-max 1,439.8 / 479.8 (documented multiplier, not yet
measured); qwen4-max = day (measured); GLM = day (no documented discount, not yet
measured).

## What a real workload costs

The first version of this report priced "10,000 credits of output". Nobody spends
credits that way. Real agent traffic is dominated by context that is re-sent every
turn and mostly served from cache. We took the mix from ~3,400 real coding-agent
calls (opencode, 83 sessions, several models):

| Per call | Tokens | Share of tokens |
|---|---:|---:|
| Fresh input | 12,688 | 8.8% |
| Cached input | 131,075 | 90.9% |
| Output, reasoning included | 484 | 0.3% |

What one such call costs on the plan, and where the credits go:

| Model | Day | Night | Fresh / cached / output share of the bill | Calls per 20,000 credits (day / night) |
|---|---:|---:|---|---|
| **qwen4-35b-a3b** | **0.97** | **0.97** | 57% / 30% / 13% | 20,600 / 20,600 |
| qwen3.8-flash | 2.51 | 1.00 | 42% / 53% / 5% | 7,970 / 20,000 |
| deepseek-v4.1-flash-1017 | 3.55 | 1.77 | 74% / 15% / 11% | 5,630 / 11,300 |
| deepseek-v4.1-flash-1214 | 3.58 | 1.79 | 73% / 16% / 11% | 5,590 / 11,170 |
| qwen4-max | 22.57 | 22.57 | 61% / 32% / 7% | 890 / 890 |
| deepseek-v4-pro-0813 † | 25.20 | 12.60 | 47% / 48% / 5% | 790 / 1,590 |
| glm-5.3 / glm-5.4 † | 33.36 | 33.36 | 31% / 65% / 4% | 600 / 600 |
| qwen3.8-max † | 36.62 | 14.65 | 42% / 54% / 5% | 550 / 1,370 |

This reorders the models compared with the output-only view:

- **qwen4-35b-a3b is the budget king**: 0.97 credits per real agent call, 2.6× cheaper
  than flash and 37× cheaper than qwen3.8-max, day and night. Whether its quality fits
  your task is the open question (public benchmarks score it below the 3.8 generation).
- **deepseek-v4.1-flash is only 1.4× flash** on real traffic (3.14× on output):
  its cached tokens cost 2% of fresh input, the lowest of any model here.
- **qwen4-max drops below deepseek-v4-pro** (9.0× vs 10.0× flash) because its cache
  ratio is 5% against DeepSeek Pro's 10%.
- **GLM is the poorest value** on real traffic (13.3× flash): a high cache ratio (20%)
  on a mid-priced input, and no night discount.
- **The order flips at night**: qwen3.8-max falls to 14.65 credits, below qwen4-max
  (22.57), which has no discount.
- Output is 4–11% of the bill everywhere. Picking a model by output price is picking
  by the least important number.

A cold first call (143,763 fresh input tokens, nothing cached yet) costs 11.9
credits on qwen3.8-flash, 30.0 on deepseek-v4.1-flash, 134 on deepseek-v4-pro-0813,
about 120 on GLM, 158 on qwen4-max and 174 on qwen3.8-max. That is between 3.6 (GLM)
and 8.4 (deepseek-v4.1-flash) warm calls' worth, so caching pays off within a session
but short sessions are expensive.

## What 10,000 credits are worth at public API prices

With the real mix above, here is what 10,000 credits buy if the same tokens were
bought at Alibaba Cloud Model Studio **public list prices** (Singapore, International
scope; peak by day, off-peak at night where the public API has it):

| Model | API $ per 10,000 credits — day | — night | × face value (day) |
|---|---:|---:|---:|
| qwen4-max / qwen4-35b-a3b | $13.76 | = day / **$13.76** | 4.6× |
| deepseek-v4-pro-0813 † | $14.27 | $14.27 | 4.8× |
| deepseek-v4.1-flash (1017/1214) | $14.45–14.58 | $14.45–14.49 | 4.8× |
| glm-5.3 / glm-5.4 † | $16.95 | $16.95 | 5.7× |
| qwen3.8-flash | $18.27 | **$45.69** | 6.1× |
| qwen3.8-max † | $16.67 | **$41.68** | 5.6× |

10,000 credits cost **$3.00 at face value** on Lite ($6 / 20,000, VAT excluded).

How to read it:

- **The value barely depends on the mix** ($13.76–18.27 by day). The plan applies one
  exchange rate per model to fresh input, cached input and output alike, so a credit
  is worth about the same whatever it is spent on. What the mix changes is how many
  credits a call *costs* — see the table above.
- **Night doubles the value of a credit on discounted models**, because the same work
  burns 40–50% fewer credits while the public API's Qwen prices do not drop at night.
- **DeepSeek is the exception**: the public API halves DeepSeek prices at night too,
  so its credits are worth the same in both windows.
- **VAT**: with 20% French VAT the face value of 10,000 credits is $3.60; divide every
  multiple by 1.2.
- **Larger tiers**: credits per token do not depend on plan size, so the credits
  columns scale to any quota. Bigger Personal tiers cost less per credit (Essential
  $10/45k, Standard $18/80k, Pro $43/200k ≈ $0.000215–0.000225), which raises the
  multiple. Team Edition was not measured.

Compute your own mix, plan size or budget with `estimate.py` — see
[Reproduce it](#reproduce-it).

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
**UTC+8**: cheap hours in France are 15:00–01:00, your afternoon and evening. It is
classic peak-load pricing: Alibaba's fleet is busiest in its home market's working day
and sells the idle night for less. The discount is a flat multiplier on every token
class, verified on flash (40.0% of day on output, input and cached input) and
deepseek-v4.1-flash-1214 (49.8–50.0%).

## The three levers, ranked

1. **Prompt caching.** Cached input costs 2% (DeepSeek flash), 5% (qwen4-max), 12.5%
   (Qwen 3.8), 10% (DeepSeek Pro) or 20% (GLM) of fresh input, in fixed blocks (2,048
   tokens on Qwen, 1,792 on DeepSeek). Prompts under the block size are not cached.
2. **Night window.** ×0.4 / ×0.5 on Qwen 3.8 and DeepSeek v4, 15:00–01:00 CET.
3. **Model choice, judged on input and cache rates**, not output. On real traffic
   qwen4-35b-a3b is the budget pick (0.97 credits/call, pending a quality check),
   deepseek-v4.1-flash the value pick among the mid-priced models; GLM the least.

## Gotchas we hit (so you don't have to)

- **Billing follows the key type.** Ordinary `sk-` keys bill each model's *free tier*
  first (1M tokens/model) and never touch the plan. Only `sk-sp-` keys (the ones coding
  agents get from "My Subscriptions") bill plan credits. A frozen plan ledger during
  active use means you're on the wrong key.
- **The ledger lags ~7 s.** A call's cost posts as one lump sum ~7 s after the call
  returns. Reading the ledger immediately after a call undercounts it — this biased our
  first measurement pass 25–33% low before we caught it.
- **The console cannot see Token Plan traffic.** Alibaba's model telemetry — the web
  console's usage pages and the CLI's `bl monitor overview` / `bl usage stats` — only
  records ordinary-key model API calls. Verified on an account with heavy plan traffic:
  the telemetry showed exactly our 18 ordinary-key probe calls (9,391 tokens, matching
  the free-tier drop to the token) and none of the ~900 credits spent through the
  sk-sp- gateway. Token Plan consumption exists only as the single aggregate percentage
  in the plan ledger.
- **The quota API exposes only a percentage** (full precision) plus reset time.
  Credits = pct × plan size; it matches the console's absolute figure exactly.
- **Never measure while the plan is in use.** Every probe reads the difference between
  two ledger readings, so anyone else's requests in that interval land in the
  measurement. `probe.py` now waits for a quiet ledger before starting and flags calls
  that cost far more or less than the model's known rates predict.
- **The gateway injects a per-model preamble** (~27–90 tokens) into every prompt.
- **The public API's cache prices are hard to pin down.** The Singapore price table
  prints no cache-hit price ("see console"); we used Alibaba's published cache-hit
  ratios per model family, which the plan's measured cache rates match.
- **Video/image models settle asynchronously** and cost far more; we did not measure
  them.
- **ToS**: the plan is for interactive use in coding agents; scripted bulk probing is
  technically outside it — keep volume modest (our whole study cost well under 1% of a
  Lite month).

## Reproduce it

```bash
python3 probe.py probe --models qwen3.8-flash,deepseek-v4.1-flash-1214 \
    --plan-credits 20000 --budget-credits 6     # sentinels, ~2 credits; plan must be idle
python3 probe.py report                          # markdown rate table
python3 estimate.py                              # real agent mix -> API $ per 10,000 credits
python3 estimate.py --fresh 20000 --cached 0 --out 2000 --credits 45000 --plan-tier essential
```

Details in the [README](../README.md). The workbook
[`results/token-plan-costs.xlsx`](../results/token-plan-costs.xlsx) holds the same data
plus a **Workload** sheet where you can edit the token mix and see plan credits and
public-API dollars per model, day and night.
