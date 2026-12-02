"""看画面：截图、出错时存图、等到画面出现、一直按到画面出现、读到稳定的结果。"""

import logging
import time
from collections.abc import Callable
from pathlib import Path
from typing import TypeVar

import cv2
import numpy as np

from control_switch.session import Frame, Session
from control_switch.verify import ImageChecker

T = TypeVar("T")


def capture(sw: Session, what: str) -> ImageChecker:
    """截一张当前画面，记在内存里（sw.frames），不写文件。what 是这张图在看什么。

    出错时入口用 save_frames 把这一局记下的图都写进日志目录；
    没出错就在新的一局开始时用 sw.frames.clear() 丢掉。

    采集卡的帧是 1080p 的 BGR 数组，一张 6 MB，一秒能读几十张，原样记着一分钟就是十几 GB
    （真机上系统报过内存不足），所以压成 JPEG 再记；还只留最近 5000 张，等得再久内存也不会一直涨。
    """
    max_frames = 5000
    data = sw.pixel_peek()
    image = ImageChecker(data)
    if not isinstance(data, bytes):
        ok, encoded = cv2.imencode(".jpg", data, [cv2.IMWRITE_JPEG_QUALITY, 80])
        if not ok:
            raise ValueError("截图压成 JPEG 失败")
        data = encoded.tobytes()
    sw.frames.append(Frame(time.time(), sw.step, what, data, image.rects))
    del sw.frames[:-max_frames]
    return image


def save_frames(sw: Session) -> list[Path]:
    """把内存里这一局的截图按顺序写进 failed_dir/这一次的时间/，返回写下的文件。

    文件名是「序号-时分秒-步骤-在看什么」。这张图上检查过的区域用红框画出来；
    没检查过区域的 JPEG 字节原样写。
    """
    directory = sw.config.failed_dir / time.strftime("%Y%m%d-%H%M%S")
    directory.mkdir(parents=True, exist_ok=True)
    paths = []
    for index, frame in enumerate(sw.frames):
        stamp = time.strftime("%H%M%S", time.localtime(frame.time))
        what = frame.what.replace("/", "_")
        path = directory / f"{index:04d}-{stamp}-{frame.step}-{what}.jpg"
        if isinstance(frame.data, bytes) and not frame.rects:
            path.write_bytes(frame.data)
        elif not cv2.imwrite(str(path), _draw_rects(frame)):
            raise OSError(f"无法写入图片：{path}")
        paths.append(path)
    logging.warning(f"这一局的 {len(paths)} 张截图存在 {directory}")
    return paths


def _draw_rects(frame: Frame) -> np.ndarray:
    """把截图上检查过的区域用红框画出来，返回画好的图。"""
    if isinstance(frame.data, bytes):
        decoded = cv2.imdecode(np.frombuffer(frame.data, np.uint8), cv2.IMREAD_COLOR)
        if decoded is None:
            raise ValueError("截图解码失败")
        image = np.asarray(decoded)
    else:
        image = np.array(frame.data)
    height, width = image.shape[:2]
    for (left, top), (right, bottom) in frame.rects:
        cv2.rectangle(
            image,
            (round(left * width), round(top * height)),
            (round(right * width), round(bottom * height)),
            (0, 0, 255),
            2,
        )
    return image


def wait_until(
    sw: Session,
    condition: Callable[[ImageChecker], bool],
    what: str,
    interval: float = 0.0,
    timeout: float = 60.0,
) -> ImageChecker:
    """一直截图，直到 condition(截图) 为真，返回那张截图。

    timeout: 最多等几秒，超时抛 TimeoutError。
    what: 在等什么，写进超时的报错里。
    interval: 两次截图之间等几秒。
    """
    deadline = time.monotonic() + timeout
    while True:
        image = capture(sw, what)
        if condition(image):
            return image
        if time.monotonic() >= deadline:
            raise TimeoutError(f"等了 {timeout} 秒，画面一直没有出现：{what}")
        time.sleep(interval)


def press_until(
    sw: Session,
    action: Callable[[], None],
    condition: Callable[[ImageChecker], bool],
    what: str,
    interval: float = 0.3,
    timeout: float = 60.0,
) -> ImageChecker:
    """一直做 action（按键、推摇杆），直到 condition(截图) 为真，返回那张截图。

    先做一次再看画面；做完之后 interval 秒里一直看画面，满足就返回，没满足就再做一次。
    timeout: 最多等几秒，超时抛 TimeoutError。
    what: 在等什么，写进超时的报错里。
    interval: 做完一次之后，最多看几秒画面再做下一次。
    """
    deadline = time.monotonic() + timeout
    while True:
        action()
        image = capture(sw, what)
        if condition(image):
            logging.debug(what)
            return image
        if time.monotonic() >= deadline:
            raise TimeoutError(f"等了 {timeout} 秒，画面一直没有出现：{what}")
        # 到了总超时就不再看了，不然会比 timeout 多等一整个 interval
        retry_at = min(time.monotonic() + interval, deadline)
        while time.monotonic() < retry_at:
            image = capture(sw, what)
            if condition(image):
                logging.debug(what)
                return image


def read_stable(
    sw: Session,
    read: Callable[[ImageChecker], T | None],
    what: str,
    timeout: float = 60.0,
) -> T:
    """一直截图读，直到同一个不是 None 的结果连着读到至少 3 次、并且保持了 0.4 秒，返回它。

    画面刚变的时候（比如盒子光标刚移到一格，右边的面板还没换）只看一帧会读到上一个画面的内容。
    只数次数不够：采集卡一秒能读几十次，同一帧还会读到两次，3 次连 0.1 秒都不到
    （真机上开盒子淡入的那几帧就读出了盒子编号）；botbase 一秒 7 帧左右，3 次大约 0.4 秒。
    等了 timeout 秒还没稳定抛 TimeoutError。
    """
    times = 3
    hold = 0.4
    deadline = time.monotonic() + timeout
    value: T | None = None
    count = 0
    since = 0.0
    while True:
        current = read(capture(sw, what))
        now = time.monotonic()
        if current is None or current != value:
            value, count, since = current, 1, now
        else:
            count += 1
        if value is not None and count >= times and now - since >= hold:
            return value
        if now >= deadline:
            raise TimeoutError(f"等了 {timeout} 秒，读到的一直不稳定：{what}")
