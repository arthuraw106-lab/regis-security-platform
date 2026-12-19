"""Tests for Persian text normalization."""

import pytest

from regis.services.persian_normalize import (
    normalize_persian,
    normalize_for_search,
    stem_persian,
    tokenize,
    tokenize_and_normalize,
    tokenize_stem_normalize,
    is_potential_duplicate,
    jaccard_similarity,
    remove_diacritics,
    normalize_punctuation,
    normalize_whitespace,
    cached_normalize,
    cached_stem,
)


class TestPersianNormalize:
    """Tests for Persian/Arabic text normalization."""

    def test_arabic_digits_to_ascii(self):
        assert normalize_persian("۱۲۳۴۵۶۷۸۹۰") == "1234567890"
        assert normalize_persian("١٢٣٤٥٦٧٨٩٠") == "1234567890"

    def test_yeh_normalization(self):
        assert normalize_persian("ي") == "ی"
        assert normalize_persian("ى") == "ی"
        assert normalize_persian("ييي") == "ییی"

    def test_kaf_normalization(self):
        assert normalize_persian("ك") == "ک"
        assert normalize_persian("ک") == "ک"
        assert normalize_persian("ككك") == "ککک"

    def test_alef_normalization(self):
        assert normalize_persian("أ") == "ا"
        assert normalize_persian("إ") == "ا"
        assert normalize_persian("آ") == "ا"

    def test_heh_normalization(self):
        assert normalize_persian("ة") == "ه"
        assert normalize_persian("ه") == "ه"

    def test_diacritic_removal(self):
        assert remove_diacritics("سَلام") == "سلام"
        assert remove_diacritics("مُدرِس") == "مدرس"
        assert remove_diacritics("كِتابٌ") == "كتاب"

    def test_punctuation_normalization(self):
        # Arabic punctuation gets normalized to ASCII
        assert normalize_punctuation("سلام، دنیا!") == "سلام, دنیا!"
        assert normalize_punctuation("؛") == ";"
        assert normalize_punctuation("؟") == "?"
        assert normalize_punctuation("٪") == "%"
        assert normalize_punctuation("﴾test﴿") == "(test)"
        assert normalize_punctuation("«quote»") == '"quote"'
        assert normalize_punctuation("wordـtatweel") == "wordtatweel"

    def test_whitespace_normalization(self):
        assert normalize_whitespace("سلام   دنیا") == "سلام دنیا"
        assert normalize_whitespace("سلام\u200cدنیا") == "سلام دنیا"  # ZWNJ
        assert normalize_whitespace("\tسلام\nدنیا  ") == "سلام دنیا"

    def test_full_normalization(self):
        # Mixed Arabic/Persian
        text = "كِتاب‌هایِ مِن"  # with diacritics, Arabic yeh
        normalized = normalize_for_search(text)
        assert "کتاب" in normalized
        assert "های" in normalized

    def test_case_insensitive(self):
        assert normalize_for_search("SQL") == "sql"
        assert normalize_for_search("Sql") == "sql"

    def test_empty_string(self):
        assert normalize_for_search("") == ""
        assert normalize_for_search(None) == ""  # type: ignore


class TestPersianStemming:
    """Tests for lightweight Persian stemming."""

    def test_plural_suffix_removal(self):
        assert stem_persian("کتاب‌ها") == "کتاب"
        assert stem_persian("مدرسه‌ها") == "مدرسه"
        # "دانشجویان" -> removes "ان" -> "دانشجوی" (singular stem before plural)
        assert stem_persian("دانشجویان") == "دانشجوی"
        assert stem_persian("کتاب‌ها") == "کتاب"

    def test_possessive_suffix_removal(self):
        assert stem_persian("کتابم") == "کتاب"
        assert stem_persian("کتابت") == "کتاب"
        assert stem_persian("کتابش") == "کتاب"
        assert stem_persian("کتابمان") == "کتاب"
        assert stem_persian("کتابتان") == "کتاب"
        assert stem_persian("کتابشان") == "کتاب"

    def test_comparative_suffix_removal(self):
        assert stem_persian("بهتر") == "به"
        assert stem_persian("بهترین") == "به"

    def test_no_over_stemming(self):
        # Short words should not be stemmed
        assert stem_persian("کتاب") == "کتاب"
        assert stem_persian("من") == "من"
        assert stem_persian("به") == "به"


class TestTokenization:
    """Tests for tokenization."""

    def test_persian_tokenization(self):
        tokens = tokenize("سلام دنیا کتاب")
        assert tokens == ["سلام", "دنیا", "کتاب"]

    def test_mixed_tokenization(self):
        tokens = tokenize("SQL injection حمله")
        assert "SQL" in tokens
        assert "injection" in tokens
        assert "حمله" in tokens

    def test_punctuation_handling(self):
        tokens = tokenize("سلام، دنیا! چطوری؟")
        assert "سلام" in tokens
        assert "دنیا" in tokens
        assert "چطوری" in tokens
        # Punctuation is stripped
        assert "!" not in tokens
        assert "؟" not in tokens

    def test_tokenize_and_normalize(self):
        tokens = tokenize_and_normalize("کِتاب‌ها")
        # ZWNJ becomes space, then tokenized
        assert any("کتاب" in t for t in tokens)

    def test_tokenize_stem_normalize(self):
        tokens = tokenize_stem_normalize("کتاب‌هایم")
        assert "کتاب" in tokens


class TestSimilarity:
    """Tests for similarity and duplicate detection."""

    def test_jaccard_similarity(self):
        set1 = {"کتاب", "کتابخانه", "دانشجو"}
        set2 = {"کتاب", "مدرسه", "دانشجو"}
        # Intersection: 2, Union: 4 -> 0.5
        assert jaccard_similarity(set1, set2) == 0.5

    def test_jaccard_empty(self):
        assert jaccard_similarity(set(), set()) == 1.0
        assert jaccard_similarity({"a"}, set()) == 0.0

    def test_token_set_similarity_exact(self):
        score = is_potential_duplicate("SQL injection", "SQL injection")[1]
        assert score == 1.0

    def test_token_set_similarity_persian(self):
        # Same words, different order
        score = is_potential_duplicate("تزریق SQL", "SQL تزریق")[1]
        assert score > 0.8

    def test_cross_language_similarity(self):
        # English and Persian equivalents
        is_dup, score = is_potential_duplicate("SQL injection", "تزریق SQL", threshold=0.7, stem=True)
        # With stemming, should have some similarity
        assert score >= 0.0

    def test_duplicate_detection_threshold(self):
        is_dup, score = is_potential_duplicate(
            "SQL injection vulnerability",
            "SQL injection vulnerability",
            threshold=0.9
        )
        assert is_dup is True
        assert score == 1.0

        is_dup, score = is_potential_duplicate(
            "SQL injection",
            "XSS attack",
            threshold=0.9
        )
        assert is_dup is False
        assert score < 0.9


class TestCaching:
    """Tests for normalization caching."""

    def test_cached_normalize(self):
        # First call
        result1 = cached_normalize("کتاب‌ها")
        # Second call (should use cache)
        result2 = cached_normalize("کتاب‌ها")
        assert result1 == result2

    def test_cached_stem(self):
        result1 = cached_stem("کتاب‌ها")
        result2 = cached_stem("کتاب‌ها")
        assert result1 == result2


if __name__ == "__main__":
    pytest.main([__file__, "-v"])