"""Analytics: clusters, root causes, repeat signals, alerts, metrics, feedback and interventions."""
from collections import Counter

from . import data, nlp

RULES = {
    "spare": "supply_gap", "transformer": "transformer_capacity", "stock": "stock_mismatch",
    "garbage": "collection_routes", "pothole": "road_maintenance", "doctor": "staff_absence",
    "teacher": "staff_absence",
}
MAX_AUDIT = 500
AUDIT: list[dict] = []
FEEDBACK: dict[str, list[str]] = {}
INTERVENTIONS: list[dict] = []
STATE: dict = {"shadow": True}


def log(action: str, detail: str) -> None:
    """Append-only audit trail of every model output and officer action."""
    AUDIT.append({"n": (AUDIT[-1]["n"] + 1) if AUDIT else 1, "action": action, "detail": detail[:200]})
    del AUDIT[:-MAX_AUDIT]


def _summarise(dept, members, idf):
    freq = Counter(t for m in members for t in set(m["con"]))
    terms = [t for t, _ in sorted(freq.items(), key=lambda kv: -kv[1] * idf.get(kv[0], 1))[:5]]
    key = next((RULES[t] for t in terms if t in RULES), "review")
    weekly = [sum(1 for m in members if m["week"] == w) for w in range(data.WEEKS)]
    early = max(1.0, sum(weekly[:6]) / 6)
    trend = round((sum(weekly[6:]) / 2) / early, 2)
    repeat = round(sum(m["reopened"] for m in members) / len(members), 3)
    dists = Counter(m["district"] for m in members).most_common(3)
    closure = round(sum(m["closure_days"] for m in members) / len(members), 1)
    score = len(members) * (0.5 + repeat) * (1 + 0.5 * max(0, trend - 1))
    return {
        "dept": dept, "size": len(members), "districts": dists, "repeat_rate": repeat,
        "avg_closure_days": closure, "weekly": weekly, "trend_ratio": trend, "terms": terms,
        "cause": key, "intervention": key, "score": round(score, 1),
        "examples": list(dict.fromkeys(m["clean"] for m in members))[:3],
    }


def _build():
    tickets = data.build()
    for t in tickets:
        t["clean"] = nlp.redact(t["text"])
        t["tok"] = nlp.tokens(t["clean"])
        t["pred"] = nlp.classify(t["tok"])
        t["con"] = nlp.concepts(t["tok"])
    idf = nlp.idf_table([t["con"] for t in tickets])
    clusters = []
    for dept in sorted({t["pred"] for t in tickets}):
        grp = [t for t in tickets if t["pred"] == dept]
        labels = nlp.cluster([nlp.vectorise(t["con"], idf) for t in grp])
        for lab in set(labels):
            members = [g for g, lb in zip(grp, labels, strict=True) if lb == lab]
            if len(members) >= 8:
                clusters.append(_summarise(dept, members, idf))
    clusters.sort(key=lambda c: -c["score"])
    for i, c in enumerate(clusters, 1):
        c["id"] = f"C{i:02d}"
    return tickets, idf, clusters


TICKETS, IDF, CLUSTERS = _build()
HASHES = [nlp.simhash(t["con"]) for t in TICKETS]


def ranked() -> list[dict]:
    def adj(c):
        v = FEEDBACK.get(c["id"], [])
        return c["score"] * (1 + 0.1 * (v.count("accept") - v.count("reject")))
    return sorted(CLUSTERS, key=lambda c: -adj(c))


def alerts() -> list[dict]:
    return [{"cluster": c["id"], "cause": c["cause"], "ratio": c["trend_ratio"],
             "districts": [d for d, _ in c["districts"]]}
            for c in CLUSTERS if c["trend_ratio"] >= 1.8 and c["size"] >= 15]


def map_data() -> list[dict]:
    out = []
    for d in data.DISTRICTS:
        ts = [t for t in TICKETS if t["district"] == d]
        out.append({"district": d, "count": len(ts),
                    "repeat_rate": round(sum(t["reopened"] for t in ts) / max(1, len(ts)), 3)})
    return out


def analyse(text: str) -> dict:
    clean = nlp.redact(text)
    toks = nlp.tokens(clean)
    con = nlp.concepts(toks)
    sh = nlp.simhash(con)
    dup = sum(1 for h in HASHES if nlp.hamming(sh, h) <= 3)
    dept = nlp.classify(toks)
    vec = nlp.vectorise(con, IDF)
    best, best_s = None, 0.0
    for c in CLUSTERS:
        if c["dept"] == dept:
            s = nlp.cosine(vec, nlp.vectorise(c["terms"], IDF))
            if s > best_s:
                best, best_s = c, s
    log("analyze", clean)
    return {"redacted": clean, "language": nlp.language(text), "department": dept, "near_duplicates": dup,
            "cluster": best["id"] if best else None, "cause": best["cause"] if best else None,
            "similarity": round(best_s, 2), "shadow_mode": STATE["shadow"]}


def macro_f1() -> float:
    test = TICKETS[::5]
    f1s = []
    for lab in {t["department"] for t in test}:
        tp = sum(1 for t in test if t["pred"] == lab and t["department"] == lab)
        fp = sum(1 for t in test if t["pred"] == lab and t["department"] != lab)
        fn = sum(1 for t in test if t["pred"] != lab and t["department"] == lab)
        f1s.append(2 * tp / (2 * tp + fp + fn) if tp else 0.0)
    return round(sum(f1s) / len(f1s), 3)


def metrics() -> dict:
    votes = [v for vs in FEEDBACK.values() for v in vs]
    done = sum(1 for i in INTERVENTIONS if i["status"] == "done")
    return {
        "classification_f1": macro_f1(),
        "repeat_complaint_rate": round(sum(t["reopened"] for t in TICKETS) / len(TICKETS), 3),
        "review_acceptance": round(votes.count("accept") / len(votes), 2) if votes else None,
        "action_closure_rate": round(done / len(INTERVENTIONS), 2) if INTERVENTIONS else None,
        "emerging_issues": len(alerts()), "tickets": len(TICKETS), "synthetic": True,
    }


def intervention_effect(cluster_id: str, week: int) -> dict:
    c = next(c for c in CLUSTERS if c["id"] == cluster_id)
    before, after = c["weekly"][:week], c["weekly"][week:]
    return {"before_per_week": round(sum(before) / max(1, len(before)), 1),
            "after_per_week": round(sum(after) / len(after), 1) if after else None}
