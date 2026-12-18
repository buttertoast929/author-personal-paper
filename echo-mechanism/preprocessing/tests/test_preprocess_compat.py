"""只用虚构合成图的北秋预处理脚本兼容性测试。

运行：在 echo-mechanism 目录执行
    py -3 -m unittest discover -s .\preprocessing\tests -v
需要与原脚本一致的 OpenCV 与 NumPy 版本。
"""

from __future__ import annotations

import importlib.util
import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import cv2
import numpy as np

SCRIPT = Path(__file__).resolve().parents[1] / "预处理扫描文档.py"


def _load_module():
    spec = importlib.util.spec_from_file_location("beiqiu_preprocess_test", SCRIPT)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _fictional_text_page(width: int = 440, height: int = 580) -> np.ndarray:
    image = np.full((height, width, 3), 248, np.uint8)
    for index, y in enumerate(range(90, height - 110, 44), start=1):
        cv2.putText(
            image,
            f"FICTIONAL ONLY LINE {index}",
            (35, y),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.65,
            (28, 28, 28),
            2,
            cv2.LINE_AA,
        )
    return image


class PreprocessCompatibilityTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.m = _load_module()

    def test_unicode_paths_save_read_and_dark_margin_crop(self) -> None:
        with tempfile.TemporaryDirectory(prefix="echo-preprocess-") as temp:
            path = Path(temp) / "中文 路径" / "虚构 页.png"
            base = _fictional_text_page()
            border = 14
            image = base.copy()
            image[:border, :] = 8
            image[-border:, :] = 8
            image[:, :border] = 8
            image[:, -border:] = 8
            original_hash = cv2.imencode(".png", image)[1].tobytes()
            self.m.save_image(path, image)
            loaded = self.m.read_image(path)
            self.assertEqual(loaded.shape, image.shape)
            self.assertTrue(np.array_equal(loaded, image))
            cropped, box = self.m.trim_dark_margins(loaded)
            self.assertEqual(box, (border, border, image.shape[1] - 2 * border, image.shape[0] - 2 * border))
            self.assertEqual(cropped.shape[:2], (image.shape[0] - 2 * border, image.shape[1] - 2 * border))
            self.assertTrue(np.array_equal(cv2.imencode(".png", loaded)[1].tobytes(), original_hash))
            self.assertTrue(path.exists())

    def test_hough_shapes_and_three_value_find_contours(self) -> None:
        old_shape = np.array([[[1, 2, 3, 4]], [[5, 6, 7, 8]]], dtype=np.int32)
        opencv5_shape = np.array([[1, 2, 3, 4], [5, 6, 7, 8]], dtype=np.int32)
        self.assertEqual(self.m._hough_segments(old_shape).shape, (2, 4))
        self.assertEqual(self.m._hough_segments(opencv5_shape).shape, (2, 4))
        self.assertEqual(self.m._hough_segments(None).shape, (0, 4))
        self.assertEqual(self.m._hough_segments(np.empty((0, 1, 4))).shape, (0, 4))
        with self.assertRaises(ValueError):
            self.m._hough_segments(np.zeros((3, 3)))
        with patch.object(self.m.cv2, "findContours", return_value=(None, ["fake"], None)):
            self.assertEqual(self.m._find_external_contours(np.zeros((3, 3), np.uint8)), ["fake"])
        with patch.object(self.m.cv2, "findContours", return_value=(["fake"], None)):
            self.assertEqual(self.m._find_external_contours(np.zeros((3, 3), np.uint8)), ["fake"])

    def test_perspective_deskew_and_pipeline_preserve_input(self) -> None:
        background = np.full((760, 620, 3), 8, np.uint8)
        points = np.array([[95, 80], [530, 60], [555, 680], [70, 690]], np.int32)
        cv2.fillConvexPoly(background, points, (245, 242, 230))
        for index, y in enumerate(range(160, 450, 40), start=1):
            cv2.putText(
                background,
                f"FICTIONAL PAGE LINE {index}",
                (120, y),
                cv2.FONT_HERSHEY_SIMPLEX,
                0.72,
                (31, 31, 31),
                2,
                cv2.LINE_AA,
            )
        original = background.copy()
        quad = self.m.detect_page_quad(background)
        self.assertIsNotNone(quad)
        assert quad is not None
        warped = self.m.four_point_transform(background, quad)
        self.assertGreater(warped.shape[0], 100)
        self.assertGreater(warped.shape[1], 100)
        processed, meta = self.m.preprocess_page(background)
        self.assertTrue(np.array_equal(background, original))
        self.assertIn("perspective_corrected", meta)
        self.assertGreater(processed.shape[0], 100)
        self.assertGreater(processed.shape[1], 100)
        # 倾斜线条：验证 Hough 角度估计与旋转不崩溃，并保留图像数据。
        canvas = np.full((700, 700, 3), 248, np.uint8)
        for y in range(120, 560, 45):
            cv2.line(canvas, (80, y), (610, y), (30, 30, 30), 2)
        rotation = cv2.getRotationMatrix2D((350, 350), 7.5, 1.0)
        rotated = cv2.warpAffine(canvas, rotation, (700, 700), borderValue=(248, 248, 248))
        angle = self.m.estimate_skew_angle(rotated)
        self.assertGreater(abs(angle), 3.0)
        self.assertLess(abs(angle), 15.0)
        corrected = self.m.rotate_image(rotated, -angle)
        self.assertGreater(corrected.size, 0)

    def test_classification_regions_and_manual_boxes(self) -> None:
        blank = np.full((420, 320, 3), 255, np.uint8)
        self.assertEqual(self.m.classify_page(blank)["type"], "blank")
        page = _fictional_text_page()
        classification = self.m.classify_page(page)
        self.assertIn(classification["type"], {"text", "mixed"})
        regions = self.m.detect_regions(page, max_regions=4)
        self.assertGreaterEqual(len(regions), 1)
        self.assertLessEqual(len(regions), 4)
        for x, y, w, h in regions:
            self.assertGreaterEqual(x, 0)
            self.assertGreaterEqual(y, 0)
            self.assertGreater(w, 0)
            self.assertGreater(h, 0)
            self.assertLessEqual(x + w, page.shape[1])
            self.assertLessEqual(y + h, page.shape[0])
        manual = self.m.get_manual_regions(
            "page.png", (1000, 800, 3), {"page.png": [[0.1, 0.1, 0.5, 0.4]]}
        )
        self.assertEqual(manual, [(80, 100, 400, 400)])
        self.assertEqual(
            self.m.get_manual_regions("none.png", (1000, 800, 3), {"page.png": []}), None
        )
        padded = self.m.add_padding((2, 3, 100, 80), (200, 150, 3), padding_ratio=0.1)
        self.assertEqual(padded, (0, 0, 117, 103))

    def test_cli_creates_manifest_for_good_and_failed_fictional_pages(self) -> None:
        with tempfile.TemporaryDirectory(prefix="echo-preprocess-cli-") as temp:
            root = Path(temp)
            input_dir = root / "虚构 原图"
            output_dir = root / "预处理 输出"
            input_dir.mkdir()
            good_path = input_dir / "虚构 页 01.png"
            self.m.save_image(good_path, _fictional_text_page())
            bad_path = input_dir / "坏 页.jpg"
            bad_path.write_bytes(b"not an image")
            good_bytes = good_path.read_bytes()
            bad_bytes = bad_path.read_bytes()
            completed = subprocess.run(
                [sys.executable, str(SCRIPT), str(input_dir), str(output_dir)],
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                check=False,
            )
            self.assertEqual(completed.returncode, 0, completed.stderr)
            manifest = json.loads((output_dir / "manifest.json").read_text(encoding="utf-8"))
            self.assertEqual(manifest["version"], "1.0")
            self.assertEqual(len(manifest["pages"]), 2)
            by_id = {record["page_id"]: record for record in manifest["pages"]}
            good = by_id["虚构 页 01"]
            bad = by_id["坏 页"]
            self.assertNotIn("status", good)
            self.assertEqual(good["page_type"], "text")
            self.assertEqual(good["region_source"], "automatic")
            self.assertGreaterEqual(len(good["regions"]), 1)
            self.assertTrue((output_dir / "pages" / "虚构 页 01.png").is_file())
            self.assertEqual(bad["status"], "error")
            self.assertIn("无法读取图片", bad["error"])
            self.assertFalse((output_dir / "pages" / "坏 页.png").exists())
            self.assertEqual(good_path.read_bytes(), good_bytes)
            self.assertEqual(bad_path.read_bytes(), bad_bytes)
            self.assertNotIn("status", good)


if __name__ == "__main__":
    unittest.main()
