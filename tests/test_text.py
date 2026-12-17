from __future__ import annotations

import unittest

from author_persona.text import (
    count_tokens,
    detect_language,
    guess_language,
    prepare_for_analysis,
    split_segments,
    split_sentences,
    strip_markdown,
    tokenize,
)


class LanguageDetectionTests(unittest.TestCase):
    def test_chinese_and_english(self):
        self.assertEqual(detect_language("这是一个中文句子。"), "zh")
        self.assertEqual(detect_language("This is an English sentence."), "en")

    def test_unknown_text(self):
        self.assertEqual(guess_language("12345 !!!").language, "und")

    def test_mixed_text_leans_to_majority(self):
        self.assertEqual(detect_language("这是中文句子 with a few English words."), "zh")
        self.assertEqual(detect_language("This is English with 中文."), "en")


class TokenisationTests(unittest.TestCase):
    def test_chinese_characters_ignore_punctuation(self):
        tokens = tokenize("你好，世界！", "zh")
        self.assertEqual(tokens, ["你", "好", "世", "界"])
        self.assertEqual(count_tokens("你好，世界！", "zh"), 4)

    def test_english_words_and_contractions(self):
        tokens = tokenize("It's a well-known fact; isn't it?", "en")
        self.assertEqual(tokens, ["it's", "a", "well", "known", "fact", "isn't", "it"])

    def test_curly_apostrophe_normalised(self):
        self.assertEqual(tokenize("It’s fine.", "en")[0], "it's")


class SentenceTests(unittest.TestCase):
    def test_chinese_sentences_with_quotes_and_ellipsis(self):
        text = "他说：“你来了吗？”我说：“来了。”然后我们笑了……真好！"
        sentences = split_sentences(text, "zh")
        self.assertEqual(len(sentences), 4)
        self.assertTrue(sentences[0].endswith("？”"))
        self.assertIn("真好", sentences[-1])

    def test_chinese_without_punctuation(self):
        self.assertEqual(split_sentences("没有标点的句子", "zh"), ["没有标点的句子"])

    def test_english_abbreviations(self):
        text = "Dr. Smith met Ms. Jones at 3.5 p.m. in New York. They talked. It was fun!"
        sentences = split_sentences(text, "en")
        self.assertEqual(len(sentences), 3)
        self.assertTrue(sentences[0].startswith("Dr. Smith"))
        self.assertTrue(sentences[1].startswith("They"))
        self.assertIn("fun", sentences[2])

    def test_english_no_punctuation(self):
        self.assertEqual(split_sentences("hello world", "en"), ["hello world"])


class MarkdownAndSegmentationTests(unittest.TestCase):
    def test_strip_markdown_keeps_prose(self):
        raw = (
            "---\ntitle: test\n---\n"
            "# Heading\n\n"
            "This is **bold** and *italic* with a [link](https://example.org) and `code`.\n"
            "![image](pic.png)\n"
            "> quoted line\n"
            "- bullet item\n"
        )
        cleaned = strip_markdown(raw)
        self.assertNotIn("---", cleaned)
        self.assertNotIn("#", cleaned)
        self.assertNotIn("**", cleaned)
        self.assertNotIn("https://example.org", cleaned)
        self.assertNotIn("pic.png", cleaned)
        self.assertIn("This is bold and italic with a link and code.", cleaned)
        self.assertIn("quoted line", cleaned)
        self.assertIn("bullet item", cleaned)

    def test_prepare_for_analysis_collapses_whitespace(self):
        self.assertEqual(prepare_for_analysis("  a\n\n b\t c  "), "a b c")

    def test_segments_are_whole_sentences_and_preserve_content(self):
        text = "第一句话在这里。第二句话也在这里！第三句话比较长一些，用来测试分段。第四句话结束。"
        segments = split_segments(text, "zh", target_tokens=10, tail_min_tokens=2)
        self.assertGreaterEqual(len(segments), 2)
        self.assertTrue(all(segment for segment in segments))
        # Every original sentence should appear in exactly one segment.
        for sentence in split_sentences(text, "zh"):
            matches = sum(sentence in segment for segment in segments)
            self.assertEqual(matches, 1, sentence)

    def test_segment_threshold_validation(self):
        with self.assertRaises(ValueError):
            split_segments("一段文本。", "zh", target_tokens=1)

    def test_segments_do_not_cross_empty_text(self):
        self.assertEqual(split_segments("", "en"), [])
        self.assertEqual(split_segments("!!!", "en"), [])


if __name__ == "__main__":
    unittest.main()
