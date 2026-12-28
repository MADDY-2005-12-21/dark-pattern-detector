"""Fake-urgency (countdown timer) verification engine -- the main research contribution.

Inputs are timestamped observations recorded by the extension. The engine never decides from a single
observation: it needs enough samples, compares timer progression with elapsed real time, checks what
happens at resets / reloads / expiry, and verifies whether the advertised offer stayed the same.

Verdict rules (see docs/architecture.md):
  inconclusive    too few samples/too short a span, or timer expired but offer availability was not observed
  normal          progression matches real time; offer expired/changed after expiry (or no expiry seen yet)
  suspicious      any single anomaly (reset, increase, stall, rate mismatch, offer persists after expiry)
  strong_evidence >= 2 independent signals among: repeated resets, offer unchanged across a reset,
                  offer unchanged after expiry  (a lone recurring-promotion hint caps this at suspicious)
"""
import re
from ..schemas import EvidencePayload, TimerTrack, OfferTrack, OfferObs
from .common import Finding, EvidenceItem, strength_from_signals

CATEGORY = "fake_urgency_timer"
TOL_S = 2.0            # tolerance for sampling jitter / whole-second display
MIN_OBS = 3
MIN_SPAN_S = 10.0
SEGMENT_MIN_S = 15.0   # minimum elapsed time to judge the countdown rate
STALL_RATIO = 0.1
RATE_LO, RATE_HI = 0.8, 1.25
RECURRING_RE = re.compile(r"\b(daily|every day|each day|today only|ends? tonight|midnight|weekly|every week|resets? (?:daily|every))\b", re.I)


def _same_offer(a: OfferObs, b: OfferObs) -> bool:
    if not (a.available and b.available):
        return False
    if a.price is not None and b.price is not None:
        return abs(a.price - b.price) < 0.01 and (a.original_price == b.original_price or a.original_price is None or b.original_price is None)
    norm = lambda s: re.sub(r"\d+[:\d]*", "", (s or "").lower()).strip()
    return bool(norm(a.text)) and norm(a.text) == norm(b.text)


def _offer_obs(offers: list[OfferTrack]) -> list[OfferObs]:
    out = [o for tr in offers for o in tr.obs]
    return sorted(out, key=lambda o: o.t)


def _offer_before(offs, t):
    c = [o for o in offs if o.t <= t]
    return c[-1] if c else None


def _offer_after(offs, t, horizon_ms=120_000):
    c = [o for o in offs if o.t > t and o.t - t <= horizon_ms]
    return c[0] if c else None


def drop_glitches(obs):
    """Remove isolated single readings that disagree with a trend the neighbours agree on
    (e.g. a placeholder shown for one sample right after a reload). Real resets persist, so they are kept."""
    keep, dropped = [obs[0]], 0
    for i in range(1, len(obs) - 1):
        a, b, c = keep[-1], obs[i], obs[i + 1]
        dt_ac = (c.t - a.t) / 1000
        neighbours_agree = abs((a.value_s - c.value_s) - dt_ac) <= max(TOL_S, 0.1 * dt_ac)
        b_off = abs((a.value_s - b.value_s) - (b.t - a.t) / 1000) > TOL_S + 1
        if neighbours_agree and b_off and dt_ac <= 30:
            dropped += 1
            continue
        keep.append(b)
    keep.append(obs[-1])
    return (keep, dropped) if len(obs) > 2 else (obs, 0)


def analyse_timer(track: TimerTrack, offers: list[OfferTrack]) -> Finding:
    obs = sorted({o.t: o for o in track.obs if o.value_s >= 0}.values(), key=lambda o: o.t)
    f = Finding(category=CATEGORY, verdict="inconclusive", evidence_strength="none", explanation="", element=track.element or track.id)
    limitations: list[str] = []
    ev: list[EvidenceItem] = []
    events: list[dict] = []
    if not obs:
        f.explanation = "No usable timer observations."
        f.limitations = ["No readings were recorded for this timer."]
        return f
    obs, n_glitch = drop_glitches(obs)
    if n_glitch:
        limitations.append(f"{n_glitch} isolated reading(s) that disagreed with the surrounding trend were ignored as glitches.")
    span_s = (obs[-1].t - obs[0].t) / 1000
    f.t = obs[-1].t
    ev.append(EvidenceItem("timer_observations", f"{len(obs)} readings over {span_s:.0f}s; first {obs[0].value_s:.0f}s remaining, last {obs[-1].value_s:.0f}s remaining.", obs[0].t, track.element, {"first": obs[0].value_s, "last": obs[-1].value_s, "n": len(obs), "label": track.label}))
    if len(obs) < MIN_OBS or span_s < MIN_SPAN_S:
        f.explanation = "Not enough observations to judge this timer."
        f.reasons = [f"Only {len(obs)} reading(s) over {span_s:.0f}s; at least {MIN_OBS} readings over {MIN_SPAN_S:.0f}s are required."]
        f.limitations = limitations + ["Keep the page open (and optionally reload it) while monitoring is on, then analyse again."]
        f.evidence = ev
        return f

    offs = _offer_obs(offers)
    reload_ts = sorted(track.reload_events)

    # ---- progression: find resets / increases / restarts after reload ----
    resets: list[dict] = []
    seg_start = 0
    seg_summaries = []
    expiry_t = None
    for i in range(1, len(obs)):
        p, c = obs[i - 1], obs[i]
        dt = (c.t - p.t) / 1000
        if p.value_s <= 0 and expiry_t is None:
            expiry_t = p.t
        if c.value_s <= 0 and expiry_t is None:
            expiry_t = c.t
        if c.value_s > p.value_s + TOL_S:
            reloaded = any(p.t <= r <= c.t for r in reload_ts)
            after_expiry = p.value_s <= TOL_S
            start_val = obs[seg_start].value_s
            big = c.value_s >= 0.8 * max(start_val, 1) or c.value_s - p.value_s > 30
            kind = "restart_after_reload" if reloaded else "restart_after_expiry" if after_expiry else "reset" if big else "increase"
            ev_ = {"type": kind, "t": c.t, "from_s": p.value_s, "to_s": c.value_s, "gap_s": round(dt, 1)}
            resets.append(ev_)
            seg_summaries.append((obs[seg_start], p))
            seg_start = i
    seg_summaries.append((obs[seg_start], obs[-1]))

    anomalies = list(resets)
    # ---- rate vs real time (per uninterrupted segment) ----
    for a, b in seg_summaries:
        el = (b.t - a.t) / 1000
        if el >= SEGMENT_MIN_S and a.value_s > 0 and b.value_s > 0:
            ratio = (a.value_s - b.value_s) / el
            if ratio < STALL_RATIO:
                anomalies.append({"type": "stalled", "t": b.t, "elapsed_s": round(el, 1), "ratio": round(ratio, 2)})
            elif not (RATE_LO <= ratio <= RATE_HI):
                anomalies.append({"type": "rate_mismatch", "t": b.t, "elapsed_s": round(el, 1), "ratio": round(ratio, 2)})

    # ---- reload continuity (consistent timers survive reloads) ----
    for r in reload_ts:
        before = [o for o in obs if o.t < r]; after = [o for o in obs if o.t >= r]
        if before and after:
            pb, na = before[-1], after[0]
            dtr = (na.t - pb.t) / 1000
            if abs((pb.value_s - na.value_s) - dtr) <= max(TOL_S + 2, 0.15 * dtr):
                events.append({"type": "consistent_across_reload", "t": r})

    # ---- offer verification ----
    expiry_persist = None
    if expiry_t is not None:
        before = _offer_before(offs, expiry_t)
        after = [o for o in offs if o.t > expiry_t + 2000]
        if before and after:
            expiry_persist = _same_offer(before, after[0])
            events.append({"type": "offer_persists_after_expiry" if expiry_persist else "offer_changed_after_expiry", "t": expiry_t})
            ev.append(EvidenceItem("offer_after_expiry",
                f"Timer reached zero at {expiry_t}; the offer (price {before.price}) {'was still available unchanged' if expiry_persist else 'changed or became unavailable'} afterwards.",
                expiry_t, track.element, {"price_before": before.price, "n_after": len(after)}))
    offer_same_n = 0
    offer_checked_n = 0
    for e in resets:
        if (
            e["type"] in ("restart_after_expiry", "increase")
            or (
                e["type"] == "restart_after_reload"
                and expiry_persist
            )
        ):
            e["offer_same"] = None
            continue

        b, a = _offer_before(offs, e["t"] - 1500), _offer_after(offs, e["t"] - 1500)
        if b and a:
            offer_checked_n += 1
            e["offer_same"] = _same_offer(b, a)
            offer_same_n += 1 if e["offer_same"] else 0
        else:
            e["offer_same"] = None

    # ---- evidence records for anomalies ----
    desc = {"reset": "Timer jumped back from {from_s:.0f}s to {to_s:.0f}s",
            "increase": "Timer value increased from {from_s:.0f}s to {to_s:.0f}s",
            "restart_after_reload": "After a page reload the timer restarted ({from_s:.0f}s -> {to_s:.0f}s)",
            "restart_after_expiry": "Timer restarted after reaching zero ({from_s:.0f}s -> {to_s:.0f}s)"}
    for e in anomalies:
        if e["type"] in desc:
            text = desc[e["type"]].format(**e)
            if e.get("offer_same") is True:
                text += "; the advertised offer was unchanged."
            elif e.get("offer_same") is False:
                text += "; the offer changed or became unavailable."
            else:
                text += "."
        elif e["type"] == "stalled":
            text = f"Timer barely moved over {e['elapsed_s']}s of real time (rate {e['ratio']}x)."
        else:
            text = f"Timer ran at {e['ratio']}x real time over {e['elapsed_s']}s."
        ev.append(EvidenceItem("timer_anomaly:" + e["type"], text, e["t"], track.element, e))
    events.extend(anomalies)

    reset_n = sum(
        1 for e in resets
        if e["type"] in ("reset", "restart_after_expiry")
        or (
            e["type"] == "restart_after_reload"
            and not expiry_persist
        )
    )
    progression_anomalies = [e for e in anomalies if e["type"] in ("increase", "stalled", "rate_mismatch")]
    repeated = reset_n >= 2
    signals = [s for s, ok in (("repeated timer resets", repeated),
                               ("offer unchanged across a reset", offer_same_n >= 1),
                               ("offer unchanged after the timer expired", bool(expiry_persist))) if ok]

    recurring = bool(RECURRING_RE.search(f"{track.label} " + " ".join(o.raw for o in obs[:3]) + " " + " ".join(o.text for o in offs[:3])))
    if recurring:
        limitations.append("Nearby wording suggests a recurring or daily promotion, which can legitimately restart a timer.")
    limitations.append("Server-side timers and recurring promotions can restart legitimately; this is an observation, not proof of intent.")

    if anomalies or expiry_persist:
        if len(signals) >= 2 and not recurring:
            verdict = "strong_evidence"
        else:
            verdict = "suspicious"
        if reset_n >= 1 and not offs:
            limitations.append("No offer/price data was captured, so offer validity could not be verified.")
        if len(signals) >= 2 and recurring:
            limitations.append("Verdict capped at 'suspicious' because of the recurring-promotion wording.")
        reasons = [s[0].upper() + s[1:] + "." for s in signals]
        reasons += [f"{e['type'].replace('_', ' ').capitalize()} observed." for e in progression_anomalies]
        if not reasons:
            reasons = ["A timer anomaly was observed, but nothing corroborates it yet."]
        f.verdict = verdict
        f.evidence_strength = strength_from_signals(len(signals) + (1 if progression_anomalies and not signals else 0)) if verdict != "strong_evidence" else ("high" if len(signals) >= 3 else "moderate")
        f.explanation = ("Several independent observations indicate the countdown does not behave like a real deadline: " if verdict == "strong_evidence"
                         else "The countdown showed an anomaly, but the evidence is not strong enough to conclude it is fake: ") + "; ".join(r.rstrip(".") for r in reasons) + "."
        f.reasons = reasons
    elif expiry_t is not None and expiry_persist is None:
        f.verdict = "inconclusive"
        f.explanation = "The timer reached zero, but offer availability afterwards was not observed."
        f.reasons = ["Offer data after expiry is missing, so the key check could not be made."]
        limitations.append("Keep monitoring after expiry on a page that shows the offer price/purchase button.")
    else:
        f.verdict = "normal"
        f.evidence_strength = "none"
        if expiry_t is not None:
            f.explanation = "The countdown matched real time and the offer ended or changed after the timer expired."
            f.reasons = ["Progression matched elapsed real time.", "The offer was not available unchanged after expiry."]
        else:
            f.explanation = "The countdown progressed consistently with real time in all readings so far."
            f.reasons = ["Progression matched elapsed real time (no resets, stalls or rate drift)."]
            limitations.append("The timer has not expired yet, so offer validity after expiry was not tested.")
    f.limitations = limitations
    f.evidence = ev
    for e in events:
        e["track"] = track.id
    f.timer_events = events
    return f


def analyse_timers(p: EvidencePayload) -> list[Finding]:
    return [analyse_timer(t, p.offers) for t in p.timers]
