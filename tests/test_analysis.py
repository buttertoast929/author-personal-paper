from __future__ import annotations

import json
import math
import tempfile
import unittest
from pathlib import Path
from statistics import NormalDist

from author_persona import AnalysisError, CorpusError, analyze_corpus, load_corpus
from author_persona.rubrics import DIMENSION_KEYS, DIMENSIONS
from author_persona.validation import validate_corpus

from tests import analyze_en, analyze_zh, make_en_corpus, make_zh_corpus, write_text


class ValidationTests(unittest.TestCase):
    def test_demo_style_corpus_validates(self):
        with tempfile.TemporaryDirectory() as temp:
            report = validate_corpus(load_corpus(make_zh_corpus(Path(temp) / "c")), segment_size=80)
            self.assertTrue(report.ok)
            self.assertEqual(report.language, "zh")
            self.assertEqual(len(report.authors), 3)
            self.assertGreaterEqual(report.total_segments, 6)
            self.assertGreater(report.total_tokens, 1000)
            self.assertTrue(any("below the recommended" in warning for warning in report.warnings))
            for author in report.authors:
                self.assertGreaterEqual(author.tokens, 300)
                self.assertGreaterEqual(author.segments, 2)

    def test_single_author_is_invalid(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "corpus"
            write_text(root / "Solo" / "long.txt", ("This is a sentence with several words. " * 80))
            report = validate_corpus(load_corpus(root), segment_size=80)
            self.assertFalse(report.ok)
            self.assertTrue(any("at least 2 authors" in error for error in report.errors))

    def test_short_author_is_invalid(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "corpus"
            write_text(root / "One" / "a.txt", ("This is a sentence with several words. " * 8))
            write_text(root / "Two" / "b.txt", ("Another sentence with several more words. " * 8))
            report = validate_corpus(load_corpus(root), segment_size=80)
            self.assertFalse(report.ok)
            self.assertTrue(any("at least 300" in error for error in report.errors))

    def test_mixed_language_corpus_is_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "corpus"
            write_text(root / "Chinese" / "a.txt", "这是中文。" * 100)
            write_text(root / "English" / "b.txt", "This is English. " * 100)
            corpus = load_corpus(root)
            with self.assertRaises(CorpusError):
                validate_corpus(corpus, segment_size=80)
            report = validate_corpus(corpus, language_override="en", segment_size=80)
            self.assertEqual(report.language, "en")

    def test_english_corpus_warns_about_two_authors(self):
        with tempfile.TemporaryDirectory() as temp:
            report = validate_corpus(load_corpus(make_en_corpus(Path(temp) / "c")), segment_size=80)
            self.assertTrue(report.ok)
            self.assertEqual(report.language, "en")
            self.assertTrue(any("only two authors" in warning for warning in report.warnings))


class AnalysisTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._temp = tempfile.TemporaryDirectory()
        cls.result = analyze_zh(Path(cls._temp.name) / "zh")
        cls.en_result = analyze_en(Path(cls._temp.name) / "en")

    @classmethod
    def tearDownClass(cls):
        cls._temp.cleanup()

    def test_shape_and_basic_counts(self):
        result = self.result
        self.assertEqual(result.total_authors, 3)
        self.assertEqual(len(result.authors), 3)
        self.assertEqual(result.total_works, 6)
        self.assertEqual(len(result.dimension_scores), 3 * len(DIMENSIONS))
        self.assertEqual(result.total_tokens, sum(author.tokens for author in result.authors))
        self.assertEqual(result.total_segments, sum(author.segments for author in result.authors))
        for author in result.authors:
            self.assertEqual(set(author.features), set(author.feature_z))
            self.assertEqual(author.tokens, sum(work.tokens for work in author.works))

    def test_scores_and_confidence_intervals(self):
        result = self.result
        for score in result.dimension_scores:
            self.assertGreaterEqual(score.score, 0.0)
            self.assertLessEqual(score.score, 100.0)
            self.assertGreaterEqual(score.ci_low, 0.0)
            self.assertLessEqual(score.ci_high, 100.0)
            self.assertLessEqual(score.ci_low, score.ci_high)
            self.assertAlmostEqual(score.score, 100.0 * NormalDist().cdf(score.z), places=9)
            self.assertAlmostEqual(sum(score.contributions.values()), score.z, places=9)
            self.assertGreaterEqual(score.top1_frequency, 0.0)
            self.assertLessEqual(score.top1_frequency, 1.0)

    def test_rank_structure_and_top1_frequencies(self):
        result = self.result
        for dimension in DIMENSIONS:
            scores = result.scores_for_dimension(dimension.key)
            self.assertEqual(sorted(score.rank for score in scores), list(range(1, len(scores) + 1)))
            self.assertAlmostEqual(sum(score.top1_frequency for score in scores), 1.0, places=9)

    def test_feature_zscores_are_centered(self):
        for author_group in (self.result, self.en_result):
            for key in author_group.authors[0].feature_z:
                values = [author.feature_z[key] for author in author_group.authors]
                self.assertAlmostEqual(sum(values) / len(values), 0.0, places=8)

    def test_determinism_with_same_seed(self):
        with tempfile.TemporaryDirectory() as temp:
            again = analyze_zh(Path(temp) / "again")
        self.assertEqual(
            [(s.author_id, s.dimension_key, s.score, s.ci_low, s.ci_high, s.rank, s.top1_frequency) for s in self.result.dimension_scores],
            [(s.author_id, s.dimension_key, s.score, s.ci_low, s.ci_high, s.rank, s.top1_frequency) for s in again.dimension_scores],
        )
        self.assertEqual(self.result.permanova.pseudo_f, again.permanova.pseudo_f)
        self.assertEqual(self.result.permanova.p_value, again.permanova.p_value)

    def test_ngrams_and_distances(self):
        result = self.result
        self.assertTrue(result.distinctive_ngrams)
        by_author = {finding.author_id for finding in result.distinctive_ngrams}
        self.assertEqual(by_author, {author.author_id for author in result.authors})
        distances = result.distances.feature_distance
        for i, row in enumerate(distances):
            self.assertEqual(row[i], 0.0)
            for j, value in enumerate(row):
                self.assertEqual(value, distances[j][i])
                self.assertGreaterEqual(value, 0.0)
        self.assertTrue(all(value > 0 for i, row in enumerate(distances) for j, value in enumerate(row) if i != j))

    def test_permanova_shape(self):
        perm = self.result.permanova
        self.assertGreaterEqual(perm.r2, 0.0)
        self.assertLessEqual(perm.r2, 1.0)
        self.assertGreaterEqual(perm.p_value, 0.0)
        self.assertLessEqual(perm.p_value, 1.0)
        self.assertEqual(perm.n_groups, 3)
        self.assertEqual(perm.n_segments, self.result.total_segments)

    def test_serialisation_is_strict_json(self):
        payload = self.result.to_dict()
        text = json.dumps(payload, ensure_ascii=False, allow_nan=False)
        self.assertIn("dimension_scores", text)
        self.assertIn("permanova", text)
        self.assertEqual(payload["corpus"]["total_tokens"], self.result.total_tokens)

    def test_english_corpus_analysis(self):
        result = self.en_result
        self.assertEqual(result.language, "en")
        self.assertEqual(len(result.authors), 2)
        self.assertEqual(len(result.dimension_scores), 10)
        two_author_warnings = [w for w in result.warnings if "only two authors" in w]
        self.assertEqual(len(two_author_warnings), 1)
        self.assertTrue(all(score.ci_low <= score.ci_high for score in result.dimension_scores))

    def test_analysis_parameter_validation(self):
        with tempfile.TemporaryDirectory() as temp:
            corpus = load_corpus(make_zh_corpus(Path(temp) / "c"))
            with self.assertRaises(ValueError):
                analyze_corpus(corpus, segment_size=80, bootstrap_replicates=1)
            with self.assertRaises(ValueError):
                analyze_corpus(corpus, segment_size=80, permutations=0)

    def test_corpus_below_minimum_raises(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "corpus"
            write_text(root / "One" / "a.txt", "Short text.")
            write_text(root / "Two" / "b.txt", "Short text.")
            with self.assertRaises(AnalysisError):
                analyze_corpus(load_corpus(root), segment_size=80)


if __name__ == "__main__":
    unittest.main()
