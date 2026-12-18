#!/usr/bin/env python3
"""estimate.py - what a token workload costs on the Token Plan vs the public API.

The plan bills credits per token class (fresh input, cached input, output), at a
rate that depends on the model and on the pricing window. The public API bills
dollars for the same classes. Given a token mix, this prints, per model and per
window (day and night are never mixed), the plan credits and the API dollars for
the same tokens - and so what a credit budget is worth in API money.

Plan rates come from the measurements in results/probe_results.json (median of
settled sessions); public API prices from prices.json. Where a model was not
measured in a window, its rate is the other window's rate scaled by the plan's
documented night multiplier, and the script says so.

Usage:
  python3 estimate.py                         # real coding-agent mix, 10,000 credits
  python3 estimate.py --preset chat
  python3 estimate.py --fresh 20000 --cached 0 --out 2000 --credits 45000
  python3 estimate.py --calls 500 --preset agent --plan-tier pro
"""

import argparse
import json
import statistics
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import probe  # noqa: E402  (same directory: results loader, plan tiers)

CLASSES = ("p_in", "p_cache", "p_out")       # fresh input, cached input, output

# Tokens per call (fresh input, cached input, output incl. reasoning).
PRESETS = {
    # ~3,400 real coding-agent calls (opencode, 83 sessions): 91% of tokens are
    # cache reads, output is a third of a percent.
    "agent": (12688, 131075, 484),
    # The same context with nothing cached yet: the first call of a session.
    "cold": (143763, 0, 484),
    # Short conversation, no caching.
    "chat": (500, 0, 800),
}


def plan_rates():
    """model -> window -> class -> median measured credits per 1M tokens."""
    acc = {}
    for e in probe.load_results():
        if e.get("protocol") != 2 or not e.get("rates"):
            continue
        window = acc.setdefault(e["model"], {}).setdefault(e["window"], {})
        for k in CLASSES:
            if k in e["rates"]:
                window.setdefault(k, []).append(e["rates"][k])
    return {m: {w: {k: statistics.median(v) for k, v in d.items()}
                for w, d in ws.items()} for m, ws in acc.items()}


def rate(rates, model, cls, window, mult, derived):
    """Credits per 1M tokens for this model, class and window.

    Measured if possible; otherwise the other window's measurement scaled by the
    plan's documented night multiplier (1.0 where the plan documents no discount).
    """
    have = rates.get(model, {}).get(window, {})
    if cls in have:
        return have[cls]
    other = rates.get(model, {}).get("night" if window == "day" else "day", {})
    if cls not in other:
        return None
    derived.append((model, window, cls))
    return other[cls] * mult if window == "night" else other[cls] / mult


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--preset", choices=sorted(PRESETS), default="agent")
    ap.add_argument("--fresh", type=int, help="fresh input tokens per call (overrides --preset)")
    ap.add_argument("--cached", type=int, help="cached input tokens per call (overrides --preset)")
    ap.add_argument("--out", type=int, help="output tokens per call, reasoning included")
    ap.add_argument("--calls", type=int, default=1, help="number of calls in the workload")
    ap.add_argument("--credits", type=float, default=10000,
                    help="credit budget to convert into API dollars (default: 10,000)")
    ap.add_argument("--plan-tier", choices=sorted(probe.PLAN_TIERS), default="lite",
                    help="plan tier: sets the face value of a credit")
    ap.add_argument("--plan-credits", type=float, help="plan size in credits (overrides the tier)")
    ap.add_argument("--plan-price", type=float, help="plan price in USD (overrides the tier)")
    ap.add_argument("--json", action="store_true")
    args = ap.parse_args()

    mix = [PRESETS[args.preset][0], PRESETS[args.preset][1], PRESETS[args.preset][2]]
    for i, flag in enumerate((args.fresh, args.cached, args.out)):
        if flag is not None:
            mix[i] = flag
    calls = args.calls
    if calls < 1:
        raise SystemExit("--calls must be at least 1")
    if any(t < 0 for t in mix):
        raise SystemExit("token counts must not be negative")
    tokens = [t * calls for t in mix]
    if sum(tokens) <= 0:
        raise SystemExit("the workload has no tokens: give a positive --fresh/--cached/--out mix")
    if args.credits <= 0:
        raise SystemExit("--credits must be positive")

    tiers = probe.PLAN_TIERS
    plan_credits = (args.plan_credits if args.plan_credits is not None
                    else tiers[args.plan_tier]["credits"])
    plan_price = (args.plan_price if args.plan_price is not None
                  else tiers[args.plan_tier]["price_usd"])
    if plan_credits <= 0 or plan_price <= 0:
        raise SystemExit("--plan-credits and --plan-price must be positive")
    face = plan_price / plan_credits

    api = json.loads((HERE / "prices.json").read_text())["models"]
    mult = {m["id"]: (m.get("night_discount") or 1.0)
            for m in json.loads((HERE / "models.json").read_text())["models"]}
    rates = plan_rates()

    rows, derived, projected_cache = [], [], []
    for model in api:
        if model not in rates:
            continue
        for window in ("day", "night"):
            r = {c: rate(rates, model, c, window, mult.get(model, 1.0), derived) for c in CLASSES}
            if r["p_cache"] is None and r["p_in"] is not None:
                # never measured on the plan: the public API's cache-hit ratio
                r["p_cache"] = r["p_in"] * api[model]["cache"]
                if window == "day":
                    projected_cache.append(model)
            if any(v is None for v in r.values()):
                continue
            night = window == "night"
            off = api[model].get("off_peak") or 1.0
            scale = off if night else 1.0
            api_px = {"p_in": api[model]["input"] * scale,
                      "p_cache": api[model]["input"] * api[model]["cache"] * scale,
                      "p_out": api[model]["output"] * scale}
            cr = {c: tokens[i] * r[c] / 1e6 for i, c in enumerate(CLASSES)}
            usd = {c: tokens[i] * api_px[c] / 1e6 for i, c in enumerate(CLASSES)}
            credits, dollars = sum(cr.values()), sum(usd.values())
            if credits <= 0 or dollars <= 0:
                continue
            rows.append({
                "model": model, "window": window,
                "credits": credits, "api_usd": dollars,
                "usd_per_credits": dollars / credits * args.credits,
                "credits_per_usd": credits / dollars,
                "share_fresh": cr["p_in"] / credits, "share_cached": cr["p_cache"] / credits,
                "share_out": cr["p_out"] / credits,
                "api_peak": window == "day" or api[model].get("off_peak") is None,
                "night_mult": mult.get(model, 1.0) if night else 1.0,
            })

    if args.json:
        print(json.dumps({"mix_per_call": mix, "calls": calls, "credits_budget": args.credits,
                          "rows": rows, "derived_rates": derived,
                          "projected_cache_rate": projected_cache}, indent=2))
        return

    n = args.credits
    print(f"Workload: {calls:,} call(s) x {mix[0]:,} fresh input + {mix[1]:,} cached input "
          f"+ {mix[2]:,} output tokens = {sum(tokens):,} tokens")
    print(f"Credit budget: {n:,.0f} credits (face value ${n * face:,.2f} on "
          f"{args.plan_tier}: ${plan_price:,.0f} / {plan_credits:,.0f} credits)")
    for window in ("day", "night"):
        wr = [r for r in rows if r["window"] == window]
        if not wr:
            continue
        label = ("DAY 08:00-22:00 UTC+8 (public API: peak rates)" if window == "day"
                 else "NIGHT 22:00-08:00 UTC+8 (public API: off-peak where it exists)")
        print(f"\n{label}")
        print("| Model | Plan credits | fresh / cached / output share | Same tokens on the public API "
              f"| API $ per {n:,.0f} credits | x face value |")
        print("|---|---:|---:|---:|---:|---:|")
        for r in sorted(wr, key=lambda r: r["credits"]):
            mark = " †" if r["model"] in projected_cache else ""
            print(f"| {r['model']}{mark} | {r['credits']:,.2f} | "
                  f"{r['share_fresh']:.0%} / {r['share_cached']:.0%} / {r['share_out']:.0%} | "
                  f"${r['api_usd']:,.4f} | ${r['usd_per_credits']:,.2f} | "
                  f"{r['usd_per_credits'] / (n * face):.1f}x |")
    if projected_cache:
        print("\n† cached-input rate not yet measured on the plan: the public API's "
              "cache-hit ratio was applied to the measured input rate.")
    if derived:
        print("\nScaled, not measured, in that window (other window's rate x documented "
              "night multiplier):")
        for m, w, c in derived:
            print(f"  {m} {w} {c}")
    print("\nCredits are for plain chat with thinking off (GLM runs thinking-on only); "
          "cached input assumes the gateway served the cached tokens.")


if __name__ == "__main__":
    main()
