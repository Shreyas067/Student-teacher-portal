import spacy
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity

# Load spaCy model (download 'en_core_web_sm' if not present)
nlp = spacy.blank('en')

def preprocess_text(text):
    # Basic cleaning and tokenization
    doc = nlp(text.lower())
    tokens = [token.lemma_ for token in doc if not token.is_stop and not token.is_punct]
    return ' '.join(tokens)

def evaluate_answer(student_answer, model_answer):
    # Preprocess both answers
    student_processed = preprocess_text(student_answer)
    model_processed = preprocess_text(model_answer)
    # TF-IDF vectorization
    vectorizer = TfidfVectorizer().fit([student_processed, model_processed])
    tfidf_matrix = vectorizer.transform([student_processed, model_processed])
    # Cosine similarity as a simple score
    score = cosine_similarity(tfidf_matrix[0:1], tfidf_matrix[1:2])[0][0]
    return score
