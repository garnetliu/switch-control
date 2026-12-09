"""control_switch.games.swsh.verify.menu_selected：认菜单里哪一项是选中的，期望值和旧代码一样。"""

import cv2
import numpy as np

from control_switch.games.swsh.verify import menu_selected
from control_switch.types import Rect
from control_switch.verify import ImageChecker


def encode(image: np.ndarray) -> bytes:
    ok, buffer = cv2.imencode(".png", image)
    assert ok
    return buffer.tobytes()


def _blocks_checker(values: list[int]) -> tuple[ImageChecker, list[Rect]]:
    """宽 300、高 100 的图，横向分成 3 块，每块填一个灰度。"""
    image = np.full((100, 300, 3), 255, np.uint8)
    for index, value in enumerate(values):
        image[:, index * 100 : (index + 1) * 100] = value
    rects: list[Rect] = [((i / 3, 0.0), ((i + 1) / 3, 1.0)) for i in range(3)]
    return ImageChecker(encode(image)), rects


def test_menu_selected_returns_index_of_darkest_block() -> None:
    """一块深色、其余白色：返回深色那一块的序号。"""
    checker, rects = _blocks_checker([255, 20, 255])
    assert menu_selected(checker, rects, label="测试") == 1


def test_menu_selected_gap_below_40_returns_minus_one() -> None:
    """几块亮度差不到 40（230 对 255，差 25）：返回 -1。"""
    checker, rects = _blocks_checker([255, 230, 255])
    assert menu_selected(checker, rects, label="测试") == -1


def test_menu_selected_single_rect_returns_minus_one() -> None:
    """只给一个区域：返回 -1。"""
    checker, rects = _blocks_checker([0, 255, 255])
    assert menu_selected(checker, rects[:1], label="测试") == -1
