"""control_switch.actions.screen：截图、等画面、一直做动作到画面出现、存图。"""

import re
import time
from collections.abc import Callable
from pathlib import Path
from typing import Any

import cv2
import numpy as np
import pytest

from control_switch.actions.screen import capture, press_until, save_frames, wait_until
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


def never(image: ImageChecker) -> bool:
    return False


def always(image: ImageChecker) -> bool:
    return True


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
    monkeypatch.setattr(
        "control_switch.actions.screen.cv2.imencode", lambda ext, image, params: (False, None)
    )
    sw = make_array_session(make_session, controller, 64, 36)
    with pytest.raises(ValueError, match="JPEG"):
        capture(sw, "编码失败")


def test_wait_until_returns_immediately_when_first_image_matches(
    make_session: SessionFactory,
) -> None:
    """条件第一次就满足时立刻返回，只截了一张图。"""
    sw = make_session([RESEARCHER])
    image = wait_until(sw, always, "马上就有", timeout=1.0)
    assert is_researcher(image)
    assert len(sw.frames) == 1


def test_wait_until_returns_the_third_image_when_only_third_matches(
    make_session: SessionFactory,
) -> None:
    """第 3 张图才满足时，返回的是第 3 张，一共截了 3 张。"""
    sw = make_session([ROUTE, ROUTE, RESEARCHER])
    image = wait_until(sw, is_researcher, "第三张", timeout=1.0)
    assert is_researcher(image)
    assert len(sw.frames) == 3
    assert sw.frames[-1].data == RESEARCHER


def test_wait_until_raises_timeout_error_with_description(make_session: SessionFactory) -> None:
    """条件一直不满足时抛 TimeoutError，报错里有传进去的说明。"""
    sw = make_session([ROUTE])
    with pytest.raises(TimeoutError, match="永远等不到的画面"):
        wait_until(sw, never, "永远等不到的画面", timeout=0.2)


def test_press_until_returns_after_action_done_at_least_once(make_session: SessionFactory) -> None:
    """动作做了一次之后条件满足，返回那张图；条件在动作之前不满足。"""
    sw = make_session([ROUTE])
    calls: list[int] = []

    def action() -> None:
        calls.append(1)

    image = press_until(sw, action, lambda _: len(calls) >= 1, "做一次就行", interval=0.0)
    assert calls == [1]
    assert not is_researcher(image)


def test_press_until_acts_once_before_looking_even_when_already_satisfied(
    make_session: SessionFactory,
) -> None:
    """先做一次动作再看画面：条件一开始就满足，动作也做了一次，只做一次。"""
    sw = make_session([ROUTE])
    calls: list[int] = []
    press_until(sw, lambda: calls.append(1), always, "已经满足", interval=0.0)
    assert calls == [1]


def test_press_until_raises_timeout_error_when_never_satisfied(
    make_session: SessionFactory,
) -> None:
    """条件一直不满足时，动作做了不止一次，最后抛 TimeoutError，报错里有说明。"""
    sw = make_session([ROUTE])
    calls: list[int] = []
    with pytest.raises(TimeoutError, match="一直没反应"):
        press_until(
            sw,
            lambda: calls.append(1),
            never,
            "一直没反应",
            interval=0.05,
            timeout=0.3,
        )
    assert len(calls) > 1


def test_save_frames_writes_one_file_per_frame(make_session: SessionFactory) -> None:
    """写出的文件数和 frames 一样，内容和每一帧的图片字节一致，返回的路径就是这些文件。"""
    sw = make_session([ROUTE, RESEARCHER])
    capture(sw, "第一张")
    capture(sw, "第二张")
    paths = save_frames(sw)
    assert len(paths) == len(sw.frames) == 2
    assert [path.read_bytes() for path in paths] == [frame.data for frame in sw.frames]
    assert all(path.parent.parent == sw.config.failed_dir for path in paths)
    assert len(list(sw.config.failed_dir.rglob("*.jpg"))) == 2


def test_save_frames_names_files_by_index_time_step_and_what(make_session: SessionFactory) -> None:
    """文件名是「序号-时分秒-步骤-说明.jpg」，说明里的 / 换成了 _。"""
    sw = make_session([ROUTE])
    sw.step = "找路"
    capture(sw, "左/右")
    sw.step = "走路"
    capture(sw, "没有斜杠")
    paths = save_frames(sw)
    stamps = [time.strftime("%H%M%S", time.localtime(frame.time)) for frame in sw.frames]
    assert [path.name for path in paths] == [
        f"0000-{stamps[0]}-找路-左_右.jpg",
        f"0001-{stamps[1]}-走路-没有斜杠.jpg",
    ]
    assert re.fullmatch(r"\d{8}-\d{6}", paths[0].parent.name)


def test_save_frames_with_no_frames_writes_nothing(make_session: SessionFactory) -> None:
    """frames 是空的时返回空列表，不写文件。"""
    sw = make_session([ROUTE])
    assert save_frames(sw) == []
    assert list(sw.config.failed_dir.rglob("*.jpg")) == []


def test_press_until_raises_timeout_error_at_timeout_even_when_interval_is_longer(
    make_session: SessionFactory,
) -> None:
    """防的是：做完一次动作后的 interval 秒里不检查总超时，比 timeout 多等了一整个 interval。

    文档写的是「timeout: 最多等几秒，超时抛 TimeoutError」，报错里也写「等了 timeout 秒」。
    这里 timeout 是 0.2 秒、interval 是 3 秒：应该在 timeout 附近抛错，而不是等满 3 秒。
    """
    sw = make_session([ROUTE])
    start = time.monotonic()
    with pytest.raises(TimeoutError, match="等了 0.2 秒"):
        press_until(sw, lambda: None, never, "等不到", interval=3.0, timeout=0.2)
    elapsed = time.monotonic() - start
    assert elapsed < 1.5, f"timeout 是 0.2 秒，实际等了 {elapsed:.2f} 秒"
