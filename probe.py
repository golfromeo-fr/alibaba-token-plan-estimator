#!/usr/bin/env python3
"""probe.py - empirically measure Alibaba Cloud Model Studio Token Plan credit costs.

Alibaba's Token Plan bills in opaque "Credits" with no published per-model
tokens-per-credit table. This tool measures them: it reads the plan's quota
ledger, makes controlled calls through the Token Plan gateway, and reads the
ledger again once each call's cost has been posted:

    ledger settles  ->  one call  ->  ledger settles  ->  delta = that call's cost

Three call shapes give three rates in credits per 1M tokens: output, fresh
input, and cached input (a repeated prompt). The report lists them per model
and per pricing window (day, or night = 22:00-08:00 UTC+8).

Calls go straight to the gateway your coding agent uses (Anthropic protocol,
the sk-sp- key from ALIBABA_TOKEN_PLAN_API_KEY or ~/.qwen/settings.json); the
key is never printed. Quota reads go through the official Bailian CLI (`npm i
-g bailian-cli`, console login: `bl auth login --oauth`).

Usage:
  python3 probe.py probe                       # every model in models.json
  python3 probe.py probe --models qwen3.8-flash,glm-5.3 --no-repeat
  python3 probe.py probe --plan-tier lite      # converts quota % into credits
  python3 probe.py report                      # rate table (markdown)
  python3 probe.py report --usd --json
"""

import argparse
import http.client
import json
import os
import random
import shutil
import statistics
import subprocess
import time
from datetime import datetime, timezone, timedelta
from pathlib import Path

# bl may not be on cron's minimal PATH; resolve once with a sensible fallback
BL_BIN = shutil.which("bl") or os.path.expanduser("~/.npm-global/bin/bl")

HERE = Path(__file__).resolve().parent
RESULTS_FILE = HERE / "results" / "probe_results.json"
MODELS_FILE = HERE / "models.json"

# Night discount window per Alibaba docs: 22:00-08:00 Beijing time (UTC+8)
CN_TZ = timezone(timedelta(hours=8))
NIGHT_START, NIGHT_END = 22, 8
LOCAL_TZ = datetime.now().astimezone().tzinfo   # for the report's local-time column

# Plan tiers: credits per month, list price in USD (promo prices excluded).
PLAN_TIERS = {
    "lite": {"credits": 20000, "price_usd": 6.0},
    "essential": {"credits": 45000, "price_usd": 10.0},
    "standard": {"credits": 80000, "price_usd": 18.0},
    "pro": {"credits": 200000, "price_usd": 43.0},
}

# Probe shapes (protocol v2). Each call is billed per token, so two shapes
# with very different token mixes give two equations for the input and output
# rates; a coding agent's real mix is mostly input, which the old output-only
# probe could not see.
#
# Output shape: a benign task the model keeps generating until max_tokens, so
# every call has an identical token mix (short prompt, output = cap).
OUT_PROMPT = ("Write the integers from 1 to 5000 in ascending order, one per "
              "line, with no other text.")
OUT_TOKENS = 400
# Input shape: a synthetic item list that is regenerated for every call, so it
# has never been seen and cannot be served from a prompt cache. Sent twice: the
# second call shows whether a repeated prompt (cached context) is discounted.
IN_ITEMS = 180          # about 2,300-2,800 input tokens depending on tokenizer
IN_MAX_TOKENS = 48
_WORDS = ("river stone forest window paper copper meadow harbor lantern "
          "garden saddle marble timber velvet orchard compass ribbon "
          "willow ember anchor fabric granite ivy juniper kettle "
          "lagoon nectar opal pebble quiver").split()


def synth_input(seed, n_items=IN_ITEMS):
    """Fresh, non-repeating filler prompt for the input shape."""
    rnd = random.Random(seed)
    lines = [f"Item {i}: {rnd.choice(_WORDS)} {rnd.choice(_WORDS)} {rnd.randint(1000, 9999)}."
             for i in range(1, n_items + 1)]
    return ("The list below has numbered items. Reply with only the total "
            "number of items.\n\n" + "\n".join(lines))


def now_iso():
    return datetime.now(CN_TZ).strftime("%Y-%m-%dT%H:%M:%S+08:00")


def is_night(when=None):
    """True inside the documented night window (22:00-08:00 UTC+8)."""
    hour = (when or datetime.now(CN_TZ)).hour
    return hour >= NIGHT_START or hour < NIGHT_END


def window_name():
    return "night" if is_night() else "day"


def seconds_to_boundary(when=None):
    """Seconds until the next day/night pricing boundary (08:00 or 22:00 UTC+8)."""
    now = when or datetime.now(CN_TZ)
    midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
    upcoming = [midnight.replace(hour=h) + timedelta(days=d)
                for d in (0, 1) for h in (NIGHT_END, NIGHT_START)]
    return (min(t for t in upcoming if t > now) - now).total_seconds()


WINDOW_MARGIN_S = 300.0   # sessions run up to ~2.5 min; 5 min keeps one clean window


def wait_for_window_margin(margin_s=None):
    """Wait out a day/night boundary too close to start a session inside one window.

    A session's calls are solved together: if it crossed 22:00 or 08:00 UTC+8 the
    rates would mix day and night, so never start within the margin of a boundary.
    """
    margin = WINDOW_MARGIN_S if margin_s is None else margin_s
    while True:
        wait = seconds_to_boundary()
        if wait > margin:
            return
        print(f"  waiting {wait:.0f}s for the next pricing window to start "
              f"(a session must not cross the day/night boundary)", flush=True)
        time.sleep(wait + 2)


def bl_json(args, key, timeout=180):
    """Run a bl CLI command; return the JSON object in its output that has `key`.

    bl may print other JSON objects (e.g. an update notice) next to the result,
    so the output is scanned for consecutive JSON values instead of parsed whole.
    """
    if not os.path.exists(BL_BIN):
        raise RuntimeError(f"bl CLI not found at {BL_BIN!r} (install: npm i -g bailian-cli)")
    cmd = [BL_BIN] + list(args) + ["--output", "json", "--quiet"]
    try:
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)
    except subprocess.TimeoutExpired:
        raise RuntimeError(f"bl {' '.join(args)} timed out after {timeout}s")
    text = p.stdout.strip()
    decoder = json.JSONDecoder()
    pos = 0
    while pos < len(text):
        start = text.find("{", pos)
        if start < 0:
            break
        try:
            obj, end = decoder.raw_decode(text, start)
        except json.JSONDecodeError:
            pos = start + 1
            continue
        if isinstance(obj, dict) and key in obj:
            return obj
        pos = end
    raise RuntimeError(f"bl {' '.join(args)} gave no '{key}' (rc={p.returncode}): "
                       f"{text[:200]}")


def quota_pct_used():
    """Return the used fraction (0-1) of the monthly plan quota.

    bl renews its OAuth credentials itself, but the first call after they expire
    fails outright; give it a moment and try again before giving up.
    """
    for attempt in range(3):
        try:
            data = bl_json(["usage", "token-plan"], "per1MonthPercentage", timeout=60)
            try:
                return float(data["per1MonthPercentage"])
            except (TypeError, ValueError):
                raise RuntimeError("bl usage token-plan gave a non-numeric "
                                   f"per1MonthPercentage: {data['per1MonthPercentage']!r}")
        except RuntimeError:
            if attempt == 2:
                raise
            time.sleep(4)


def ledger_settle(stable_s, max_wait=120.0, poll_s=2.0):
    """Wait until the quota ledger stops moving; return (pct, stable).

    A call's cost is posted as one lump sum about 7 s after the call returns,
    so a reading taken straight after a call is too early. Returns
    stable=False if the ledger kept moving for max_wait seconds (other plan
    usage is live and deltas may be polluted).
    """
    t_start = time.time()
    last, t_change = quota_pct_used(), time.time()
    while True:
        time.sleep(poll_s)
        cur = quota_pct_used()
        now = time.time()
        if cur != last:
            last, t_change = cur, now
        elif now - t_change >= stable_s:
            return last, True
        if now - t_start >= max_wait:
            return last, False


def plan_key():
    """Resolve the Token Plan API key without ever printing it.

    Priority: ALIBABA_TOKEN_PLAN_API_KEY env var, then the Qwen Code
    settings file (~/.qwen/settings.json, 'env' block) where coding agents
    keep it.
    """
    key = os.environ.get("ALIBABA_TOKEN_PLAN_API_KEY")
    if key:
        return key
    settings = Path.home() / ".qwen" / "settings.json"
    if settings.exists():
        env = json.loads(settings.read_text()).get("env", {})
        key = env.get("ALIBABA_TOKEN_PLAN_API_KEY")
        if key:
            return key
    raise SystemExit("no ALIBABA_TOKEN_PLAN_API_KEY found (env or ~/.qwen/settings.json)")


def plan_base_url():
    """Token Plan gateway base URL (Anthropic-compatible endpoint)."""
    return os.environ.get(
        "ALIBABA_TOKEN_PLAN_BASE_URL",
        "https://token-plan.ap-southeast-1.maas.aliyuncs.com/apps/anthropic")


class GatewayError(RuntimeError):
    """The Token Plan gateway rejected a call."""


def plan_chat(model, prompt, max_tokens):
    """One call through the Token Plan gateway (Anthropic protocol).

    Thinking is disabled unless the model only accepts it on (GLM models on
    this gateway answer 400 "enable_thinking ... restricted to True"); those
    are called with thinking on. Returns the raw `usage` block (input_tokens,
    output_tokens, cache fields), the stop reason, and whether thinking was on.
    The key is an sk-sp- Token Plan key, so the call bills plan credits.
    """
    import urllib.request
    import urllib.error
    body = {
        "model": model,
        "max_tokens": max_tokens,
        "messages": [{"role": "user", "content": prompt}],
    }
    headers = {
        "x-api-key": plan_key(),
        "anthropic-version": "2023-06-01",
        "content-type": "application/json",
    }

    def post(payload):
        req = urllib.request.Request(plan_base_url().rstrip("/") + "/v1/messages",
                                     data=json.dumps(payload).encode(), headers=headers)
        try:
            with urllib.request.urlopen(req, timeout=180) as resp:
                raw = resp.read()
        except urllib.error.HTTPError as e:
            raise GatewayError(f"plan chat failed (HTTP {e.code}): "
                               f"{e.read().decode(errors='replace')[:300]}")
        except (urllib.error.URLError, OSError, http.client.HTTPException) as e:
            # network error, timeout or truncated response: one bad call stays a
            # failed call instead of aborting the rest of the run
            raise GatewayError(f"plan chat failed ({type(e).__name__}): {e}")
        try:
            return json.loads(raw)
        except (json.JSONDecodeError, UnicodeDecodeError) as e:
            raise GatewayError(f"plan chat returned invalid JSON: {e}")

    try:
        data = post({**body, "thinking": {"type": "disabled"}})
        thinking = False
    except GatewayError as e:
        if "enable_thinking" not in str(e):
            raise
        data = post(body)
        thinking = True
    return data.get("usage", {}), data.get("stop_reason"), thinking


def probe_model(model_id, plan_credits, budget_left, args):
    """Measure input/output credit rates for one model (protocol v2).

    Around every call the quota ledger is allowed to settle, so the difference
    is that call's cost alone. Two shapes give two equations, solved for the
    input and output rates:
      out       x replicates: short prompt, OUT_TOKENS of output
      in_fresh  x1: a prompt never sent before (uncached input)
      in_repeat x1: the same prompt again; whatever the gateway serves from
                     its prompt cache is billed at a third, lower rate
    """
    wait_for_window_margin()
    window = window_name()
    print(f"\n=== {model_id} [{window} window] ===")
    pct, stable = ledger_settle(args.idle)
    if not stable:
        print("  ! ledger kept moving: the plan is in use elsewhere, so no calls "
              "were made for this model")
        return {"ts": now_iso(), "model": model_id, "window": window, "status": "busy",
                "protocol": 2, "plan_credits": plan_credits, "credits_burned": 0.0,
                "n_calls": 0, "calls": [], "rates": {}}
    ref = reference_rates(model_id, window)

    fresh = synth_input(time.time_ns(), args.in_items)
    plan = [("out", OUT_PROMPT, OUT_TOKENS)] * args.replicates
    plan.append(("in_fresh", fresh, IN_MAX_TOKENS))
    if not args.no_repeat:
        plan.append(("in_repeat", fresh, IN_MAX_TOKENS))

    calls, spent, status = [], 0.0, "ok"
    for shape, prompt, max_tokens in plan:
        started = datetime.now(CN_TZ)
        try:
            usage, stop, thinking = plan_chat(model_id, prompt, max_tokens)
        except RuntimeError as e:
            print(f"  {shape}: call failed: {e}")
            if not calls:
                return entry_failure(model_id, window, plan_credits, str(e))
            status = "partial"
            break
        after, stable = ledger_settle(args.settle)
        credits = (after - pct) * plan_credits
        pct = after
        spent += max(credits, 0.0)
        call = {
            "shape": shape,
            "ts": started.strftime("%Y-%m-%dT%H:%M:%S+08:00"),
            "window": "night" if is_night(started) else "day",
            "in": usage.get("input_tokens", 0),
            "out": usage.get("output_tokens", 0),
            "cache_read": usage.get("cache_read_input_tokens", 0),
            "thinking": thinking,
            "credits": credits,
            "stop": stop,
            "stable": stable,
            "suspect": looks_polluted(usage, credits, ref),
        }
        calls.append(call)
        cached = f" (+{call['cache_read']} cached)" if call["cache_read"] else ""
        if call["suspect"]:
            note = "  (SUSPECT: other plan usage landed in this reading)"
        elif not stable:
            note = "  (ledger still moving)"
        else:
            note = ""
        print(f"  {shape:<9}: in={call['in']}{cached} out={call['out']} stop={stop}"
              f"{' thinking' if thinking else ''} "
              f"-> {credits:.5f} credits{note}")
        if spent > budget_left:
            status = "budget_stop"
            break

    call_windows = {c["window"] for c in calls}
    if len(call_windows) > 1:
        print("  ! calls crossed the day/night boundary: rates discarded "
              "(day and night are never mixed)")
        rates, status = {}, "straddled"
    else:
        rates = solve_rates(calls)
        if call_windows:
            window = next(iter(call_windows))
        if not rates and status == "ok":
            status = "no_rates"
    if rates:
        label = {"p_in": "input", "p_out": "output", "p_cache": "cached input",
                 "p_out_only": "output (input not measured)"}
        print("  -> " + " | ".join(f"{label[k]} {rates[k]:.1f}" for k in label if k in rates)
              + " credits/1M tok")
    else:
        print("  -> no settled call with a measurable cost")
    return {
        "ts": now_iso(),
        "model": model_id,
        "window": window,
        "status": status,
        "protocol": 2,
        "plan_credits": plan_credits,
        "credits_burned": sum(max(c["credits"], 0.0) for c in calls),
        "n_calls": len(calls),
        "calls": calls,
        "rates": rates,
    }


def measured_rates(model, window):
    """Median rates of this model's earlier sessions in exactly this window."""
    acc = {}
    for e in load_results():
        if (e.get("protocol") != 2 or e.get("model") != model
                or e.get("window") != window or not e.get("rates")):
            continue
        for k in ("p_in", "p_out", "p_cache"):
            if k in e["rates"]:
                acc.setdefault(k, []).append(e["rates"][k])
    return {k: statistics.median(v) for k, v in acc.items()} or None


def reference_rates(model, window):
    """This model's rates from earlier sessions, to sanity-check a new call.

    Falls back to the other window's sessions scaled by the plan's documented
    night multiplier. None if the model has never been measured.
    """
    rates = measured_rates(model, window)
    if rates:
        return rates
    other = measured_rates(model, "night" if window == "day" else "day")
    if not other:
        return None
    disc = next((m.get("night_discount")
                 for m in json.loads(MODELS_FILE.read_text())["models"] if m["id"] == model),
                None) or 1.0
    scale = disc if window == "night" else 1 / disc
    return {k: v * scale for k, v in other.items()}


def looks_polluted(usage, credits, ref):
    """True if a call cost far from what this model's earlier rates predict.

    Plan usage by anyone else during the call lands in the same ledger delta. A
    cost outside a third to double the prediction is treated as polluted. Calls
    with a token class that has no earlier measurement cannot be judged.
    """
    if not ref:
        return False
    tokens = {"p_in": usage.get("input_tokens", 0),
              "p_cache": usage.get("cache_read_input_tokens", 0),
              "p_out": usage.get("output_tokens", 0)}
    if any(n and k not in ref for k, n in tokens.items()):
        return False
    predicted = sum(ref[k] * n for k, n in tokens.items() if n) / 1e6
    return not predicted / 3 <= credits <= predicted * 2


def solve_rates(calls):
    """Credit rates per 1M tokens from a session's settled calls.

    The 'out' calls fix the output rate (their median is used, and the spread
    between replicates is reported). An 'in_fresh' call is input-dominated and
    adds the second equation for the input rate. If an 'in_repeat' call reports
    cached tokens, what is left of its cost after the fresh input and output is
    the cached-input rate. Calls flagged as polluted are left out.
    """
    def settled(shape):
        return [c for c in calls
                if c["shape"] == shape and c["stable"] and c["credits"] > 0
                and not c.get("suspect")]

    rates = {}
    # An 'out' replicate only counts if it hit the output cap: a call that
    # stopped early has a different token mix, so its cost cannot be averaged
    # with the full-length replicates.
    out = [c for c in settled("out")
           if c["out"] > 0 and c["in"] > 0 and c.get("stop") == "max_tokens"]
    if not out:
        return rates
    o = out[0]
    c_out = statistics.median(c["credits"] for c in out)
    if len(out) > 1:
        spread = max(c["credits"] for c in out) - min(c["credits"] for c in out)
        rates["out_spread_pct"] = spread / c_out * 100
    fresh = [c for c in settled("in_fresh") if c["in"] > 0]
    if not fresh:
        rates["p_out_only"] = c_out / o["out"] * 1e6
        return rates
    f = fresh[0]
    det = o["out"] * f["in"] - o["in"] * f["out"]
    if det == 0:
        rates["p_out_only"] = c_out / o["out"] * 1e6
        return rates
    p_out = (c_out * f["in"] - f["credits"] * o["in"]) / det
    p_in = (c_out - p_out * o["out"]) / o["in"]
    rates["p_in"], rates["p_out"] = p_in * 1e6, p_out * 1e6
    rep = settled("in_repeat")
    if rep and rep[0]["cache_read"]:
        r = rep[0]
        p_cache = (r["credits"] - p_out * r["out"] - p_in * r["in"]) / r["cache_read"] * 1e6
        if p_cache > 0:      # <= 0 means the repeat call's cost did not settle in time
            rates["p_cache"] = p_cache
    return rates


def entry_failure(model_id, window, plan_credits, error):
    return {"ts": now_iso(), "model": model_id, "window": window,
            "status": "call_failed", "error": error[:300],
            "plan_credits": plan_credits}


def load_results():
    if RESULTS_FILE.exists():
        try:
            data = json.loads(RESULTS_FILE.read_text())
        except json.JSONDecodeError as e:
            # never overwrite history or publish a placeholder on a corrupt file
            raise SystemExit(f"cannot parse {RESULTS_FILE}: {e} - fix or remove it "
                             f"before continuing")
        if not isinstance(data, list):
            raise SystemExit(f"{RESULTS_FILE} is not a JSON list of results")
        return data
    return []


def save_results(results):
    """Persist after every entry; atomic, so a concurrent reader (e.g. a
    scheduled report) never sees a half-written file."""
    RESULTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = RESULTS_FILE.with_suffix(".json.tmp")
    tmp.write_text(json.dumps(results, indent=2) + "\n")
    os.replace(tmp, RESULTS_FILE)


def cmd_probe(args):
    models_meta = json.loads(MODELS_FILE.read_text())["models"]
    by_id = {m["id"]: m for m in models_meta}
    ids = args.models.split(",") if args.models else [m["id"] for m in models_meta]

    if args.replicates < 1:
        raise SystemExit("--replicates must be at least 1")
    if args.plan_credits is not None:
        plan_credits = args.plan_credits
    elif args.plan_tier:
        plan_credits = PLAN_TIERS[args.plan_tier]["credits"]
    else:
        plan_credits = None
    if not plan_credits or plan_credits <= 0:
        raise SystemExit("--plan-credits (positive) or --plan-tier is required "
                         "(converts the quota % into credits)")

    budget_left = args.budget_credits
    results = load_results()
    for mid in ids:
        mid = mid.strip()
        if not mid:
            continue
        if mid not in by_id:
            print(f"skip unknown model {mid!r} (add it to models.json)")
            continue
        entry = probe_model(mid, plan_credits, budget_left, args)
        budget_left -= max(entry.get("credits_burned", 0.0), 0.0)
        results.append(entry)
        save_results(results)
    print(f"\nspent {args.budget_credits - budget_left:.2f} credits this run")


def cmd_report(args):
    results = [e for e in load_results() if e.get("protocol") == 2 and e.get("rates")]
    if not results:
        print("no v2 probe results yet - run `python3 probe.py probe` first")
        return
    tier = PLAN_TIERS[args.plan_tier]
    usd_per_credit = tier["price_usd"] / tier["credits"]
    documented = {m["id"]: m.get("night_discount")
                  for m in json.loads(MODELS_FILE.read_text())["models"]}

    by = {}  # model -> window -> rates of each session
    for e in results:
        by.setdefault(e["model"], {}).setdefault(e["window"], []).append(e["rates"])
    # Some models only run with thinking on; the table says which
    thinking_on = {(e["model"], e["window"]) for e in results
                   if any(c.get("thinking") for c in e.get("calls", []))}

    def agg(model, window, key):
        vals = [r[key] for r in by.get(model, {}).get(window, []) if key in r]
        return statistics.median(vals) if vals else None

    models = sorted(by, key=lambda m: agg(m, "day", "p_out") or agg(m, "night", "p_out") or 0)
    base = next((agg(m, "day", "p_out") for m in models if agg(m, "day", "p_out")), None)

    def fmt(v, nd=1):
        return "-" if v is None else f"{v:,.{nd}f}"

    lines = ["# Alibaba Token Plan - measured credit rates", ""]
    lines.append(f"_Generated {now_iso()} - tier {args.plan_tier} "
                 f"({tier['credits']:,} credits / ${tier['price_usd']:.0f}) - credits per 1M "
                 "tokens, median over sessions - night window 22:00-08:00 UTC+8 "
                 "(15:00-01:00 CET)_")
    lines.append("")
    lines.append("## Rates by window")
    lines.append("")
    usd = " | $/1M output" if args.usd else ""
    lines.append(f"| Model | Window | sessions | thinking | Output | Input | Cached input | "
                 f"rel (output, day){usd} |")
    lines.append("|---|---|---:|---|---:|---:|---:|---:|" + ("---:|" if args.usd else ""))
    for m in models:
        for w in ("day", "night"):
            if w not in by[m]:
                continue
            out = agg(m, w, "p_out")
            rel = out / base if (base and w == "day" and out) else None
            row = (f"| {m} | {w} | {len(by[m][w])} | {'on' if (m, w) in thinking_on else 'off'} | "
                   f"{fmt(out)} | {fmt(agg(m, w, 'p_in'))} | {fmt(agg(m, w, 'p_cache'))} | "
                   f"{fmt(rel, 2)} |")
            if args.usd:
                row += f" {fmt(out * usd_per_credit if out else None, 4)} |"
            lines.append(row)

    lines += ["", "## Night vs day", ""]
    lines.append("| Model | Output day | Output night | night/day | documented night price "
                 "| Input day | Input night | night/day |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
    for m in models:
        if "day" not in by[m] or "night" not in by[m]:
            continue
        od, on = agg(m, "day", "p_out"), agg(m, "night", "p_out")
        id_, inn = agg(m, "day", "p_in"), agg(m, "night", "p_in")
        doc = documented.get(m)
        doc_s = f"{doc:.0%} of day" if doc else "none"
        lines.append(f"| {m} | {fmt(od)} | {fmt(on)} | {fmt(on / od if od and on else None, 2)} | "
                     f"{doc_s} | {fmt(id_)} | {fmt(inn)} | "
                     f"{fmt(inn / id_ if id_ and inn else None, 2)} |")
    if not any("day" in by[m] and "night" in by[m] for m in models):
        lines.append("| _no model measured in both windows yet_ | | | | | | | |")

    local = datetime.now(LOCAL_TZ).strftime("%z")
    lines += ["", "## Sessions", ""]
    lines.append(f"| UTC+8 | local ({local}) | Model | Window | Output | Input | Cached input "
                 "| replicate spread | status |")
    lines.append("|---|---|---|---|---:|---:|---:|---:|---|")
    for e in sorted(results, key=lambda e: e["ts"]):
        t = datetime.strptime(e["ts"], "%Y-%m-%dT%H:%M:%S+08:00").replace(tzinfo=CN_TZ)
        r = e["rates"]
        lines.append(f"| {t.strftime('%m-%d %H:%M')} | {t.astimezone(LOCAL_TZ).strftime('%m-%d %H:%M')} "
                     f"| {e['model']} | {e['window']} | {fmt(r.get('p_out'))} | {fmt(r.get('p_in'))} | "
                     f"{fmt(r.get('p_cache'))} | {fmt(r.get('out_spread_pct'))}% | {e['status']} |")

    if args.json:
        rows = [{"model": m, "window": w, "sessions": len(by[m][w]),
                 **{k: agg(m, w, k) for k in ("p_out", "p_in", "p_cache")}}
                for m in models for w in by[m]]
        print(json.dumps(rows, indent=2))
    else:
        print("\n".join(lines))


def main():
    ap = argparse.ArgumentParser(
        description="Alibaba Token Plan credit calibration probe",
        formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)

    p = sub.add_parser("probe", help="measure credit rates")
    p.add_argument("--models", default=None,
                   help="comma-separated model ids (default: all in models.json)")
    p.add_argument("--replicates", type=int, default=2,
                   help="output-shape calls per model (default: 2)")
    p.add_argument("--no-repeat", action="store_true",
                   help="skip the repeated-prompt call (fewer credits)")
    p.add_argument("--in-items", type=int, default=IN_ITEMS,
                   help=f"items in the input-shape prompt (default: {IN_ITEMS}, about "
                        "2,300-2,800 tokens; a repeated prompt under 2,048 tokens is "
                        "not cached)")
    p.add_argument("--plan-tier", choices=sorted(PLAN_TIERS), default=None)
    p.add_argument("--plan-credits", type=int, default=None,
                   help="override plan size in credits/month")
    p.add_argument("--budget-credits", type=float, default=150.0,
                   help="stop once this run has spent this many credits (default: 150)")
    p.add_argument("--settle", type=float, default=14.0,
                   help="seconds the ledger must stand still around a call "
                        "(default: 14; a cost posts ~7 s after its call)")
    p.add_argument("--idle", type=float, default=30.0,
                   help="seconds the ledger must stand still before a model's first "
                        "call (default: 30; the plan must not be in use elsewhere)")

    p = sub.add_parser("report", help="aggregate results into a rate table")
    p.add_argument("--plan-tier", choices=sorted(PLAN_TIERS), default="lite")
    p.add_argument("--usd", action="store_true")
    p.add_argument("--json", action="store_true")

    args = ap.parse_args()
    if args.cmd == "probe":
        cmd_probe(args)
    else:
        cmd_report(args)


if __name__ == "__main__":
    main()
