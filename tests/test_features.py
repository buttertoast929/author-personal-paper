from __future__ import annotations

import math
import unittest

from author_persona.features import (
    FEATURE_BY_KEY,
    FEATURE_KEYS,
    FEATURE_SPECS,
    extract_segment_features,
    lexicon_counts,
)
from author_persona.lexicons import validate_lexicons


class LexiconTests(unittest.TestCase):
    def test_lexicons_are_valid(self):
        validate_lexicons()

    def test_chinese_longest_match_and_stop_terms(self):
        counts = lexicon_counts("我们爱花。不过没有月亮。", "zh")
        self.assertEqual(counts["pronoun_we"], 1)
        self.assertEqual(counts["pronoun_i"], 0)  # the 我 in 我们 must not count
        self.assertEqual(counts["positive_emotion"], 1)
        self.assertEqual(counts["negation"], 1)  # 不过 is stopped; 没有 counts
        self.assertEqual(counts["sensory"], 2)  # 花 and 月

    def test_english_word_boundaries(self):
        counts = lexicon_counts("I love my family. We are happy!", "en")
        self.assertEqual(counts["pronoun_i"], 2)  # I, my
        self.assertEqual(counts["pronoun_we"], 1)
        self.assertEqual(counts["positive_emotion"], 2)  # love, happy
        self.assertEqual(counts["social"], 1)  # family

    def test_pronoun_we_does_not_leak_into_i(self):
        counts = lexicon_counts("We and I met them.", "en")
        self.assertEqual(counts["pronoun_we"], 1)
        self.assertEqual(counts["pronoun_i"], 1)
        self.assertEqual(counts["pronoun_third"], 1)


class FeatureTests(unittest.TestCase):
    def test_feature_specs_cover_documented_keys(self):
        self.assertEqual(len(FEATURE_SPECS), 28)
        self.assertEqual(len(FEATURE_KEYS), 28)
        self.assertEqual(set(FEATURE_KEYS), set(FEATURE_BY_KEY))
        self.assertEqual(len(set(FEATURE_KEYS)), len(FEATURE_KEYS))

    def test_chinese_feature_values(self):
        result = extract_segment_features("我们爱花。我们看月亮！", "zh")
        self.assertEqual(result.tokens, 9)
        self.assertEqual(result.sentences, 2)
        self.assertEqual(set(result.features), set(FEATURE_KEYS))
        self.assertAlmostEqual(result.features["sentence_len_mean"], 4.5)
        self.assertAlmostEqual(result.features["pronoun_we"], 2 / 9 * 1000)
        self.assertAlmostEqual(result.features["pronoun_i"], 0.0)
        self.assertAlmostEqual(result.features["positive_emotion"], 1 / 9 * 1000)
        self.assertAlmostEqual(result.features["exclamation_rate"], 1 / 9 * 1000)
        self.assertAlmostEqual(result.features["ttr"], 7 / 9)
        for value in result.features.values():
            self.assertTrue(math.isfinite(value))
            self.assertGreaterEqual(value, 0.0)

    def test_english_feature_values(self):
        result = extract_segment_features("I love my family. We are happy! Is it enough?", "en")
        self.assertEqual(result.tokens, 10)
        self.assertEqual(result.sentences, 3)
        self.assertAlmostEqual(result.features["pronoun_i"], 2 / 10 * 1000)
        self.assertAlmostEqual(result.features["pronoun_we"], 1 / 10 * 1000)
        self.assertAlmostEqual(result.features["question_rate"], 1 / 10 * 1000)
        self.assertAlmostEqual(result.features["exclamation_rate"], 1 / 10 * 1000)
        self.assertGreater(result.features["mattr"], 0.0)
        self.assertLessEqual(result.features["mattr"], 1.0)
        self.assertGreaterEqual(result.features["yule_k"], 0.0)

    def test_single_sentence_has_zero_cv(self):
        result = extract_segment_features("This is one sentence.", "en")
        self.assertEqual(result.sentences, 1)
        self.assertEqual(result.features["sentence_len_cv"], 0.0)


if __name__ == "__main__":
    unittest.main()
