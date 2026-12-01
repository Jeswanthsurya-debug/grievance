"""Pure-Python Hindi/Hinglish/English NLP: redaction, concept mapping, TF-IDF, clustering, SimHash."""
import hashlib
import math
import re
from collections import Counter

TOKEN = re.compile(r"[\u0900-\u0D7F]+|[a-z0-9]+")
PII = [
    (re.compile(r"\b\d{4}\s?\d{4}\s?\d{4}\b"), "[AADHAAR]"),
    (re.compile(r"\b[6-9]\d{9}\b"), "[PHONE]"),
    (re.compile(r"[\w.+-]+@[\w-]+\.[\w.]+"), "[EMAIL]"),
    (re.compile(r"\b\d{6}\b"), "[PIN]"),
    (re.compile(r"(?i)\b(my name is|mera naam)\s+[a-z]+"), r"\1 [NAME]"),
]
LEX = {
    "हैंडपंप": "handpump", "handpump": "handpump", "pump": "handpump",
    "स्पेयर": "spare", "spare": "spare", "पार्ट": "spare", "part": "spare", "parts": "spare",
    "ट्रांसफार्मर": "transformer", "transformer": "transformer", "जल": "burnt", "jal": "burnt",
    "burnt": "burnt", "वोल्टेज": "voltage", "voltage": "voltage", "बिजली": "power", "bijli": "power",
    "power": "power", "पानी": "water", "pani": "water", "water": "water",
    "राशन": "ration", "ration": "ration", "स्टॉक": "stock", "stock": "stock",
    "पोर्टल": "portal", "portal": "portal", "कचरा": "garbage", "kachra": "garbage",
    "garbage": "garbage", "नाली": "drain", "nali": "drain", "drain": "drain",
    "सड़क": "road", "sadak": "road", "road": "road", "गड्ढे": "pothole", "gadde": "pothole",
    "pothole": "pothole", "डॉक्टर": "doctor", "doctor": "doctor", "दवा": "medicine",
    "dawai": "medicine", "medicine": "medicine", "शिक्षक": "teacher", "shikshak": "teacher",
    "teacher": "teacher", "स्कूल": "school", "school": "school",
}
STOP = {"the", "is", "in", "a", "of", "for", "not", "and", "to", "hai", "ka", "ki", "ke", "se", "me",
        "mein", "nahi", "on", "at", "again", "our", "no", "are", "has", "have", "since", "from",
        "है", "का", "की", "के", "से", "नहीं", "और", "में", "फिर", "कई", "दिनों"}
DEPT_CONCEPTS = {
    "PHED": {"handpump", "water", "spare"},
    "Energy": {"transformer", "voltage", "power", "burnt"},
    "Food & Civil Supplies": {"ration", "stock", "portal"},
    "Municipal": {"garbage", "drain", "road", "pothole"},
    "Health": {"doctor", "medicine"},
    "Education": {"teacher", "school"},
}


STEMS = {
    # Telugu
    "చేతిపంపు": "handpump", "పంపు": "handpump", "విడిభాగ": "spare", "ట్రాన్స్": "transformer", "వోల్టేజ్": "voltage",
    "కాలిపో": "burnt", "కరెంట్": "power", "నీరు": "water", "రేషన్": "ration", "స్టాక్": "stock", "పోర్టల్": "portal",
    "చెత్త": "garbage", "రోడ్డు": "road", "గుంత": "pothole", "డాక్టర్": "doctor", "మందు": "medicine",
    "ఉపాధ్యాయ": "teacher", "పాఠశాల": "school", "కాలువ": "drain",
    # Tamil
    "பம்பு": "handpump", "உதிரி": "spare", "டிரான்ஸ்": "transformer", "மின்னழுத்த": "voltage", "எரிந்": "burnt",
    "மின்சார": "power", "தண்ணீர்": "water", "ரேஷன்": "ration", "இருப்பு": "stock", "போர்ட்டல்": "portal",
    "குப்பை": "garbage", "சாலை": "road", "பள்ளம்": "pothole", "மருத்துவர்": "doctor", "மருந்து": "medicine",
    "ஆசிரியர்": "teacher", "பள்ளி": "school", "வாய்க்கால்": "drain",
    # Malayalam
    "പമ്പ": "handpump", "സ്പെയ": "spare", "ട്രാൻസ്": "transformer", "വോൾട്ട": "voltage", "കത്തി": "burnt",
    "വൈദ്യുത": "power", "വെള്ളം": "water", "റേഷൻ": "ration", "സ്റ്റോക്ക": "stock", "പോർട്ടൽ": "portal",
    "മാലിന്യ": "garbage", "റോഡ": "road", "കുഴി": "pothole", "ഡോക്ടർ": "doctor", "മരുന്ന": "medicine",
    "അധ്യാപക": "teacher", "സ്കൂൾ": "school", "ഓട": "drain",
}
CONCEPTS = set(LEX.values()) | set(STEMS.values())
SCRIPTS = {"hi": (0x0900, 0x097F), "ta": (0x0B80, 0x0BFF), "te": (0x0C00, 0x0C7F), "ml": (0x0D00, 0x0D7F)}


def redact(text: str) -> str:
    """Remove phone, Aadhaar, email, PIN and self-declared names before any processing."""
    for pattern, repl in PII:
        text = pattern.sub(repl, text)
    return text


def _map(tok: str) -> str:
    """Map a word to a shared concept (exact match, else stem match for Indic scripts)."""
    if tok in LEX:
        return LEX[tok]
    if tok.isascii():
        return tok
    for stem, concept in STEMS.items():
        if stem in tok:
            return concept
    return tok


def tokens(text: str) -> list[str]:
    """Tokenise Indic/Latin text and map words to shared concepts."""
    text = text.replace("\u200c", "").replace("\u200d", "").lower()
    out = [_map(t) for t in TOKEN.findall(text)]
    return [t for t in out if t not in STOP and not t.isdigit()]


def concepts(toks: list[str]) -> list[str]:
    """Keep only shared concept words (language-independent); fall back to all tokens."""
    return [t for t in toks if t in CONCEPTS] or toks


def classify(toks: list[str]) -> str:
    """Rule-based department taxonomy mapping (explainable concept overlap)."""
    scores = {d: sum(1 for t in toks if t in c) for d, c in DEPT_CONCEPTS.items()}
    best = max(scores, key=scores.get)
    return best if scores[best] else "Other"


def language(text: str) -> str:
    """Detect en/hi/ta/te/ml by dominant script."""
    best, best_n = "en", 3
    for code, (lo, hi) in SCRIPTS.items():
        n = sum(1 for ch in text if lo <= ord(ch) <= hi)
        if n > best_n:
            best, best_n = code, n
    return best


def idf_table(docs: list[list[str]]) -> dict[str, float]:
    df = Counter(t for d in docs for t in set(d))
    n = len(docs)
    return {t: math.log((1 + n) / (1 + c)) + 1 for t, c in df.items()}


def vectorise(toks: list[str], idf: dict[str, float]) -> dict[str, float]:
    vec = {t: c * idf.get(t, 1.0) for t, c in Counter(toks).items()}
    norm = math.sqrt(sum(v * v for v in vec.values())) or 1.0
    return {t: v / norm for t, v in vec.items()}


def cosine(a: dict[str, float], b: dict[str, float]) -> float:
    if len(a) > len(b):
        a, b = b, a
    num = sum(v * b.get(t, 0.0) for t, v in a.items())
    den = math.sqrt(sum(v * v for v in a.values())) * math.sqrt(sum(v * v for v in b.values()))
    return num / den if den else 0.0


def cluster(vecs: list[dict[str, float]], threshold: float = 0.3) -> list[int]:
    """Greedy centroid clustering; returns a cluster index per vector."""
    centroids: list[dict[str, float]] = []
    labels = []
    for v in vecs:
        best, best_s = -1, 0.0
        for i, c in enumerate(centroids):
            s = cosine(v, c)
            if s > best_s:
                best, best_s = i, s
        if best_s >= threshold:
            for t, w in v.items():
                centroids[best][t] = centroids[best].get(t, 0.0) + w
            labels.append(best)
        else:
            centroids.append(dict(v))
            labels.append(len(centroids) - 1)
    return labels


def simhash(toks: list[str]) -> int:
    acc = [0] * 64
    for t in toks:
        h = int(hashlib.md5(t.encode()).hexdigest()[:16], 16)
        for i in range(64):
            acc[i] += 1 if (h >> i) & 1 else -1
    return sum(1 << i for i in range(64) if acc[i] > 0)


def hamming(a: int, b: int) -> int:
    return bin(a ^ b).count("1")
