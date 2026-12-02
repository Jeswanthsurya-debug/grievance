import re
from pathlib import Path

from fastapi.testclient import TestClient

from app import engine, nlp
from app.main import app

c = TestClient(app)


def test_redact_pii():
    out = nlp.redact("call 9826012345 or a@b.com aadhaar 1234 5678 9012 pin 462001")
    assert all(x in out for x in ("[PHONE]", "[EMAIL]", "[AADHAAR]", "[PIN]"))


def test_hinglish_maps_to_same_concepts():
    assert nlp.tokens("हैंडपंप खराब है") [0] == nlp.tokens("handpump kharab hai")[0] == "handpump"


def test_classify_and_language():
    assert nlp.classify(nlp.tokens("transformer jal gaya")) == "Energy"
    assert nlp.language("राशन दुकान पर स्टॉक खत्म") == "hi"


def test_simhash_near_duplicate():
    a, b = nlp.simhash(nlp.tokens("handpump spare part missing")), nlp.simhash(nlp.tokens("handpump spare part missing"))
    assert nlp.hamming(a, b) == 0


def test_planted_root_causes_found():
    causes = {x["cause"] for x in engine.CLUSTERS}
    assert {"supply_gap", "transformer_capacity", "stock_mismatch"} <= causes


def test_f1_reasonable():
    assert engine.macro_f1() > 0.9


def test_alerts_exist():
    assert len(engine.alerts()) >= 1


def test_security_headers_and_health():
    r = c.get("/healthz")
    assert r.status_code == 200 and "default-src 'self'" in r.headers["content-security-policy"]


def test_validation_rejects_bad_input():
    assert c.post("/api/analyze", json={"text": "x"}).status_code == 422
    assert c.post("/api/feedback", json={"cluster_id": "bad", "verdict": "accept"}).status_code == 422


def test_analyze_redacts_and_logs():
    r = c.post("/api/analyze", json={"text": "handpump kharab hai spare part nahi 9826012345 <script>"})
    assert r.status_code == 200 and "9826012345" not in r.json()["redacted"] and r.json()["shadow_mode"] is True
    assert any(a["action"] == "analyze" for a in c.get("/api/audit").json())


def test_feedback_and_metrics():
    cid = c.get("/api/clusters").json()[0]["id"]
    assert c.post("/api/feedback", json={"cluster_id": cid, "verdict": "accept"}).status_code == 200
    assert c.get("/api/metrics").json()["review_acceptance"] is not None


def test_intervention_tracking():
    cid = c.get("/api/clusters").json()[0]["id"]
    r = c.post("/api/interventions", json={"cluster_id": cid, "action": "Stock parts", "status": "done", "effective_week": 4})
    assert r.status_code == 200 and r.json()["before_per_week"] is not None


def test_no_adverse_action_endpoint():
    paths = " ".join(r.path for r in app.routes)
    assert not any(w in paths for w in ("penalise", "penalize", "block", "ban", "suspend"))


def test_unknown_cluster_404():
    assert c.get("/api/clusters/C99").status_code == 404


def test_south_indian_languages_map_to_concepts():
    assert "handpump" in nlp.tokens("చేతిపంపు చాలా రోజులుగా పని చేయడం లేదు")
    assert "transformer" in nlp.tokens("டிரான்ஸ்பார்மர் மீண்டும் எரிந்துவிட்டது")
    assert "stock" in nlp.tokens("റേഷൻ കടയിൽ സ്റ്റോക്ക് ഇല്ല")


def test_language_detection():
    assert [nlp.language(x) for x in ("hello world", "हैंडपंप खराब है", "చేతిపంపు పని చేయడం", "பம்பு வேலை செய்யவில்லை", "പമ്പ് പ്രവർത്തിക്കുന്നില്ല")] == ["en", "hi", "te", "ta", "ml"]


def test_same_cause_in_every_language():
    texts = ["Handpump not working, no spare part", "हैंडपंप खराब है स्पेयर पार्ट नहीं", "చేతిపంపు పని చేయడం లేదు, విడిభాగాలు లేవు",
             "கை பம்பு வேலை செய்யவில்லை, உதிரி பாகங்கள் இல்லை", "ഹാൻഡ് പമ്പ് പ്രവർത്തിക്കുന്നില്ല, സ്പെയർ പാർട്സ് ഇല്ല"]
    assert {c.post("/api/analyze", json={"text": x}).json()["cause"] for x in texts} == {"supply_gap"}


# ---- security, efficiency, accessibility and alignment checks ----
ROOT = Path(__file__).resolve().parent.parent


def test_all_security_headers_present():
    r = c.get("/healthz")
    for h in ("x-content-type-options", "x-frame-options", "referrer-policy", "permissions-policy", "strict-transport-security", "x-request-id"):
        assert h in r.headers
    assert r.headers["x-frame-options"] == "DENY"


def test_csp_blocks_inline_script():
    csp = c.get("/").headers["content-security-policy"]
    assert "unsafe-inline" not in csp and "'self'" in csp


def test_api_not_cached_static_cached():
    assert c.get("/api/metrics").headers["cache-control"] == "no-store"
    assert "max-age" in c.get("/static/app.js").headers["cache-control"]


def test_oversized_body_rejected():
    assert c.post("/api/analyze", content="x" * 20000, headers={"content-type": "application/json"}).status_code == 413


def test_text_too_long_rejected():
    assert c.post("/api/analyze", json={"text": "a" * 1001}).status_code == 422


def test_rate_limit_returns_429():
    from app import main
    main.HITS["testclient"] = [__import__("time").time()] * main.RATE_LIMIT
    assert c.get("/healthz").status_code == 429
    main.HITS.clear()


def test_readyz_and_healthz():
    assert c.get("/readyz").json()["ready"] is True and c.get("/healthz").json()["ok"] is True


def test_xss_payload_is_data_not_markup():
    r = c.post("/api/analyze", json={"text": "<img src=x onerror=alert(1)> handpump"})
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/json")


def test_redact_name_and_aadhaar_variants():
    assert "[NAME]" in nlp.redact("my name is Ramesh and I live here")
    assert "[AADHAAR]" in nlp.redact("1234 5678 9012")
    assert nlp.redact("no personal data here") == "no personal data here"


def test_empty_and_unicode_edge_cases():
    assert nlp.tokens("") == [] and nlp.classify([]) == "Other"
    assert nlp.cosine({}, {"a": 1.0}) == 0.0
    assert nlp.language("!!!???") == "en"


def test_near_duplicate_found_for_planted_text():
    r = c.post("/api/analyze", json={"text": "handpump kharab hai, spare part nahi mil raha"}).json()
    assert r["near_duplicates"] > 0


def test_cluster_filters_and_detail():
    all_c = c.get("/api/clusters").json()
    assert len(all_c) >= 5
    assert all(x["dept"] == "Energy" for x in c.get("/api/clusters?department=Energy").json())
    d = c.get(f"/api/clusters/{all_c[0]['id']}").json()
    assert {"cause", "intervention", "weekly", "examples"} <= d.keys()


def test_cluster_examples_are_redacted():
    for cl in engine.CLUSTERS:
        assert not any(re.search(r"\b[6-9]\d{9}\b", e) for e in cl["examples"])


def test_map_covers_all_districts():
    assert len(c.get("/api/map").json()) == 8


def test_shadow_mode_toggle_and_audit():
    assert c.post("/api/shadow-mode", json={"enabled": False}).json() == {"shadow": False}
    assert c.post("/api/analyze", json={"text": "transformer jal gaya"}).json()["shadow_mode"] is False
    c.post("/api/shadow-mode", json={"enabled": True})


def test_audit_log_is_bounded():
    for _ in range(engine.MAX_AUDIT + 20):
        engine.log("analyze", "x")
    assert len(engine.AUDIT) == engine.MAX_AUDIT


def test_feedback_reranks_clusters():
    first = c.get("/api/clusters").json()[1]["id"]
    for _ in range(30):
        c.post("/api/feedback", json={"cluster_id": first, "verdict": "accept"})
    assert c.get("/api/clusters").json()[0]["id"] == first


def test_action_closure_rate_metric():
    cid = c.get("/api/clusters").json()[0]["id"]
    c.post("/api/interventions", json={"cluster_id": cid, "action": "supply_gap", "status": "in_progress"})
    assert 0 < c.get("/api/metrics").json()["action_closure_rate"] <= 1


def test_invalid_intervention_status_rejected():
    assert c.post("/api/interventions", json={"cluster_id": "C01", "action": "abc", "status": "bad"}).status_code == 422


def test_index_accessibility_basics():
    html = (ROOT / "static/index.html").read_text(encoding="utf-8")
    assert 'lang="en"' in html and 'class="skip"' in html and "<main" in html and "<nav" in html and "<header" in html
    assert 'name="viewport"' in html and "<h1" in html


def test_no_unsafe_dom_and_motion_respects_reduced_motion():
    js = (ROOT / "static/app.js").read_text(encoding="utf-8")
    css = (ROOT / "static/style.css").read_text(encoding="utf-8")
    assert "innerHTML" not in js and "eval(" not in js and ".style.cssText" not in js and 'setAttribute("style"' not in js
    guard = css.index("prefers-reduced-motion:no-preference")
    assert css.count("@keyframes") == 2 and css.index("@keyframes") > guard
    assert css.index("animation") > guard and css.index("transition") > guard


def test_translations_complete_for_every_language():
    src = (ROOT / "static/i18n.js").read_text(encoding="utf-8")
    keys = {}
    for code in ("en", "hi", "te", "ta", "ml"):
        block = re.search(rf"\n{code}: \{{(.*?)\n\}},", src, re.S).group(1)
        keys[code] = set(re.findall(r"\b([a-z_0-9]+): ", block))
    assert all(keys[code] == keys["en"] for code in keys)
    assert len(keys["en"]) > 90


def test_every_cluster_cause_and_fix_has_translation():
    src = (ROOT / "static/i18n.js").read_text(encoding="utf-8")
    for cl in engine.CLUSTERS:
        assert f"cause_{cl['cause']}:" in src and f"fix_{cl['intervention']}:" in src


def test_no_adverse_action_wording_in_api():
    assert not any(w in r.path for r in app.routes for w in ("penal", "block", "suspend", "punish", "blacklist"))


def test_f1_and_repeat_rate_in_range():
    m = c.get("/api/metrics").json()
    assert 0 <= m["classification_f1"] <= 1 and 0 < m["repeat_complaint_rate"] < 1 and m["synthetic"] is True


def test_demo_tab_and_monochrome_theme():
    js = (ROOT / "static/app.js").read_text(encoding="utf-8")
    css = (ROOT / "static/style.css").read_text(encoding="utf-8")
    assert '"demo"' in js and "async demo()" in js and "/api/interventions" in js
    assert "--accent:#000" in css and "--accent:#fff" in css


def test_demo_flow_all_languages_same_cause():
    samples = re.findall(r'^  (?:en|hi|te|ta|ml): "(.*)",$', (ROOT / "static/i18n.js").read_text(encoding="utf-8").split("export const DIST")[0], re.M)
    assert len(samples) == 5
    assert len({c.post("/api/analyze", json={"text": x}).json()["cause"] for x in samples}) == 1
