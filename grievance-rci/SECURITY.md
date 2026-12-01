# Security and privacy

Threats considered and controls in place:

| Threat | Control |
|---|---|
| Personal data exposure | Phone, Aadhaar, email, PIN and self-declared names are redacted before any processing, storage or display (`app/nlp.py`). |
| Injection / XSS | All input validated by Pydantic (length, enums, patterns). The UI writes only with `textContent`; CSP is `default-src 'self'` with no inline scripts or styles. |
| Abuse / DoS | Per-IP rate limit (120/min), 10 KB request cap, bounded audit log, input length limits. |
| Clickjacking, sniffing | `X-Frame-Options: DENY`, `frame-ancestors 'none'`, `nosniff`, `Referrer-Policy: no-referrer`, HSTS. |
| Unfair automated decisions | No endpoint penalises or flags a complainant or officer. Shadow mode is on by default. Every model output is written to an audit log. |
| Voice data | Speech input is off until the user consents and runs only in the browser. |
| Secrets | None required. No keys in the repo. Container runs as a non-root user. |
| Error leakage | Validation errors return 422 without stack traces. |
