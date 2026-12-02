# Grievance Root-Cause Intelligence (PromptWars x DevLinkHub)
Goal: **fewer repeat complaints**, not just faster classification. Data is SYNTHETIC; baseline figures must come from the department.

| Requirement | Feature | File |
|---|---|---|
| Hindi/English NLP, taxonomy | tokenizer, concept lexicon, dept rules | app/nlp.py |
| Duplicates | SimHash near-duplicate count | app/nlp.py, engine.analyse |
| Root-cause clusters, explainable summaries | TF-IDF clustering + rule causes + evidence | app/engine.py |
| Repeat / resolution-quality signals | reopen rate, closure days | app/engine.py |
| Map, alerts | district tile map, trend-ratio alerts | static/app.js, engine.alerts |
| Interventions, feedback loop | before/after tracking, accept/reject re-ranks | app/main.py |
| Metrics | F1, acceptance, repeat rate, closure rate | engine.metrics |
| Guardrails | PII redaction, shadow mode, audit log, no adverse-action endpoints, consent-gated voice | app/main.py, tests |

## Scored criteria
| Criterion | Where |
|---|---|
| Code quality | Modules `nlp`, `data`, `engine`, `main`; type hints, docstrings, ruff-clean (`pyproject.toml`), CI in `.github/workflows/ci.yml` |
| Security | `SECURITY.md`, CSP and headers, validation, rate and size limits, redaction, bounded audit log, non-root container |
| Efficiency | Analysis precomputed once at startup, gzip, cached static files, no external libraries or CDNs, about 25 KB of frontend |
| Testing | 42 tests in `tests/test_app.py` (NLP, API, security, accessibility, translations) |
| Accessibility | Skip link, landmarks, labelled controls, table alternatives for the map, text not colour alone, large text, 5 languages, dark mode, reduced-motion support |
| Problem alignment | Table above: repeat complaints, root causes, prevention, tracking, guardrails |

## Languages
English, Hindi, Telugu, Tamil, Malayalam: the whole interface (causes, fixes, map, results) switches language, and complaints written in any of these are understood and mapped to the same root cause. Have a native speaker review the wording before real use.

## Design
Apple Health-inspired black and white UI: grouped cards, activity rings, bottom tab bar, automatic dark mode. A Demo tab runs the full flow in one tap. Large text (A- / A+), read-aloud and consent-gated voice input. Motion is gentle and fully disabled when the device's Reduce Motion setting is on.

## Run
    python3 -m venv .venv && source .venv/bin/activate
    pip install -r requirements.txt
    uvicorn app.main:app --reload --port 8080
    pytest -q

## Deploy
    gcloud run deploy grievance-rci --source . --region asia-south1 --allow-unauthenticated
