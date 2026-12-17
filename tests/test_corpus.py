from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from author_persona.corpus import CorpusError, corpus_fingerprint, load_corpus
from author_persona.text import strip_markdown

from tests import make_zh_corpus, sample_markdown_document, write_text


class DirectoryCorpusTests(unittest.TestCase):
    def test_directory_layout_and_ignored_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = make_zh_corpus(Path(temp) / "corpus")
            corpus = load_corpus(root)
            self.assertEqual({author.name for author in corpus.authors}, {"甲作者", "乙作者", "丙作者"})
            for author in corpus.authors:
                self.assertEqual(len(author.works), 2)
                self.assertTrue(all(work.title.startswith("作品") for work in author.works))
                self.assertTrue(all(work.path.startswith(author.name + "/") for work in author.works))
            self.assertIsNone(corpus.manifest_path)
            self.assertIsNone(corpus.language)
            self.assertEqual(corpus.work_count, 6)

    def test_markdown_is_cleaned_on_load(self):
        with tempfile.TemporaryDirectory() as temp:
            root = sample_markdown_document(Path(temp) / "corpus")
            corpus = load_corpus(root)
            author = next(a for a in corpus.authors if a.name == "Author One")
            text = author.works[0].text
            self.assertNotIn("#", text)
            self.assertNotIn("**", text)
            self.assertNotIn("https://example.org", text)
            self.assertNotIn("pic.png", text)
            self.assertIn("This is important prose with a link.", text)

    def test_utf16_and_gb18030_files(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "corpus"
            write_text(root / "甲" / "utf16.txt", "这是用 UTF-16 编码的中文文本。", encoding="utf-16")
            (root / "乙").mkdir(parents=True)
            (root / "乙" / "gbk.txt").write_bytes("这是用 GB18030 编码的中文文本。".encode("gb18030"))
            corpus = load_corpus(root)
            texts = {author.name: author.works[0].text for author in corpus.authors}
            self.assertIn("UTF-16", texts["甲"])
            self.assertIn("GB18030", texts["乙"])

    def test_empty_author_folder_is_an_error(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "corpus"
            (root / "空作者").mkdir(parents=True)
            with self.assertRaises(CorpusError):
                load_corpus(root)

    def test_missing_corpus_is_an_error(self):
        with tempfile.TemporaryDirectory() as temp:
            with self.assertRaises(CorpusError):
                load_corpus(Path(temp) / "does-not-exist")

    def test_fingerprint_is_stable_and_content_sensitive(self):
        with tempfile.TemporaryDirectory() as temp:
            root = make_zh_corpus(Path(temp) / "corpus")
            one = corpus_fingerprint(load_corpus(root))
            two = corpus_fingerprint(load_corpus(root))
            self.assertEqual(one, two)
            target = root / "甲作者" / "作品1.txt"
            target.write_text(target.read_text(encoding="utf-8") + "新增一句。", encoding="utf-8")
            three = corpus_fingerprint(load_corpus(root))
            self.assertNotEqual(one, three)


class ManifestCorpusTests(unittest.TestCase):
    def _write_manifest(self, root: Path) -> Path:
        make_zh_corpus(root)
        manifest = {
            "language": "zh",
            "paper_title": "自定义标题",
            "paper_subtitle": "自定义副标题",
            "paper_authors": "Test Author",
            "provenance": "测试来源说明。",
            "authors": [
                {
                    "name": "甲",
                    "meta": {"lifespan": "1900–1970"},
                    "works": [
                        {"path": "甲作者/作品1.txt", "title": "第一篇", "year": "2001"},
                        "甲作者/作品2.txt",
                    ],
                },
                {
                    "name": "乙",
                    "works": ["乙作者/作品1.txt", "乙作者/作品2.txt"],
                },
                {
                    "name": "丙",
                    "works": ["丙作者/作品1.txt", "丙作者/作品2.txt"],
                },
            ],
        }
        path = root / "manifest.json"
        path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        return path

    def test_manifest_metadata_and_work_entries(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "corpus"
            manifest_path = self._write_manifest(root)
            corpus = load_corpus(root)  # manifest.json is auto-detected
            self.assertEqual(corpus.title, "自定义标题")
            self.assertEqual(corpus.subtitle, "自定义副标题")
            self.assertEqual(corpus.paper_authors, "Test Author")
            self.assertEqual(corpus.provenance, "测试来源说明。")
            self.assertEqual(corpus.language, "zh")
            self.assertEqual(len(corpus.authors), 3)
            first = corpus.authors[0]
            self.assertEqual(first.name, "甲")
            self.assertEqual(first.meta["lifespan"], "1900–1970")
            self.assertEqual(first.works[0].title, "第一篇")
            self.assertEqual(first.works[0].year, 2001)
            self.assertEqual(first.works[1].title, "作品2")
            self.assertIsNone(first.works[1].year)
            self.assertEqual(corpus.manifest_path, manifest_path.resolve())

    def test_manifest_can_be_passed_directly(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "corpus"
            manifest_path = self._write_manifest(root)
            corpus = load_corpus(manifest_path)
            self.assertEqual(corpus.title, "自定义标题")

    def test_invalid_json_manifest(self):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "broken.json"
            path.write_text("{not valid json", encoding="utf-8")
            with self.assertRaises(CorpusError):
                load_corpus(path)

    def test_duplicate_author_names_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = make_zh_corpus(Path(temp) / "corpus")
            manifest = {
                "authors": [
                    {"name": "甲", "works": ["甲作者/作品1.txt"]},
                    {"name": "甲", "works": ["甲作者/作品2.txt"]},
                ]
            }
            path = root / "manifest.json"
            path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(CorpusError):
                load_corpus(path)

    def test_missing_work_file_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = make_zh_corpus(Path(temp) / "corpus")
            manifest = {"authors": [{"name": "甲", "works": ["不存在.txt"]}]}
            path = root / "manifest.json"
            path.write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
            with self.assertRaises(CorpusError):
                load_corpus(path)

    def test_empty_work_file_rejected(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "corpus"
            write_text(root / "甲" / "empty.txt", "   \n")
            (root / "乙").mkdir(parents=True)
            write_text(root / "乙" / "ok.txt", "一些文字。")
            with self.assertRaises(CorpusError):
                load_corpus(root)


if __name__ == "__main__":
    unittest.main()
