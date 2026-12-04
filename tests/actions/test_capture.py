"""control_switch.actions.capture：截图并记进内存。"""

import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pytest

from control_switch.actions.capture import capture
from control_switch.device import Devices
from control_switch.session import Session
from control_switch.settings import build_settings
from control_switch.verify import ImageChecker

IMAGES = Path(__file__).resolve().parents[1] / "images"
ROUTE = (IMAGES / "路线上的界面-要走哪条路.jpg").read_bytes()
RESEARCHER = (IMAGES / "研究员问换不换.jpg").read_bytes()

SessionFactory = Callable[..., Any]


def is_researcher(image: ImageChecker) -> bool:
    """这张截图就是 RESEARCHER 那张图。"""
    return bool(np.array_equal(image.bgr, ImageChecker(RESEARCHER).bgr))


class ArrayScreen:
    """假采集卡：每次截图返回同一个 BGR 数组（采集卡给的是数组，不是 JPEG 字节）。"""

    def __init__(self, image: np.ndarray) -> None:
        self.image = image

    def pixel_peek(self) -> np.ndarray:
        """返回事先给定的数组。"""
        return self.image

    def close(self) -> None:
        """什么都不做。"""


def make_array_session(
    make_session: SessionFactory, controller: Any, width: int, height: int
) -> Any:
    """取图换成返回 width x height 的 BGR 数组的 Session，别的和 make_session 建的一样。"""
    rng = np.random.default_rng(0)
    image = rng.integers(0, 256, size=(height, width, 3), dtype=np.uint8)
    config = make_session([ROUTE]).config
    return Session(config, build_settings({}), Devices(ArrayScreen(image), controller, None))


def test_capture_returns_usable_checker_for_the_peeked_image(make_session: SessionFactory) -> None:
    """capture 返回的 ImageChecker 里就是 pixel_peek 给的那张图。"""
    sw = make_session([RESEARCHER])
    image = capture(sw, "看研究员")
    assert is_researcher(image)


def test_capture_appends_frame_with_step_and_description(make_session: SessionFactory) -> None:
    """capture 往 frames 里加一条，带着当时的 step、传进去的说明和图片字节。"""
    sw = make_session([ROUTE])
    sw.step = "走路"
    before = time.time()
    capture(sw, "看路线")
    assert len(sw.frames) == 1
    frame = sw.frames[0]
    assert frame.step == "走路"
    assert frame.what == "看路线"
    assert frame.data == ROUTE
    assert before <= frame.time <= time.time()


def test_capture_stores_array_as_jpeg_bytes_decodable_to_the_same_size(
    make_session: SessionFactory, controller: Any
) -> None:
    """采集卡给的 1920x1080 数组：frames 里记的是 JPEG 字节，用 cv2.imdecode 解回来仍是 1920x1080；
    返回的 ImageChecker 里是原来的大小。
    """
    sw = make_array_session(make_session, controller, 1920, 1080)
    image = capture(sw, "采集卡的一帧")
    assert image.bgr.shape[:2] == (1080, 1920)
    data = sw.frames[0].data
    assert isinstance(data, bytes)
    decoded = cv2.imdecode(np.frombuffer(data, dtype=np.uint8), cv2.IMREAD_COLOR)
    assert decoded is not None
    assert decoded.shape[:2] == (1080, 1920)


def test_capture_raises_value_error_when_encoding_fails(
    make_session: SessionFactory, controller: Any, monkeypatch: pytest.MonkeyPatch
) -> None:
    """cv2.imencode 编码失败（返回 False）：抛 ValueError。"""
    monkeypatch.setattr("cv2.imencode", lambda ext, image, params: (False, None))
    sw = make_array_session(make_session, controller, 64, 36)
    with pytest.raises(ValueError, match="JPEG"):
        capture(sw, "编码失败")
