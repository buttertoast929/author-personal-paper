from __future__ import annotations

import csv
import json
import tempfile
import unittest
import xml.etree.ElementTree as ET
from dataclasses import replace
from pathlib import Path

from author_persona.document import (
    Document,
    FigureBlock,
    Paragraph,
    Section,
    TableBlock,
    render_html,
    render_markdown,
)
from author_persona.paper import build_document, write_outputs
from author_persona.paper_common import DEFAULT_TITLES
from author_persona.paper_en import build_en_document
from author_persona.paper_zh import build_zh_document
from author_persona.references import REFERENCES

from tests import analyze_en, analyze_zh


def _all_blocks(document: Document):
    for section in document.sections:
        yield from section.blocks


class PaperBuilderTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._temp = tempfile.TemporaryDirectory()
        base = Path(cls._temp.name)
        cls.zh_result = analyze_zh(base / "zh")
        cls.en_result = analyze_en(base / "en")
        cls.zh_doc = build_zh_document(cls.zh_result)
        cls.en_doc = build_en_document(cls.en_result)

    @classmethod
    def tearDownClass(cls):
        cls._temp.cleanup()

    def test_chinese_document_structure(self):
        doc = self.zh_doc
        self.assertEqual(doc.lang, "zh")
        self.assertEqual(doc.title, DEFAULT_TITLES["zh"][0])
        self.assertEqual(doc.paper_authors, "Author Persona Lab")
        self.assertEqual(doc.abstract_title, "摘要")
        self.assertEqual(doc.references_title, "参考文献")
        self.assertEqual(len(doc.references), len(REFERENCES))
        headings = [section.heading for section in doc.sections]
        for expected in ("1 引言", "2 相关工作", "3 数据与方法", "4 结果", "5 讨论", "6 局限", "7 结论"):
            self.assertIn(expected, headings)
        self.assertTrue(any(heading.startswith("附录 A") for heading in headings))
        self.assertEqual(len(doc.stats), 5)

    def test_english_document_structure(self):
        doc = self.en_doc
        self.assertEqual(doc.lang, "en")
        self.assertEqual(doc.title, DEFAULT_TITLES["en"][0])
        self.assertEqual(doc.abstract_title, "Abstract")
        self.assertEqual(doc.keywords_label, "Keywords")
        self.assertEqual(doc.references_title, "References")
        headings = [section.heading for section in doc.sections]
        self.assertIn("1 Introduction", headings)
        self.assertIn("5 Discussion", headings)
        self.assertIn("7 Conclusion", headings)
        self.assertIn("Appendix A Feature Dictionary", headings)

    def test_figures_are_valid_svg(self):
        for doc in (self.zh_doc, self.en_doc):
            figure_blocks = [block for block in _all_blocks(doc) if isinstance(block, FigureBlock)]
            self.assertEqual(len(figure_blocks), 3)
            for block in figure_blocks:
                root = ET.fromstring(block.svg)
                self.assertTrue(root.tag.endswith("svg"))
                self.assertTrue(block.filename.endswith(".svg"))

    def test_tables_are_rectangular(self):
        for doc in (self.zh_doc, self.en_doc):
            for block in _all_blocks(doc):
                if isinstance(block, TableBlock):
                    for row in block.rows:
                        self.assertEqual(len(row), len(block.headers), block.label)
                    if block.align is not None:
                        self.assertEqual(len(block.align), len(block.headers), block.label)

    def test_markdown_contains_expected_sections(self):
        md = render_markdown(self.zh_doc)
        en_md = render_markdown(self.en_doc)
        self.assertTrue(md.startswith("# "))
        self.assertIn("## 摘要", md)
        self.assertIn("## 1 引言", md)
        self.assertIn("## 参考文献", md)
        self.assertIn("![", md)
        self.assertIn("**图 1**", md)
        self.assertIn("**表 1**", md)
        self.assertIn("figures/fig2_radar.svg", md)
        self.assertIn("**作者：**", md)
        self.assertIn("**关键词：**", md)
        self.assertIn("Author:", en_md)
        self.assertIn("**Keywords:**", en_md)
        self.assertIn("## Abstract", en_md)
        self.assertNotIn("## 摘要", en_md)

    def test_html_is_self_contained(self):
        for doc, lang_attr in ((self.zh_doc, "zh-CN"), (self.en_doc, "en")):
            html = render_html(doc)
            self.assertTrue(html.startswith("<!doctype html>"))
            self.assertIn(f'<html lang="{lang_attr}">', html)
            self.assertIn(f'class="lang-{doc.lang}"', html)
            self.assertIn("<style>", html)
            self.assertGreaterEqual(html.count("<svg"), 3)
            self.assertNotIn("<script", html)
            self.assertNotIn("<link", html)
            self.assertNotIn("<img", html)
            self.assertIn("</html>", html)
            self.assertEqual(html.count('<figure class="figure-block"'), 3)

    def test_metadata_override_precedence(self):
        result = replace(
            self.zh_result,
            title="清单标题",
            subtitle="清单副标题",
            paper_authors="清单作者",
        )
        doc = build_document(result, "zh")
        self.assertEqual((doc.title, doc.subtitle, doc.paper_authors), ("清单标题", "清单副标题", "清单作者"))
        doc = build_document(result, "zh", title="显式标题", subtitle="显式副标题", paper_authors="显式作者")
        self.assertEqual((doc.title, doc.subtitle, doc.paper_authors), ("显式标题", "显式副标题", "显式作者"))
        self.assertEqual(build_document(result, "zh").lang, "zh")

    def test_invalid_paper_language(self):
        with self.assertRaises(ValueError):
            build_document(self.zh_result, "fr")

    def test_table_shape_error_is_reported(self):
        block = TableBlock("表 X", "坏表", ("A", "B"), (("only one",),))
        with self.assertRaises(ValueError):
            from author_persona.document import _render_block_md

            _render_block_md(block)

    def test_html_escaping_and_inline_subset(self):
        base = self.zh_doc
        doc = Document(
            lang="en",
            title="<Unsafe & Co>",
            subtitle=None,
            paper_authors="A & B",
            date="2026-01-01",
            kicker="DRAFT",
            abstract=("An abstract with <b>tags</b> & **bold** text.",),
            keywords=("x",),
            boundary_title="Scope",
            boundary_note="<script>alert(1)</script>",
            stats=(("Authors", "2"),),
            sections=(
                Section(
                    "1 Test",
                    (Paragraph("A <script>bad()</script> & **strong** and `code`."),),
                ),
            ),
            references=(),
            footer_note="Footer <tag>.",
            version="0.1.0",
            generated_at=base.generated_at,
            corpus_fingerprint=base.corpus_fingerprint,
            abstract_title="Abstract",
            keywords_label="Keywords",
            authors_label="Author",
            date_label="Date",
            references_title="References",
        )
        html = render_html(doc)
        self.assertNotIn("<script>", html)
        self.assertIn("&lt;script&gt;alert(1)&lt;/script&gt;", html)
        self.assertIn("&lt;Unsafe &amp; Co&gt;", html)
        self.assertIn("<strong>strong</strong>", html)
        self.assertIn("<code>code</code>", html)
        self.assertIn("A &amp; B", html)


class WriterTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls._temp = tempfile.TemporaryDirectory()
        base = Path(cls._temp.name)
        cls.result = analyze_zh(base / "zh")
        cls.document = build_zh_document(cls.result)

    @classmethod
    def tearDownClass(cls):
        cls._temp.cleanup()

    def test_write_outputs_file_set_and_data(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "out"
            report = write_outputs(self.document, self.result, out)
            self.assertFalse(report.pdf_written)
            self.assertEqual(report.warnings, [])
            relative = {path.relative_to(out).as_posix() for path in report.files}
            expected = {
                "paper.md",
                "paper.html",
                "references.bib",
                "figures/fig1_pipeline.svg",
                "figures/fig2_radar.svg",
                "figures/fig3_dimension_ci.svg",
                "data/author_summary.csv",
                "data/features_by_author.csv",
                "data/feature_zscores.csv",
                "data/segments.csv",
                "data/dimension_scores.csv",
                "data/distinctive_ngrams.csv",
                "data/profile_distances.csv",
                "data/results.json",
            }
            self.assertEqual(relative, expected)
            for path in report.files:
                self.assertGreater(path.stat().st_size, 0)
            payload = json.loads((out / "data" / "results.json").read_text(encoding="utf-8"))
            self.assertEqual(payload["corpus"]["total_authors"], self.result.total_authors)
            self.assertEqual(payload["tool"]["version"], self.result.version)
            with (out / "data" / "segments.csv").open(encoding="utf-8-sig", newline="") as handle:
                rows = list(csv.DictReader(handle))
            self.assertEqual(len(rows), self.result.total_segments)
            with (out / "data" / "author_summary.csv").open(encoding="utf-8-sig", newline="") as handle:
                summary = list(csv.DictReader(handle))
            self.assertEqual(len(summary), self.result.total_authors)
            with (out / "data" / "dimension_scores.csv").open(encoding="utf-8-sig", newline="") as handle:
                scores = list(csv.DictReader(handle))
            self.assertEqual(len(scores), len(self.result.dimension_scores))

    def test_pdf_failure_is_a_warning_not_a_crash(self):
        with tempfile.TemporaryDirectory() as temp:
            out = Path(temp) / "out"
            report = write_outputs(
                self.document,
                self.result,
                out,
                pdf=True,
                browser=str(Path(temp) / "no-such-browser.exe"),
            )
            self.assertFalse(report.pdf_written)
            self.assertTrue(report.warnings)
            self.assertFalse((out / "paper.pdf").exists())
            self.assertTrue((out / "paper.html").exists())
            self.assertTrue((out / "paper.md").exists())
            self.assertFalse((out / "results.json").exists())  # results live under data/
            self.assertTrue((out / "data" / "results.json").exists())


if __name__ == "__main__":
    unittest.main()
