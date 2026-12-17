from __future__ import annotations

import contextlib
import io
import tempfile
import unittest
from pathlib import Path

from author_persona.cli import main
from author_persona.paper_common import DEFAULT_TITLES

from tests import make_zh_corpus, write_text


def run_cli(args: list[str]) -> tuple[int, str, str]:
    stdout = io.StringIO()
    stderr = io.StringIO()
    with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stderr):
        code = main(args)
    return code, stdout.getvalue(), stderr.getvalue()


class CliTests(unittest.TestCase):
    def test_version(self):
        stdout = io.StringIO()
        with contextlib.redirect_stdout(stdout), self.assertRaises(SystemExit) as ctx:
            main(["--version"])
        self.assertEqual(ctx.exception.code, 0)
        self.assertIn("0.1.0", stdout.getvalue())

    def test_validate_success(self):
        with tempfile.TemporaryDirectory() as temp:
            root = make_zh_corpus(Path(temp) / "corpus")
            code, out, err = run_cli(["validate", "--corpus", str(root), "--segment-size", "80"])
            self.assertEqual(code, 0)
            self.assertIn("Language: zh", out)
            self.assertIn("Corpus is valid.", out)
            self.assertIn("warning:", err)

    def test_validate_missing_path(self):
        with tempfile.TemporaryDirectory() as temp:
            code, _out, err = run_cli(["validate", "--corpus", str(Path(temp) / "missing")])
            self.assertEqual(code, 1)
            self.assertIn("error:", err)

    def test_validate_single_author_fails(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "corpus"
            write_text(root / "Solo" / "long.txt", "This is a sentence with several words. " * 80)
            code, _out, err = run_cli(["validate", "--corpus", str(root), "--segment-size", "80"])
            self.assertEqual(code, 1)
            self.assertIn("at least 2 authors", err)

    def test_analyze_writes_outputs(self):
        with tempfile.TemporaryDirectory() as temp:
            root = make_zh_corpus(Path(temp) / "corpus")
            out_dir = Path(temp) / "out"
            code, out, err = run_cli(
                [
                    "analyze",
                    "--corpus",
                    str(root),
                    "--out",
                    str(out_dir),
                    "--segment-size",
                    "80",
                    "--bootstrap",
                    "20",
                    "--permutations",
                    "19",
                    "--quiet",
                ]
            )
            self.assertEqual(code, 0, err)
            self.assertEqual(out, "")
            self.assertTrue((out_dir / "paper.md").is_file())
            self.assertTrue((out_dir / "paper.html").is_file())
            self.assertTrue((out_dir / "figures" / "fig2_radar.svg").is_file())
            self.assertTrue((out_dir / "data" / "results.json").is_file())
            self.assertTrue((out_dir / "references.bib").is_file())

    def test_analyze_paper_language_override(self):
        with tempfile.TemporaryDirectory() as temp:
            root = make_zh_corpus(Path(temp) / "corpus")
            out_dir = Path(temp) / "out"
            code, _out, err = run_cli(
                [
                    "analyze",
                    "--corpus",
                    str(root),
                    "--out",
                    str(out_dir),
                    "--segment-size",
                    "80",
                    "--bootstrap",
                    "20",
                    "--permutations",
                    "19",
                    "--paper-language",
                    "en",
                    "--quiet",
                ]
            )
            self.assertEqual(code, 0, err)
            markdown = (out_dir / "paper.md").read_text(encoding="utf-8")
            self.assertTrue(markdown.startswith("# " + DEFAULT_TITLES["en"][0]))
            self.assertIn("## Abstract", markdown)

    def test_analyze_failure_returns_two(self):
        with tempfile.TemporaryDirectory() as temp:
            root = Path(temp) / "corpus"
            write_text(root / "Solo" / "short.txt", "Short text.")
            code, _out, err = run_cli(
                ["analyze", "--corpus", str(root), "--out", str(Path(temp) / "out"), "--quiet"]
            )
            self.assertEqual(code, 2)
            self.assertIn("error:", err)

    def test_parser_requires_command(self):
        stderr = io.StringIO()
        with contextlib.redirect_stderr(stderr), self.assertRaises(SystemExit) as ctx:
            main([])
        self.assertEqual(ctx.exception.code, 2)


if __name__ == "__main__":
    unittest.main()
