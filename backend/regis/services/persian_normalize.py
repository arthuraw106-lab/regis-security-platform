"""Persian text normalization for search and deduplication.

Provides consistent Persian/Arabic text normalization including:
- Character normalization (Arabic-Indic digits, yeh/kaf variants, etc.)
- Diacritic removal
- Half-space handling (ZWNJ)
- Punctuation normalization
- Stemming (lightweight, for search matching)
"""

from __future__ import annotations

import re
import unicodedata
from functools import lru_cache
from typing import Final

# Character mapping for Persian/Arabic normalization
CHAR_MAP: Final[dict[str, str]] = {
    # Arabic-Indic digits to ASCII
    "۰": "0", "۱": "1", "۲": "2", "۳": "3", "۴": "4",
    "۵": "5", "۶": "6", "۷": "7", "۸": "8", "۹": "9",
    # Extended Arabic-Indic
    "٠": "0", "١": "1", "٢": "2", "٣": "3", "٤": "4",
    "٥": "5", "٦": "6", "٧": "7", "٨": "8", "٩": "9",
    # Yeh variants -> Persian yeh
    "ي": "ی", "ى": "ی", "ۍ": "ی", "ۀ": "ه", "ە": "ه",
    # Kaf variants -> Persian kaf
    "ك": "ک", "ک": "ک", "ڪ": "ک",
    # Heh variants
    "ة": "ه", "ه": "ه",
    # Alef variants
    "أ": "ا", "إ": "ا", "آ": "ا", "ا": "ا", "ٱ": "ا",
    # Waw variants
    "ؤ": "و", "و": "و",
    # Teh marbuta
    "ة": "ه",
    # Half-space (ZWNJ) normalization
    "\u200c": " ",  # Zero-width non-joiner -> space
    # Other common normalizations
    "ﯼ": "ی", "ﯽ": "ی", "ﯾ": "ی",
    "ﮎ": "ک", "ﮏ": "ک", "ﮐ": "ک", "ﮑ": "ک",
    "ﮒ": "گ", "ﮓ": "گ", "ﮔ": "گ", "ﮕ": "گ",
}

# Diacritics to remove (tashkeel/harakat)
DIACRITICS_PATTERN = re.compile(
    r"[\u064B-\u065F\u0670\u06D6-\u06DC\u06DF-\u06E8\u06EA-\u06ED]"
)

# Multiple spaces to single space
MULTI_SPACE_PATTERN = re.compile(r"\s+")

# Punctuation normalization
PUNCT_MAP: Final[dict[str, str]] = {
    "،": ",",   # Arabic comma
    "؛": ";",   # Arabic semicolon
    "؟": "?",   # Arabic question mark
    "٪": "%",   # Arabic percent
    "٫": ".",   # Arabic decimal separator
    "٬": ",",   # Arabic thousands separator
    "﴾": "(",   # Ornate left parenthesis
    "﴿": ")",   # Ornate right parenthesis
    "ـ": "",    # Tatweel/kashida (remove)
    "«": '"',   # Left guillemet
    "»": '"',   # Right guillemet
    "…": "...", # Ellipsis
}


def normalize_char(char: str) -> str:
    """Normalize a single Persian/Arabic character."""
    return CHAR_MAP.get(char, char)


def remove_diacritics(text: str) -> str:
    """Remove Arabic/Persian diacritics (tashkeel)."""
    return DIACRITICS_PATTERN.sub("", text)


def normalize_punctuation(text: str) -> str:
    """Normalize Arabic/Persian punctuation to ASCII equivalents."""
    for ar, en in PUNCT_MAP.items():
        text = text.replace(ar, en)
    return text


def normalize_whitespace(text: str) -> str:
    """Normalize whitespace (including ZWNJ) to single spaces."""
    # Replace ZWNJ with space first
    text = text.replace("\u200c", " ")
    # Normalize all whitespace
    return MULTI_SPACE_PATTERN.sub(" ", text).strip()


def compose_normalized(text: str) -> str:
    """Apply NFC normalization after character mapping."""
    # Map characters first
    mapped = "".join(normalize_char(c) for c in text)
    # NFC compose
    return unicodedata.normalize("NFC", mapped)


def decompose_normalized(text: str) -> str:
    """Apply NFD decomposition after character mapping."""
    mapped = "".join(normalize_char(c) for c in text)
    return unicodedata.normalize("NFD", mapped)


def normalize_persian(text: str, *, remove_tashkeel: bool = True, lowercase: bool = True) -> str:
    """
    Full Persian/Arabic text normalization for search indexing.

    Args:
        text: Input text
        remove_tashkeel: Remove diacritics (default True)
        lowercase: Convert to lowercase (default True)

    Returns:
        Normalized text suitable for search/indexing
    """
    if not text:
        return ""

    # 1. Character mapping (yeh/kaf/heh/alef variants)
    text = compose_normalized(text)

    # 2. Remove diacritics
    if remove_tashkeel:
        text = remove_diacritics(text)

    # 3. Normalize punctuation
    text = normalize_punctuation(text)

    # 4. Normalize whitespace (including ZWNJ)
    text = normalize_whitespace(text)

    # 5. Lowercase (for case-insensitive search)
    if lowercase:
        text = text.lower()

    return text


def normalize_for_search(text: str) -> str:
    """
    Normalize text for search matching (trigram/tsvector).

    This is the canonical normalization used for `text_normalized` column.
    """
    return normalize_persian(text, remove_tashkeel=True, lowercase=True)


# Lightweight Persian stemmer for search (suffix removal)
# Based on common Persian morphological suffixes
PERSIAN_SUFFIXES: Final[list[str]] = [
    # Plural suffixes
    "های", "ان", "ین", "ها",
    # Possessive suffixes
    "م", "ت", "ش", "مان", "تان", "شان",
    # Comparative/superlative
    "تر", "ترین",
    # Adverbial
    "انه", "انه‌ای",
    # Infinitival
    "ن", "دن",
    # Verbal endings (past)
    "م", "ی", "یم", "ید", "ند",  # handled by context
    # Agent nouns
    "نده", "نده‌ها", "گر", "گرها", "کار", "کاران",
    # Abstract nouns
    "گی", "گی‌ها", "ی", "ی‌ها", "اری", "اری‌ها",
    # Diminutive
    "ک", "که", "کوچک",
]

# Sort by length descending for greedy matching
PERSIAN_SUFFIXES.sort(key=len, reverse=True)


def stem_persian(word: str) -> str:
    """
    Lightweight Persian stemming for search.

    Removes common suffixes to improve recall.
    Not a full morphological analyzer - for search matching only.
    """
    if not word or len(word) <= 2:
        return word

    normalized = normalize_for_search(word)

    for suffix in PERSIAN_SUFFIXES:
        if normalized.endswith(suffix) and len(normalized) > len(suffix) + 1:
            return normalized[: -len(suffix)].rstrip()

    return normalized


def stem_persian_tokens(tokens: list[str]) -> list[str]:
    """Stem a list of Persian tokens."""
    return [stem_persian(t) for t in tokens if t]


@lru_cache(maxsize=10000)
def cached_normalize(text: str) -> str:
    """Cached normalization for repeated queries."""
    return normalize_for_search(text)


@lru_cache(maxsize=10000)
def cached_stem(word: str) -> str:
    """Cached stemming for repeated words."""
    return stem_persian(word)


# Tokenization for Persian/English mixed text
# Excludes punctuation and diacritics
TOKEN_PATTERN = re.compile(r"[^\s\u060c\u061b\u061f\u066a-\u066d\u06d4\u06de\u06e9\u06fd\u06fe\W]+", re.UNICODE)


def tokenize(text: str) -> list[str]:
    """Extract word tokens from mixed Persian/English text."""
    # Normalize first to remove diacritics, then tokenize
    normalized = normalize_persian(text, remove_tashkeel=True, lowercase=False)
    return TOKEN_PATTERN.findall(normalized)


def tokenize_and_normalize(text: str) -> list[str]:
    """Tokenize and normalize each token."""
    return [normalize_for_search(t) for t in tokenize(text)]


def tokenize_stem_normalize(text: str) -> list[str]:
    """Tokenize, normalize, and stem."""
    return [stem_persian(t) for t in tokenize_and_normalize(text)]


# Similarity helpers for duplicate detection
def jaccard_similarity(set1: set[str], set2: set[str]) -> float:
    """Jaccard similarity between two token sets."""
    if not set1 and not set2:
        return 1.0
    if not set1 or not set2:
        return 0.0
    intersection = len(set1 & set2)
    union = len(set1 | set2)
    return intersection / union if union > 0 else 0.0


def token_set_similarity(text1: str, text2: str, *, stem: bool = False) -> float:
    """
    Token-set similarity for duplicate detection.

    Args:
        text1: First text
        text2: Second text
        stem: Apply stemming before comparison

    Returns:
        Similarity score 0.0-1.0
    """
    if stem:
        tokens1 = set(tokenize_stem_normalize(text1))
        tokens2 = set(tokenize_stem_normalize(text2))
    else:
        tokens1 = set(tokenize_and_normalize(text1))
        tokens2 = set(tokenize_and_normalize(text2))

    return jaccard_similarity(tokens1, tokens2)


def is_potential_duplicate(
    text1: str,
    text2: str,
    threshold: float = 0.85,
    *,
    stem: bool = True,
) -> tuple[bool, float]:
    """
    Check if two texts are potential duplicates.

    Args:
        text1: First text
        text2: Second text
        threshold: Similarity threshold (0.0-1.0)
        stem: Use stemming for comparison

    Returns:
        (is_duplicate, similarity_score)
    """
    score = token_set_similarity(text1, text2, stem=stem)
    return score >= threshold, score


# Export all public functions
__all__ = [
    "normalize_char",
    "remove_diacritics",
    "normalize_punctuation",
    "normalize_whitespace",
    "compose_normalized",
    "decompose_normalized",
    "normalize_persian",
    "normalize_for_search",
    "stem_persian",
    "stem_persian_tokens",
    "cached_normalize",
    "cached_stem",
    "tokenize",
    "tokenize_and_normalize",
    "tokenize_stem_normalize",
    "jaccard_similarity",
    "token_set_similarity",
    "is_potential_duplicate",
    "PERSIAN_SUFFIXES",
    "CHAR_MAP",
    "DIACRITICS_PATTERN",
    "MULTI_SPACE_PATTERN",
    "PUNCT_MAP",
]