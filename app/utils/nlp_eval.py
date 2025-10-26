import spacy
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
import difflib

# Try richer model first for better vectors
for _model in ['en_core_web_md', 'en_core_web_sm']:
    try:
        nlp = spacy.load(_model)
        break
    except Exception:
        nlp = None
if nlp is None:
    nlp = spacy.blank('en')


def preprocess_text(text):
    # Basic cleaning and tokenization
    doc = nlp(text.lower())
    tokens = [token.lemma_ for token in doc if not token.is_stop and not token.is_punct]
    return ' '.join(tokens)


def _normalize(text: str) -> str:
    import re
    t = (text or '').lower()
    t = re.sub(r'[^a-z0-9\s=+\-*/]', ' ', t)  # remove punctuation, keep math symbols
    t = re.sub(r'\s+', ' ', t).strip()
    return t


def _strip_alnum(text: str) -> str:
    import re
    return re.sub(r'[^a-z0-9=+\-*/]', '', (text or '').lower())


def evaluate_answer(student_text: str, model_text: str) -> float:
    """
    Lenient similarity:
    - Case/whitespace insensitive
    - Accepts paraphrases via lemma overlap, fuzzy ratio
    - Accepts numeric / equation matches
    Returns score in [0,1]
    """
    import re, difflib
    if not student_text or not model_text:
        return 0.0
    raw_student = student_text.strip().lower()
    raw_model = model_text.strip().lower()
    # Quick full credit checks
    if raw_student == raw_model:
        return 1.0
    # Basic normalization (remove punctuation except math symbols)
    def norm(t):
        t = re.sub(r'[^a-z0-9=+\-*/\s]', ' ', t.lower())
        t = re.sub(r'\s+', ' ', t).strip()
        return t
    ns = norm(raw_student)
    nm = norm(raw_model)
    if nm in ns or ns in nm:
        return 1.0
    # Alphanumeric stripped containment
    def strip_alnum(t):
        return re.sub(r'[^a-z0-9=+\-*/]', '', t.lower())
    sas = strip_alnum(raw_student)
    sam = strip_alnum(raw_model)
    if sam in sas or sas in sam:
        return 1.0
    # Tokenization & lemma set (robust to paraphrase)
    doc_s = nlp(ns)
    doc_m = nlp(nm)
    lem_s = {tok.lemma_ for tok in doc_s if tok.is_alpha}
    lem_m = {tok.lemma_ for tok in doc_m if tok.is_alpha}
    if lem_m and lem_m.issubset(lem_s):
        return 1.0
    # Jaccard lemma overlap
    if lem_s and lem_m:
        jaccard = len(lem_s & lem_m) / len(lem_s | lem_m)
    else:
        jaccard = 0.0
    # Fuzzy ratio
    fuzzy = difflib.SequenceMatcher(None, ns, nm).ratio()
    # TF-IDF cosine (short texts can produce zeros, guard)
    try:
        vect = TfidfVectorizer()
        tfidf = vect.fit_transform([ns, nm])
        cos = float(cosine_similarity(tfidf[0], tfidf[1])[0][0])
    except Exception:
        cos = fuzzy  # fallback
    # Length coverage (student contains most of model terms)
    student_len = len(ns.split())
    model_len = len(nm.split())
    length_cov = min(student_len / model_len, 1.0) if model_len else 0.0
    # Combine signals (weights emphasize fuzzy + lemma overlap)
    score = (
        0.30 * fuzzy +
        0.25 * cos +
        0.25 * jaccard +
        0.20 * length_cov
    )
    # Boost if strong agreement among signals
    strong_signals = sum(v >= 0.85 for v in [fuzzy, cos, jaccard])
    if strong_signals >= 2:
        score = min(1.0, score + 0.15)
    return round(min(max(score, 0.0), 1.0), 3)
