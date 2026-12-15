"""Step 6.4: compare texts by meaning (semantic similarity).

Main method: Sentence Transformers with the all-MiniLM-L6-v2 model.
  * The model turns a piece of text into an embedding: a list of 384 numbers that
    captures its meaning. Texts with similar meaning give vectors pointing the same way,
    so "built a REST service in Flask" is close to "backend API development" even though
    they share no keyword.
  * Two embeddings are compared with cosine similarity:
        cos(A, B) = (A . B) / (|A| x |B|)
    1 means same direction (very similar), 0 means unrelated. It ignores vector length,
    so a short and a long description compare fairly.
  * About the model: ~22 million parameters, about 90 MB to download the first time,
    runs on a normal CPU (no GPU needed). It needs the optional packages in
    requirements-ml.txt (sentence-transformers and a CPU build of PyTorch, ~800 MB installed).

Loading is LAZY and CACHED: nothing is loaded when the API starts; the first match
loads the model once and keeps it in memory. Embeddings of texts already seen are
cached too, so listing jobs again is fast.

Fallback: if the packages are not installed, the model cannot be downloaded (no
internet, blocked network), or SEMANTIC_BACKEND=lexical, a simple built-in method is
used instead: both texts become word-count vectors (with skill spellings normalised
through the taxonomy and common words removed) and are compared with the same cosine
formula. It only sees shared words, not meaning, so it is weaker, but it never fails.
Tests and CI use it, so they need no model download. The result always says which
method was used.
"""

import logging
import math
import re
import threading
from collections import Counter
from functools import lru_cache

from app.core.config import get_settings
from app.resume.skills import alias_table

log = logging.getLogger(__name__)

TRANSFORMER = "transformer"
LEXICAL = "lexical"

_model = None  # the loaded SentenceTransformer, once loaded
_model_failed = False  # True after a failed load, so we do not retry on every request
_lock = threading.Lock()


def _load_model():
    """Return the Sentence Transformers model, loading it on first use; None if unavailable."""
    global _model, _model_failed
    settings = get_settings()
    if settings.semantic_backend.lower() == LEXICAL or _model_failed:
        return None
    if _model is not None:
        return _model
    with _lock:  # two requests at once must not load the model twice
        if _model is None and not _model_failed:
            try:
                from sentence_transformers import SentenceTransformer  # optional dependency

                log.info("Loading sentence-embedding model %s (first use)", settings.semantic_model_name)
                _model = SentenceTransformer(settings.semantic_model_name, device="cpu")
            except Exception as error:  # ImportError, no network, corrupt download, ...
                log.warning("Semantic model unavailable (%s); using the word-overlap fallback", error)
                _model_failed = True
    return _model


def active_method() -> str:
    """'transformer' when the MiniLM model is in use, otherwise 'lexical'."""
    return TRANSFORMER if _load_model() is not None else LEXICAL


def method_label(method: str) -> str:
    if method == TRANSFORMER:
        return f"Sentence Transformers ({get_settings().semantic_model_name.split('/')[-1]}) with cosine similarity"
    return "Word-overlap fallback with cosine similarity (the embedding model is not available)"


def similarity(a: str, b: str) -> float:
    """Cosine similarity of two texts, from 0 (unrelated) to 1 (same meaning)."""
    if not a.strip() or not b.strip():
        return 0.0
    if _load_model() is not None:
        value = cosine(_embed(a), _embed(b))
    else:
        value = cosine_counts(_word_counts(a), _word_counts(b))
    return max(0.0, min(1.0, value))


def cosine(a: tuple[float, ...], b: tuple[float, ...]) -> float:
    """cos(A, B) = (A . B) / (|A| x |B|) for two dense vectors."""
    dot = sum(x * y for x, y in zip(a, b))
    norm = math.sqrt(sum(x * x for x in a)) * math.sqrt(sum(y * y for y in b))
    return dot / norm if norm else 0.0


def cosine_counts(a: Counter, b: Counter) -> float:
    """The same formula for sparse word-count vectors (only shared words add to A . B)."""
    dot = sum(count * b[word] for word, count in a.items() if word in b)
    norm = math.sqrt(sum(c * c for c in a.values())) * math.sqrt(sum(c * c for c in b.values()))
    return dot / norm if norm else 0.0


@lru_cache(maxsize=4096)
def _embed(text: str) -> tuple[float, ...]:
    """The MiniLM embedding of one text (cached; tuples so the cache cannot be changed by mistake)."""
    vector = _model.encode(text, normalize_embeddings=True, show_progress_bar=False)
    return tuple(float(x) for x in vector)


# --- Word-overlap fallback ----------------------------------------------------

_STOPWORDS = set(
    """a an and are as at be by for from has have in into is it its of on or our that the this to
    using use used we will with you your able also can etc via per over within who what which
    work working worked role team strong good knowledge experience skills skill job candidate""".split()
)
_WORD = re.compile(r"[a-z0-9+#.]+")


@lru_cache(maxsize=4096)
def _word_counts(text: str) -> Counter:
    """Count meaningful words. Skill spellings are mapped to one name so 'ReactJS' meets 'React'."""
    table = alias_table()
    words = [w.strip(".") for w in _WORD.findall(text.lower())]
    words = [w for w in words if w and w not in _STOPWORDS]
    counts: Counter = Counter()
    for i, word in enumerate(words):
        pair = f"{word} {words[i + 1]}" if i + 1 < len(words) else None
        if pair and pair in table:  # two-word skills such as "machine learning"
            counts[table[pair].lower()] += 1
        counts[table.get(word, word).lower() if word in table else _stem(word)] += 1
    return counts


def _stem(word: str) -> str:
    """Very small stemmer so 'services' meets 'service' and 'developed' meets 'develop'."""
    for suffix in ("ing", "ed", "es", "s"):
        if word.endswith(suffix) and len(word) - len(suffix) >= 4:
            return word[: -len(suffix)]
    return word


def reset_model_cache() -> None:
    """Forget the loaded model and cached embeddings (used by tests and after changing settings)."""
    global _model, _model_failed
    with _lock:
        _model = None
        _model_failed = False
    _embed.cache_clear()
