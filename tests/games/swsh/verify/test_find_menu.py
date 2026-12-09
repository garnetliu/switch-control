"""control_switch.games.swsh.verify.find_menu：在剑盾的画面上找菜单，期望值和旧代码一样。"""

from pathlib import Path

import cv2
import numpy as np
import pytest

from control_switch.games.swsh.verify import find_menu
from control_switch.verify import ImageChecker

IMAGES = Path(__file__).resolve().parents[3] / "images"
RESEARCHER = IMAGES / "研究员问换不换.jpg"


def encode(image: np.ndarray) -> bytes:
    ok, buffer = cv2.imencode(".png", image)
    assert ok
    return buffer.tobytes()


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
