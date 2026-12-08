"""control_switch.games.swsh.verify：剑盾的菜单画面，找菜单（find_menu）和认选中项（selected）。

原来是 ImageChecker 的两个方法，现在是 games/swsh/verify.py 里的函数，期望值不变。
"""

from pathlib import Path

import cv2
import numpy as np
import pytest

from control_switch.games.swsh.verify import find_menu, selected
from control_switch.types import Rect
from control_switch.verify import ImageChecker

IMAGES = Path(__file__).resolve().parents[2] / "images"
RESEARCHER = IMAGES / "研究员问换不换.jpg"


def encode(image: np.ndarray) -> bytes:
    ok, buffer = cv2.imencode(".png", image)
    assert ok
    return buffer.tobytes()


# ---- find_menu ----


def test_find_menu_returns_frame_and_options() -> None:
    """研究员问换不换：在右半边能找到菜单，菜单外框和两个选项和旧代码一样。"""
    found = find_menu(ImageChecker(RESEARCHER.read_bytes()), ((0.5, 0.0), (1.0, 1.0)), label="测试")
    assert found is not None
    menu, options = found
    (left, top), (right, bottom) = menu
    assert (left, top) == pytest.approx((0.67109375, 0.625))
    assert (right, bottom) == pytest.approx((0.828125, 0.7805555555555556))
    assert [text for text, _ in options] == [">是", "足否"]
    assert options[0][1][0] == pytest.approx((0.67109375, 0.6430555555555556))
    assert options[0][1][1] == pytest.approx((0.72265625, 0.7069444444444445))
    assert options[1][1][0] == pytest.approx((0.69140625, 0.6777777777777778))
    assert options[1][1][1] == pytest.approx((0.72109375, 0.7569444444444444))


def test_find_menu_black_image_returns_none() -> None:
    """全黑的图上找不到菜单：返回 None。"""
    black = ImageChecker(encode(np.zeros((720, 1280, 3), np.uint8)))
    assert find_menu(black, ((0.5, 0.0), (1.0, 1.0)), label="测试") is None


# ---- selected ----


def _blocks_checker(values: list[int]) -> tuple[ImageChecker, list[Rect]]:
    """宽 300、高 100 的图，横向分成 3 块，每块填一个灰度。"""
    image = np.full((100, 300, 3), 255, np.uint8)
    for index, value in enumerate(values):
        image[:, index * 100 : (index + 1) * 100] = value
    rects: list[Rect] = [((i / 3, 0.0), ((i + 1) / 3, 1.0)) for i in range(3)]
    return ImageChecker(encode(image)), rects


def test_selected_returns_index_of_darkest_block() -> None:
    """一块深色、其余白色：返回深色那一块的序号。"""
    checker, rects = _blocks_checker([255, 20, 255])
    assert selected(checker, rects, label="测试") == 1


def test_selected_gap_below_40_returns_minus_one() -> None:
    """几块亮度差不到 40（230 对 255，差 25）：返回 -1。"""
    checker, rects = _blocks_checker([255, 230, 255])
    assert selected(checker, rects, label="测试") == -1


def test_selected_single_rect_returns_minus_one() -> None:
    """只给一个区域：返回 -1。"""
    checker, rects = _blocks_checker([0, 255, 255])
    assert selected(checker, rects[:1], label="测试") == -1
