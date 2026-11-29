"""Keyword fit score between a job ad and a profile.

Ported from Neela's score_jd_match.py: unigrams + known technical bigrams,
German terms mapped to English, weighted by how often the ad uses each term.
Score = share of the ad's keyword weight that the profile covers.
"""
import re
from collections import Counter

STOP_WORDS = {
    "a","an","the","and","or","but","in","on","at","to","for","of","with",
    "is","are","was","were","be","been","being","have","has","had","do","does",
    "did","will","would","could","should","may","might","shall","can","not",
    "that","this","these","those","it","its","we","you","your","our","their",
    "as","by","from","up","about","into","through","during","before","after",
    "above","below","between","out","off","over","under","then","once","here",
    "there","all","any","both","each","few","more","most","other","some","such",
    "no","nor","so","yet","if","while","where","when","how","what","which","who",
    "than","also","very","just","well","work","working","team","job","role",
    "position","candidate","strong","good","excellent","experience","ability",
    "knowledge","understanding","including","required","preferred","plus",
    "you'll","you're","we're","we'll","they","them","he","she","his","her",
    "i","me","my","us","own","same","different","new","using","use","within",
    "across","per","via","etc","e.g","i.e","eg","ie","key","like","able",
    "based","related","relevant","one","two","three","four","five",
    "first","second","third","make","made","take","taken","given","give",
    "help","need","needs","used","uses","part","parts","place","get","set",
    # Generic role/JD verbs — not useful for matching
    "support","assist","prepare","ensure","maintain","develop","analyse","analyze",
    "evaluate","document","report","reports","results","responsibilities",
    "run","setup","join","looking","motivated","solid","current","currently",
    "enrolled","programme","program","spoken","written","independently","structured",
    "reliable","spoken","plus","familiarity","perform","performing","maintenance",
    "testing","trials","integration","processing","automation","scripting",
    # Company/location names (not skills)
    "nokia","bell","labs","ericsson","siemens","bosch","munich","berlin",
    "germany","europe","gmbh","ag","ltd","inc",
    # Filler JD words
    "testbed","simulations","simulation","heterogeneous","research",
}

# ── German stop words (JDs from German companies) ─────────────────────────────
# NOTE: stored in umlaut-normalized form (ae/oe/ue/ss) — _tokenize normalizes first.
GERMAN_STOP_WORDS = {
    "der","die","das","den","dem","des","ein","eine","einen","einem","einer",
    "und","oder","aber","auch","mit","fuer","von","zu","zum","zur","im","in",
    "am","an","auf","aus","bei","bis","durch","nach","ueber","unter","vor",
    "als","wie","wir","du","dich","dir","dein","deine","deinem","deiner",
    "sie","ihre","ihrer","uns","unser","unsere","unserem","unserer","unseren",
    "ist","sind","war","waren","wird","werden","wurde","wurden","kann","koennen",
    "hast","hat","haben","bist","sein","seine","sich","es","man","sowie","bzw",
    "sehr","gut","gute","guten","guter","erste","erster","neue","neuen","neuer",
    "mehr","alle","allen","aller","noch","nur","schon","dann","dabei","dazu",
    "hier","dort","diese","dieser","dieses","diesen","jetzt","bereit","gerne",
    # JD filler (German)
    "aufgaben","qualifikationen","kenntnisse","erfahrung","erfahrungen",
    "studium","student","studentin","studierende","studierst","studierenden",
    "bereich","bereichen","team","teams","stelle","stellen","bewerbung",
    "unterstuetzung","unterstuetzt","mitarbeit","zuarbeit","taetigkeit",
    "arbeitsweise","selbststaendige","selbststaendig","strukturiert","strukturierte",
    "analytisch","analytische","eigeninitiative","faehigkeit","interesse",
    "vorteil","wort","schrift","deutsch","deutschkenntnisse","englisch",
    "englischkenntnisse","sprachen","laufendes","laufenden","vergleichbare",
    "vergleichbaren","fachrichtung","studienrichtung","hochschule","universitaet",
    "wochenstunden","stunden","woche","monate","monaten","standort","umfeld",
    "unternehmen","firma","branche","kolleginnen","kollegen","spannende",
    "spannenden","moeglichkeit","moeglichkeiten","entwicklung","entwickeln",
    "arbeiten","arbeitest","bringst","bietest","bieten","suchen","freuen",
    "vorzugsweise","untersuchung","vergleich","konzepte","konzepten",
    "aufbereitung","praesentation","ergebnisse","ergebnissen","modern",
    "moderne","modernen","moderner","technisch","technische","technischer",
    "technischen","fundierte","fundiert","herausfordernd","herausfordernden",
    "prototypisch","prototypische","optional","bereichen","masterstudium",
    "bachelorstudium","einarbeiten","themen","fragestellungen","eigenverantwortlich",
    "faehigkeiten","kompetenz","problemloesungskompetenz","hoher","hohe","hohen",
}
STOP_WORDS |= GERMAN_STOP_WORDS

# ── German : English technical term map ───────────────────────────────────────
# Keys in umlaut-normalized lowercase. Values are English tokens (space-separated
# : each counted; multi-word values matching KNOWN_BIGRAMS also counted as bigram).
DE_EN_MAP = {
    "nachrichtentechnik":        "communications engineering",
    "nachrichtenuebertragung":   "digital communication transmission",
    "funkkommunikation":         "wireless communication radio",
    "funkverfahren":             "radio transmission",
    "funk":                      "radio",
    "mobilfunk":                 "mobile communication cellular",
    "mobilfunknetz":             "mobile network",
    "mobilfunknetze":            "mobile network",
    "telekommunikation":         "telecommunications",
    "netzwerk":                  "network",
    "netzwerke":                 "network",
    "netzwerken":                "network",
    "netz":                      "network",
    "netze":                     "network",
    "netzen":                    "network",
    "signalverarbeitung":        "signal processing",
    "kanalcodierung":            "channel coding",
    "kanalschaetzung":           "channel estimation",
    "modulationsverfahren":      "modulation",
    "uebertragungsverfahren":    "transmission scheme",
    "uebertragung":              "transmission",
    "elektrotechnik":            "electrical engineering",
    "informatik":                "computer science",
    "informationstechnik":       "information technology",
    "hochfrequenz":              "rf radio frequency",
    "hochfrequenztechnik":       "rf engineering",
    "messtechnik":               "measurement test",
    "messungen":                 "measurement",
    "messung":                   "measurement",
    "regelungstechnik":          "control engineering",
    "programmierung":            "programming",
    "programmierkenntnisse":     "programming",
    "softwareentwicklung":       "software development",
    "datenverarbeitung":         "data processing",
    "datenanalyse":              "data analysis",
    "kuenstliche":               "artificial",
    "intelligenz":               "intelligence",
    "maschinelles":              "machine",
    "lernen":                    "learning",
    "antennentechnik":           "antenna",
    "schaltungstechnik":         "circuit design",
    "mathematischer":            "mathematical",
    "mathematische":             "mathematical",
    "modellierung":              "modeling modelling",
    "simulationen":              "simulation",
    "energieeffizienz":          "energy efficiency",
    "echtzeit":                  "real-time",
    "eingebettete":              "embedded",
    "drahtlose":                 "wireless",
    "drahtlosen":                "wireless",
    "drahtloser":                "wireless",
    "optische":                  "optical",
    "protokolle":                "protocols",
    "protokollen":               "protocols",
    "schnittstellen":            "interfaces",
    "werkzeuge":                 "tools",
    "werkzeugen":                "tools",
    "leistungsfaehigkeit":       "performance",
    "robustheit":                "robustness",
    "stoerbedingungen":          "interference",
    "auswertung":                "analysis evaluation",
    "versuchsaufbau":            "test setup",
    "pruefung":                  "testing validation",
    "validierung":               "validation",
    "kommunikationssysteme":     "communication systems",
    "kommunikationssystemen":    "communication systems",
    "kommunikationstechnik":     "communication engineering",
    "kanal":                     "channel",
    "kanaele":                   "channel",
    "algorithmen":               "algorithms",
    "analyse":                   "analysis",
    "detektierbarkeit":          "detection",
    "digitale":                  "digital",
    "digitaler":                 "digital",
    "digitalen":                 "digital",
    "systeme":                   "systems",
    "systemen":                  "systems",
    "verfahren":                 "methods",
    "entwicklungsumgebung":      "development environment",
    "versionsverwaltung":        "git version control",
    "datenbanken":               "databases",
    "betriebssysteme":           "operating systems",
    "rechnernetze":              "computer networks",
    "funknetze":                 "radio networks",
    "funknetzen":                "radio networks",
    "satellitenkommunikation":   "satellite communication",
}


def _normalize_de(text: str) -> str:
    """Normalize German umlauts/ß so tokens survive the a-z regex."""
    return (text.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue")
                .replace("Ä", "Ae").replace("Ö", "Oe").replace("Ü", "Ue")
                .replace("ß", "ss"))

# ── Technical bigrams that should be treated as single units ─────────────────
KNOWN_BIGRAMS = {
    "5g nr", "5g core", "5g ran", "6g research", "open ran", "o-ran",
    "lte 4g", "lte/4g", "mm-wave", "mmwave", "network slicing",
    "network virtualisation", "network virtualization",
    "omnet++", "omnetpp", "matlab simulink", "free5gc",
    "python c++", "machine learning", "deep learning",
    "cloud computing", "edge computing", "network function",
    "radio access", "core network", "base station",
    "signal processing", "software defined", "sdn nfv",
    "quality of service", "packet switched", "tcp/ip",
    "osi model", "ip networking", "amf smf", "smf upf",
    "osi tcp/ip", 
    "digital communication", "mobile communication",
    
    "werkstudent position", "working student",
}


# Words that describe the job type or the ad itself, not a skill
JOB_TYPE_WORDS = {
    "werkstudent", "werkstudentin", "werkstudierende", "working", "student", "students",
    "internship", "intern", "praktikum", "praktikant", "praktikantin", "m/w/d", "w/m/d",
    "m/f/d", "f/m/d", "mwd", "wmd", "mfd", "fmd", "gmbh", "position", "stelle",
    "deutschkenntnisse", "englischkenntnisse",
}
# Common job-ad words that say nothing about skills
AD_FILLER = {
    "tasks", "task", "requirements", "requirement", "integrate", "integration", "automate",
    "automation", "test", "tests", "testing", "analyse", "analyze", "captures", "capture",
    "studies", "study", "knowledge", "experience", "experienced", "welcome", "plus", "skills",
    "skill", "ability", "abilities", "support", "supporting", "work", "working", "team",
    "teams", "setup", "based", "lab", "field", "fields", "areas", "area", "tools", "tool",
    "responsibilities", "profile", "offer", "benefits", "opportunity", "candidates",
    "english", "german", "deutsch", "englisch", "fluent", "good", "very", "strong",
    "aufgaben", "anforderungen", "profil", "kenntnisse", "erfahrung", "studium", "bereich",
}
STOP_WORDS = set(STOP_WORDS) | JOB_TYPE_WORDS | AD_FILLER
KNOWN_BIGRAMS = set(KNOWN_BIGRAMS) - {"werkstudent position", "working student"}


def _tokenize(text: str) -> list[str]:
    """Lowercase, normalize German umlauts, strip punctuation, split into words."""
    text = _normalize_de(text).lower()
    text = re.sub(r"[^a-z0-9\s\+\#\-\/]", " ", text)
    return [w.strip("-/") for w in text.split() if w.strip("-/")]


def _extract_keywords(text: str) -> Counter:
    """
    Extract meaningful keywords (unigrams + known bigrams) from text.
    Bigrams and their constituent words are BOTH counted so that e.g.
    "Python, C++" in the CV still registers "python" as a standalone keyword
    (fixing false-miss when the JD uses "python" and CV has "python c++").
    Returns a Counter of {keyword: frequency}.
    """
    tokens = _tokenize(text)
    kw: Counter = Counter()

    # Bigram pass
    for i in range(len(tokens) - 1):
        bigram = f"{tokens[i]} {tokens[i+1]}"
        if bigram in KNOWN_BIGRAMS:
            kw[bigram] += 1

    # Unigram pass — ALL tokens (bigram constituents still counted individually)
    for tok in tokens:
        if tok in STOP_WORDS or len(tok) < 3:
            continue
        # German technical term : count its English equivalents instead
        if tok in DE_EN_MAP:
            mapped = DE_EN_MAP[tok]
            if mapped in KNOWN_BIGRAMS:
                kw[mapped] += 1
            for w in mapped.split():
                if w not in STOP_WORDS:
                    kw[w] += 1
            continue
        # Hyphenated German compounds (e.g. "phy-signalverarbeitung") — map parts
        if "-" in tok:
            handled = False
            for part in tok.split("-"):
                if part in DE_EN_MAP:
                    for w in DE_EN_MAP[part].split():
                        if w not in STOP_WORDS:
                            kw[w] += 1
                    handled = True
                elif len(part) >= 3 and part not in STOP_WORDS:
                    kw[part] += 1
                    handled = True
            if handled:
                continue
        if re.search(r"[a-z0-9]", tok):
            kw[tok] += 1

    return kw



def score_match(jd_text: str, cv_text: str) -> dict:
    """
    Score how well cv_text covers the keywords in jd_text.

    Returns:
        {
          "score":    float  — 0–100 percentage
          "matched":  list[str]  — JD keywords found in CV
          "missing":  list[str]  — JD keywords NOT in CV (sorted by JD frequency)
          "summary":  str  — human-readable one-liner
          "detail":   str  — full breakdown string
        }
    """
    jd_kw  = _extract_keywords(jd_text)
    cv_kw  = _extract_keywords(cv_text)
    cv_set = set(cv_kw.keys())

    # Weight by JD frequency (more mentions = more important)
    total_weight = sum(jd_kw.values())
    matched_weight = 0
    matched = []
    missing = []

    for kw, freq in jd_kw.most_common():
        if kw in cv_set:
            matched_weight += freq
            matched.append(kw)
        else:
            missing.append((kw, freq))

    score = round((matched_weight / total_weight) * 100, 1) if total_weight else 0.0

    # Sort missing by JD frequency (most critical first)
    missing_sorted = [kw for kw, _ in sorted(missing, key=lambda x: -x[1])]

    # Build detail string
    lines = [
        f"  Match score : {score}%",
        f"  JD keywords : {len(jd_kw)} unique",
        f"  Matched     : {len(matched)}  :  {', '.join(matched[:15])}{'...' if len(matched)>15 else ''}",
        f"  Missing     : {len(missing_sorted)}  :  {', '.join(missing_sorted[:20])}{'...' if len(missing_sorted)>20 else ''}",
    ]
    detail = "\n".join(lines)
    summary = f"Fit {score}%: {len(matched)} of {len(jd_kw)} ad keywords found. Top missing: {', '.join(missing_sorted[:5])}"

    return {
        "score":   score,
        "matched": matched,
        "missing": missing_sorted,
        "summary": summary,
        "detail":  detail,
    }
