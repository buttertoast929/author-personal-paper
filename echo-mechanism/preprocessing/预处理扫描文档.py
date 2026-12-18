#用法：CTRL+R，输入cmd，输入py 预处理扫描文档.py "打开文件夹位置" "处理文件夹位置"
#若找不到位置，先输入cd Desktop（如果在桌面）
#!/usr/bin/env python3
# -*- coding: utf-8 -*-


import argparse
import json
import math
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple

import cv2
import numpy as np


IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".tif", ".tiff", ".bmp", ".webp"}


def _find_external_contours(edges: np.ndarray) -> Any:
    """兼容 OpenCV 3 的三返回值与 OpenCV 4/5 的两返回值。"""
    result = cv2.findContours(
        edges,
        cv2.RETR_EXTERNAL,
        cv2.CHAIN_APPROX_SIMPLE,
    )
    if len(result) == 2:
        contours, _ = result
    elif len(result) == 3:
        _, contours, _ = result
    else:
        raise RuntimeError("不支持的 cv2.findContours 返回值格式")
    return contours


def _hough_segments(lines: Any) -> np.ndarray:
    """兼容 OpenCV 返回 (N, 1, 4) 或 (N, 4) 的 HoughLinesP 直线形状。"""
    if lines is None:
        return np.empty((0, 4), dtype=np.float64)
    array = np.asarray(lines)
    if array.size == 0:
        return np.empty((0, 4), dtype=np.float64)
    if (
        array.ndim == 3
        and array.shape[1:] == (1, 4)
        or array.ndim == 2
        and array.shape[1] == 4
    ):
        return array.reshape(-1, 4)
    raise ValueError(f"无法识别的 HoughLinesP 返回形状：{array.shape}")


def read_image(path: Path) -> np.ndarray:
    image = cv2.imdecode(
        np.fromfile(str(path), dtype=np.uint8),
        cv2.IMREAD_COLOR,
    )
    if image is None:
        raise ValueError(f"无法读取图片：{path}")
    return image


def save_image(path: Path, image: np.ndarray) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)

    ext = path.suffix.lower()
    if ext not in {".jpg", ".jpeg", ".png", ".tif", ".tiff"}:
        ext = ".png"
        path = path.with_suffix(ext)

    params = []
    if ext in {".jpg", ".jpeg"}:
        params = [cv2.IMWRITE_JPEG_QUALITY, 95]
    elif ext == ".png":
        params = [cv2.IMWRITE_PNG_COMPRESSION, 3]

    success, encoded = cv2.imencode(ext, image, params)
    if not success:
        raise ValueError(f"保存图片失败：{path}")

    encoded.tofile(str(path))


def trim_dark_margins(
    image: np.ndarray,
    dark_threshold: int = 35,
    min_margin: int = 5,
) -> Tuple[np.ndarray, Tuple[int, int, int, int]]:
    """
    裁掉从图片边缘开始的黑色或极暗区域。
    只用于去除扫描仪盖板黑边，不进行内容二值化。
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    # OpenCV 部分版本要求 findNonZero 使用单通道 8 位掩码，而非 bool 数组。
    mask = (gray > dark_threshold).astype(np.uint8)

    points = cv2.findNonZero(mask)
    if points is None:
        return image, (0, 0, image.shape[1], image.shape[0])

    x, y, w, h = cv2.boundingRect(points)

    # 防止误裁掉页面内容
    if x < min_margin:
        x = 0
    if y < min_margin:
        y = 0
    if image.shape[1] - (x + w) < min_margin:
        w = image.shape[1] - x
    if image.shape[0] - (y + h) < min_margin:
        h = image.shape[0] - y

    cropped = image[y:y + h, x:x + w]
    return cropped, (x, y, w, h)


def order_points(points: np.ndarray) -> np.ndarray:
    """
    将四个点排序为：
    左上、右上、右下、左下
    """
    points = np.asarray(points, dtype=np.float32)

    result = np.zeros((4, 2), dtype=np.float32)
    total = points.sum(axis=1)
    diff = np.diff(points, axis=1).reshape(-1)

    result[0] = points[np.argmin(total)]
    result[2] = points[np.argmax(total)]
    result[1] = points[np.argmin(diff)]
    result[3] = points[np.argmax(diff)]

    return result


def four_point_transform(
    image: np.ndarray,
    points: np.ndarray,
) -> np.ndarray:
    rect = order_points(points)
    top_left, top_right, bottom_right, bottom_left = rect

    width_top = np.linalg.norm(top_right - top_left)
    width_bottom = np.linalg.norm(bottom_right - bottom_left)
    max_width = max(int(width_top), int(width_bottom))

    height_left = np.linalg.norm(bottom_left - top_left)
    height_right = np.linalg.norm(bottom_right - top_right)
    max_height = max(int(height_left), int(height_right))

    if max_width < 10 or max_height < 10:
        return image

    destination = np.array(
        [
            [0, 0],
            [max_width - 1, 0],
            [max_width - 1, max_height - 1],
            [0, max_height - 1],
        ],
        dtype=np.float32,
    )

    matrix = cv2.getPerspectiveTransform(rect, destination)
    warped = cv2.warpPerspective(
        image,
        matrix,
        (max_width, max_height),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )
    return warped


def detect_page_quad(image: np.ndarray) -> Optional[np.ndarray]:
    """
    在边缘图上寻找最大的四边形页面轮廓。
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 50, 150)

    kernel = cv2.getStructuringElement(
        cv2.MORPH_RECT,
        (max(3, image.shape[1] // 300), max(3, image.shape[0] // 300)),
    )
    edges = cv2.dilate(edges, kernel, iterations=1)

    contours = _find_external_contours(edges)

    image_area = image.shape[0] * image.shape[1]
    candidates = []

    for contour in contours:
        area = cv2.contourArea(contour)
        if area < image_area * 0.35:
            continue

        perimeter = cv2.arcLength(contour, True)
        approx = cv2.approxPolyDP(contour, 0.02 * perimeter, True)

        if len(approx) == 4 and cv2.isContourConvex(approx):
            candidates.append((area, approx.reshape(4, 2)))

    if not candidates:
        return None

    candidates.sort(key=lambda item: item[0], reverse=True)
    return candidates[0][1].astype(np.float32)


def estimate_skew_angle(image: np.ndarray) -> float:
    """
    使用 Hough 直线估计页面水平文字或边缘的倾斜角。
    只用于估计角度，不把边缘图作为输出。
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 50, 150)

    lines = cv2.HoughLinesP(
        edges,
        rho=1,
        theta=np.pi / 180,
        threshold=max(40, min(image.shape[:2]) // 8),
        minLineLength=max(30, image.shape[1] // 8),
        maxLineGap=20,
    )

    if lines is None:
        return 0.0

    angles = []

    for line in _hough_segments(lines):
        x1, y1, x2, y2 = map(int, line)
        dx = x2 - x1
        dy = y2 - y1

        if dx == 0:
            continue

        angle = math.degrees(math.atan2(dy, dx))

        # 只使用接近水平的线
        while angle > 90:
            angle -= 180
        while angle < -90:
            angle += 180

        if abs(angle) <= 20:
            length = math.hypot(dx, dy)
            angles.append((angle, length))

    if not angles:
        return 0.0

    # 长线权重更高
    values = []
    for angle, length in angles:
        repeat = max(1, int(length / 50))
        values.extend([angle] * repeat)

    return float(np.median(values))


def rotate_image(
    image: np.ndarray,
    angle: float,
) -> np.ndarray:
    """
    旋转图片并扩展画布，避免裁掉页面内容。
    """
    if abs(angle) < 0.01:
        return image

    height, width = image.shape[:2]
    center = (width / 2, height / 2)

    matrix = cv2.getRotationMatrix2D(center, angle, 1.0)

    cos = abs(matrix[0, 0])
    sin = abs(matrix[0, 1])

    new_width = int((height * sin) + (width * cos))
    new_height = int((height * cos) + (width * sin))

    matrix[0, 2] += new_width / 2 - center[0]
    matrix[1, 2] += new_height / 2 - center[1]

    return cv2.warpAffine(
        image,
        matrix,
        (new_width, new_height),
        flags=cv2.INTER_CUBIC,
        borderMode=cv2.BORDER_REPLICATE,
    )


def preprocess_page(
    image: np.ndarray,
    deskew_threshold: float = 1.0,
) -> Tuple[np.ndarray, Dict]:
    """
    执行：
    1. 去黑边
    2. 页面边缘检测
    3. 透视矫正
    4. 倾斜矫正
    """
    original_height, original_width = image.shape[:2]

    cropped, crop_box = trim_dark_margins(image)

    quad = detect_page_quad(cropped)
    perspective_corrected = False

    if quad is not None:
        corrected = four_point_transform(cropped, quad)
        perspective_corrected = True
    else:
        corrected = cropped

    angle = estimate_skew_angle(corrected)
    deskewed = False

    if abs(angle) > deskew_threshold:
        corrected = rotate_image(corrected, -angle)
        deskewed = True

    metadata = {
        "original_size": {
            "width": original_width,
            "height": original_height,
        },
        "crop_box": {
            "x": crop_box[0],
            "y": crop_box[1],
            "width": crop_box[2],
            "height": crop_box[3],
        },
        "perspective_corrected": perspective_corrected,
        "estimated_skew_angle": round(angle, 3),
        "deskewed": deskewed,
    }

    return corrected, metadata


def classify_page(image: np.ndarray) -> Dict:
    """
    页面分类是启发式初判，不替代人工或多模态模型判断。
    输出 text / mixed / image / blank。
    """
    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    height, width = gray.shape
    area = height * width

    # 仅用于分析，不保存该二值图
    nonwhite = gray < 245
    nonwhite_ratio = float(np.count_nonzero(nonwhite) / area)

    if nonwhite_ratio < 0.003:
        return {
            "type": "blank",
            "confidence": 0.98,
            "features": {
                "nonwhite_ratio": round(nonwhite_ratio, 5),
            },
        }

    edges = cv2.Canny(gray, 50, 150)
    edge_ratio = float(np.count_nonzero(edges) / area)

    # 使用形态学连接相邻文字笔画，帮助估计大块区域
    kernel = cv2.getStructuringElement(
        cv2.MORPH_RECT,
        (max(5, width // 120), max(5, height // 180)),
    )
    connected = cv2.dilate(edges, kernel, iterations=1)

    contours = _find_external_contours(connected)

    large_regions = []
    for contour in contours:
        contour_area = cv2.contourArea(contour)
        if contour_area >= area * 0.04:
            large_regions.append(contour_area / area)

    large_region_ratio = max(large_regions, default=0.0)
    gray_std = float(np.std(gray))

    # 启发式规则：
    # - 大面积颜色/图像区域，且文字边缘较少：image
    # - 同时存在大图块和较多文字边缘：mixed
    # - 边缘较多但没有大图块：text
    if large_region_ratio > 0.30 and edge_ratio < 0.08:
        page_type = "image"
        confidence = 0.75
    elif large_region_ratio > 0.20 and edge_ratio >= 0.03:
        page_type = "mixed"
        confidence = 0.70
    elif edge_ratio >= 0.015:
        page_type = "text"
        confidence = 0.65
    elif gray_std > 35:
        page_type = "image"
        confidence = 0.55
    else:
        page_type = "mixed"
        confidence = 0.45

    return {
        "type": page_type,
        "confidence": confidence,
        "features": {
            "nonwhite_ratio": round(nonwhite_ratio, 5),
            "edge_ratio": round(edge_ratio, 5),
            "large_region_ratio": round(large_region_ratio, 5),
            "gray_std": round(gray_std, 3),
        },
    }


def rect_iou(
    a: Tuple[int, int, int, int],
    b: Tuple[int, int, int, int],
) -> float:
    ax, ay, aw, ah = a
    bx, by, bw, bh = b

    left = max(ax, bx)
    top = max(ay, by)
    right = min(ax + aw, bx + bw)
    bottom = min(ay + ah, by + bh)

    if right <= left or bottom <= top:
        return 0.0

    intersection = (right - left) * (bottom - top)
    union = aw * ah + bw * bh - intersection

    return intersection / union if union else 0.0


def merge_rectangles(
    rectangles: List[Tuple[int, int, int, int]],
    gap: int,
) -> List[Tuple[int, int, int, int]]:
    """
    合并相互重叠或距离较近的区域。
    """
    rectangles = rectangles[:]

    changed = True
    while changed:
        changed = False
        result = []
        used = [False] * len(rectangles)

        for i, current in enumerate(rectangles):
            if used[i]:
                continue

            x, y, w, h = current
            used[i] = True

            for j in range(i + 1, len(rectangles)):
                if used[j]:
                    continue

                bx, by, bw, bh = rectangles[j]

                horizontal_gap = max(
                    0,
                    max(x, bx) - min(x + w, bx + bw),
                )
                vertical_gap = max(
                    0,
                    max(y, by) - min(y + h, by + bh),
                )

                expanded_a = (
                    x - gap,
                    y - gap,
                    w + 2 * gap,
                    h + 2 * gap,
                )

                if (
                    rect_iou(expanded_a, rectangles[j]) > 0
                    or horizontal_gap <= gap and vertical_gap <= gap
                ):
                    left = min(x, bx)
                    top = min(y, by)
                    right = max(x + w, bx + bw)
                    bottom = max(y + h, by + bh)

                    x, y = left, top
                    w, h = right - left, bottom - top
                    used[j] = True
                    changed = True

            result.append((x, y, w, h))

        rectangles = result

    return rectangles


def detect_regions(
    image: np.ndarray,
    max_regions: int = 4,
) -> List[Tuple[int, int, int, int]]:
    """
    用边缘与形态学连接估计文字块/图像块。
    不保存二值化结果。
    """
    height, width = image.shape[:2]
    area = height * width

    gray = cv2.cvtColor(image, cv2.COLOR_BGR2GRAY)
    edges = cv2.Canny(gray, 50, 150)

    kernel = cv2.getStructuringElement(
        cv2.MORPH_RECT,
        (
            max(9, width // 80),
            max(7, height // 120),
        ),
    )

    connected = cv2.dilate(edges, kernel, iterations=2)

    contours = _find_external_contours(connected)

    rectangles = []

    for contour in contours:
        contour_area = cv2.contourArea(contour)
        x, y, w, h = cv2.boundingRect(contour)

        if contour_area < area * 0.005:
            continue

        if w < width * 0.08 or h < height * 0.04:
            continue

        if w > width * 0.97 and h > height * 0.97:
            continue

        rectangles.append((x, y, w, h))

    if not rectangles:
        return [(0, 0, width, height)]

    rectangles = merge_rectangles(
        rectangles,
        gap=max(12, min(width, height) // 80),
    )

    # 过小区域合并到完整页面
    useful = []
    for rect in rectangles:
        x, y, w, h = rect
        if w * h >= area * 0.02:
            useful.append(rect)

    if not useful:
        return [(0, 0, width, height)]

    useful.sort(
        key=lambda rect: rect[2] * rect[3],
        reverse=True,
    )

    useful = useful[:max_regions]

    # 按从上到下、从左到右排序
    useful.sort(key=lambda rect: (rect[1], rect[0]))

    return useful


def add_padding(
    rect: Tuple[int, int, int, int],
    image_shape: Tuple[int, int, int],
    padding_ratio: float = 0.025,
) -> Tuple[int, int, int, int]:
    height, width = image_shape[:2]
    x, y, w, h = rect

    px = int(width * padding_ratio)
    py = int(height * padding_ratio)

    x1 = max(0, x - px)
    y1 = max(0, y - py)
    x2 = min(width, x + w + px)
    y2 = min(height, y + h + py)

    return x1, y1, x2 - x1, y2 - y1


def crop_rect(
    image: np.ndarray,
    rect: Tuple[int, int, int, int],
) -> np.ndarray:
    x, y, w, h = rect
    return image[y:y + h, x:x + w]


def load_manual_boxes(
    path: Optional[Path],
) -> Dict[str, List[List[int]]]:
    if path is None or not path.exists():
        return {}

    with path.open("r", encoding="utf-8") as file:
        data = json.load(file)

    return data


def get_manual_regions(
    filename: str,
    image_shape: Tuple[int, int, int],
    manual_boxes: Dict[str, List[List[int]]],
) -> Optional[List[Tuple[int, int, int, int]]]:
    """
    人工分区 JSON 支持两种格式：

    1. 像素坐标：
    {
      "page001.png": [[100, 100, 800, 600]]
    }

    2. 归一化坐标：
    {
      "page001.png": [[0.1, 0.1, 0.5, 0.4]]
    }
    """
    if filename not in manual_boxes:
        return None

    height, width = image_shape[:2]
    regions = []

    for item in manual_boxes[filename]:
        if len(item) != 4:
            continue

        x, y, w, h = item

        if all(isinstance(value, float) and 0 <= value <= 1 for value in item):
            x = int(x * width)
            y = int(y * height)
            w = int(w * width)
            h = int(h * height)
        else:
            x, y, w, h = map(int, item)

        x = max(0, min(x, width - 1))
        y = max(0, min(y, height - 1))
        w = max(1, min(w, width - x))
        h = max(1, min(h, height - y))

        regions.append((x, y, w, h))

    return regions or None


def collect_images(input_dir: Path) -> List[Path]:
    return sorted(
        [
            path
            for path in input_dir.rglob("*")
            if path.is_file()
            and path.suffix.lower() in IMAGE_EXTS
        ]
    )


def process_one(
    input_path: Path,
    output_dir: Path,
    manual_boxes: Dict[str, List[List[int]]],
    max_regions: int,
) -> Dict:
    image = read_image(input_path)

    processed, preprocess_meta = preprocess_page(image)
    classification = classify_page(processed)

    page_id = input_path.stem

    page_dir = output_dir / "pages"
    region_dir = output_dir / "regions"

    page_output = page_dir / f"{page_id}.png"
    save_image(page_output, processed)

    manual_regions = get_manual_regions(
        input_path.name,
        processed.shape,
        manual_boxes,
    )

    if manual_regions is not None:
        regions = manual_regions
        region_source = "manual"
    elif classification["type"] in {"text", "mixed"}:
        regions = detect_regions(
            processed,
            max_regions=max_regions,
        )
        region_source = "automatic"
    else:
        regions = [
            (
                0,
                0,
                processed.shape[1],
                processed.shape[0],
            )
        ]
        region_source = "full_page"

    region_records = []

    for index, rect in enumerate(regions, start=1):
        rect = add_padding(rect, processed.shape)
        region_image = crop_rect(processed, rect)

        region_output = (
            region_dir
            / page_id
            / f"{page_id}_r{index:02d}.png"
        )

        save_image(region_output, region_image)

        region_records.append(
            {
                "index": index,
                "box": {
                    "x": rect[0],
                    "y": rect[1],
                    "width": rect[2],
                    "height": rect[3],
                },
                "file": str(region_output.relative_to(output_dir)),
            }
        )

    return {
        "page_id": page_id,
        "source_file": str(input_path),
        "processed_file": str(page_output.relative_to(output_dir)),
        "page_type": classification["type"],
        "classification_confidence": classification["confidence"],
        "classification_features": classification["features"],
        "region_source": region_source,
        "regions": region_records,
        "preprocess": preprocess_meta,
        "model_ocr_status": "pending",
        "manual_review_status": "pending",
        "authorization_status": "pending",
    }


def main() -> None:
    parser = argparse.ArgumentParser(
        description="北秋漂流本图片预处理工具",
    )

    parser.add_argument(
        "input_dir",
        type=Path,
        help="原始图片目录",
    )

    parser.add_argument(
        "output_dir",
        type=Path,
        help="输出目录",
    )

    parser.add_argument(
        "--boxes",
        type=Path,
        default=None,
        help="人工分区 JSON 文件",
    )

    parser.add_argument(
        "--max-regions",
        type=int,
        default=4,
        help="自动分区最多保留几个区块，默认 4",
    )

    args = parser.parse_args()

    if not args.input_dir.exists():
        raise SystemExit(f"输入目录不存在：{args.input_dir}")

    args.output_dir.mkdir(parents=True, exist_ok=True)

    image_paths = collect_images(args.input_dir)
    if not image_paths:
        raise SystemExit("输入目录中没有找到图片文件")

    manual_boxes = load_manual_boxes(args.boxes)

    manifest = {
        "version": "1.0",
        "description": "北秋漂流本预处理清单",
        "input_dir": str(args.input_dir),
        "output_dir": str(args.output_dir),
        "pages": [],
    }

    for index, input_path in enumerate(image_paths, start=1):
        print(f"[{index}/{len(image_paths)}] 处理：{input_path}")

        try:
            record = process_one(
                input_path=input_path,
                output_dir=args.output_dir,
                manual_boxes=manual_boxes,
                max_regions=args.max_regions,
            )
            manifest["pages"].append(record)
        except Exception as error:
            print(f"处理失败：{input_path}，原因：{error}")

            manifest["pages"].append(
                {
                    "page_id": input_path.stem,
                    "source_file": str(input_path),
                    "status": "error",
                    "error": str(error),
                }
            )

    manifest_path = args.output_dir / "manifest.json"
    with manifest_path.open("w", encoding="utf-8") as file:
        json.dump(
            manifest,
            file,
            ensure_ascii=False,
            indent=2,
        )

    print(f"\n处理完成，共 {len(image_paths)} 页")
    print(f"清单文件：{manifest_path}")


if __name__ == "__main__":
    main()
