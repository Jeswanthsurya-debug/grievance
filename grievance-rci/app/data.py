"""Deterministic SYNTHETIC de-identified grievance data with planted root causes."""
import random
from datetime import date, timedelta

CAUSES = [
    ("Sagar", "PHED", "Drinking water", [
        "Handpump not working in our village for days, no spare part available",
        "हैंडपंप खराब है, मिस्त्री के पास स्पेयर पार्ट नहीं है",
        "handpump kharab hai, spare part nahi mil raha",
        "చేతిపంపు చాలా రోజులుగా పని చేయడం లేదు, విడిభాగాలు లేవు",
        "கை பம்பு பல நாட்களாக வேலை செய்யவில்லை, உதிரி பாகங்கள் இல்லை",
        "ഹാൻഡ് പമ്പ് ദിവസങ്ങളായി പ്രവർത്തിക്കുന്നില്ല, സ്പെയർ പാർട്സ് ഇല്ല"]),
    ("Rewa", "Energy", "Electricity", [
        "Transformer burnt again, voltage low every evening",
        "ट्रांसफार्मर फिर जल गया, शाम को वोल्टेज कम रहता है",
        "transformer phir jal gaya, voltage bahut kam hai",
        "ట్రాన్స్‌ఫార్మర్ మళ్లీ కాలిపోయింది, సాయంత్రం వోల్టేజ్ తక్కువగా ఉంది",
        "டிரான்ஸ்பார்மர் மீண்டும் எரிந்துவிட்டது, மாலையில் மின்னழுத்தம் குறைவு",
        "ട്രാൻസ്ഫോർമർ വീണ്ടും കത്തിപ്പോയി, വൈകുന്നേരം വോൾട്ടേജ് കുറവാണ്"]),
    ("Satna", "Food & Civil Supplies", "Ration", [
        "Ration shop says stock finished but portal shows stock available",
        "राशन दुकान पर स्टॉक खत्म बताते हैं, पोर्टल में स्टॉक दिखता है",
        "ration dukan par stock khatam hai, portal mein stock dikh raha hai",
        "రేషన్ దుకాణంలో స్టాక్ లేదంటున్నారు, కానీ పోర్టల్‌లో స్టాక్ ఉంది",
        "ரேஷன் கடையில் இருப்பு இல்லை என்கிறார்கள், ஆனால் போர்ட்டலில் இருப்பு காட்டுகிறது",
        "റേഷൻ കടയിൽ സ്റ്റോക്ക് ഇല്ലെന്ന് പറയുന്നു, പോർട്ടലിൽ സ്റ്റോക്ക് കാണിക്കുന്നു"]),
]
NOISE = [
    ("Municipal", "Sanitation", ["Garbage not collected for a week", "कचरा नहीं उठा रहे हैं", "kachra nahi uthaya gaya", "చెత్త వారం రోజులుగా తీయడం లేదు", "குப்பை ஒரு வாரமாக எடுக்கப்படவில்லை", "മാലിന്യം ഒരാഴ്ചയായി എടുക്കുന്നില്ല"]),
    ("Municipal", "Roads", ["Big pothole on main road", "सड़क पर गड्ढे हैं", "sadak par gadde hain", "ప్రధాన రోడ్డుపై పెద్ద గుంత ఉంది", "முக்கிய சாலையில் பெரிய பள்ளம் உள்ளது", "പ്രധാന റോഡിൽ വലിയ കുഴി ഉണ്ട്"]),
    ("Health", "Health", ["No doctor at the health centre", "डॉक्टर नहीं है", "medicine nahi mil rahi doctor absent", "ఆరోగ్య కేంద్రంలో డాక్టర్ లేరు, మందులు లేవు", "சுகாதார நிலையத்தில் மருத்துவர் இல்லை, மருந்து இல்லை", "ആരോഗ്യ കേന്ദ്രത്തിൽ ഡോക്ടർ ഇല്ല, മരുന്ന് ഇല്ല"]),
    ("Education", "Education", ["Teacher absent in school", "स्कूल में शिक्षक नहीं आते", "school mein teacher nahi aate", "పాఠశాలలో ఉపాధ్యాయుడు రావడం లేదు", "பள்ளியில் ஆசிரியர் வருவதில்லை", "സ്കൂളിൽ അധ്യാപകൻ വരുന്നില്ല"]),
]
DISTRICTS = ["Bhopal", "Indore", "Jabalpur", "Gwalior", "Ujjain", "Sagar", "Rewa", "Satna"]
START = date(2026, 9, 1)
WEEKS = 8


def build(n: int = 1200, seed: int = 7) -> list[dict]:
    r = random.Random(seed)
    rows = []
    for i in range(n):
        if r.random() < 0.45:
            dist, dept, cat, texts = r.choice(CAUSES)
            week = min(WEEKS - 1, int(r.triangular(0, WEEKS, WEEKS - 0.5)))
            reopen_p, close_mu = 0.38, 14
            if r.random() > 0.85:
                dist = r.choice(DISTRICTS)
        else:
            dept, cat, texts = r.choice(NOISE)
            dist, week = r.choice(DISTRICTS[:5]), r.randrange(WEEKS)
            reopen_p, close_mu = 0.08, 5
        text = r.choice(texts)
        if r.random() < 0.25:
            text += f" Contact {r.choice('6789')}{r.randrange(10**9):09d}"
        rows.append({
            "id": f"T{i:04d}", "text": text, "department": dept, "category": cat, "district": dist,
            "week": week, "created_at": (START + timedelta(days=week * 7 + r.randrange(7))).isoformat(),
            "reopened": r.random() < reopen_p, "closure_days": max(1, round(r.gauss(close_mu, 3))),
            "status": "closed" if r.random() < 0.85 else "open",
        })
    return rows
