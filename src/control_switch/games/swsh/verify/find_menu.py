"""剑盾的菜单画面：菜单是画面右侧的白色框，选中项是深色底。只看一张截图。"""

from collections.abc import Sequence

import cv2
import numpy as np

from control_switch.types import Rect
from control_switch.verify import ImageChecker


def find_menu(
    image: ImageChecker, area: Rect, *, label: str
) -> tuple[Rect, list[tuple[str, Rect]]] | None:
    """在 area 里找菜单，返回菜单外框和里面每一行选项（文字，位置）；找不到返回 None。

    菜单是画面右侧的白色框：在 area 里找最大的白色连通区域。
    """
    height, width = image.bgr.shape[:2]
    (left, top), _ = area
    x0, y0 = round(left * width), round(top * height)
    mask = cv2.inRange(image.crop(area, "hsv", label=label), (0, 0, 220), (180, 30, 255))
    # 文字是深色的，会把白底分开；闭运算把文字的空洞填掉，留下整块菜单。
    # 闭运算的大小是画面高度的 0.023（1080 行的画面上是 25 像素）
    size = max(round(height * 0.023), 3)
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, np.ones((size, size), np.uint8))
    contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if not contours:
        return None
    x, y, w, h = max((cv2.boundingRect(c) for c in contours), key=lambda r: r[2] * r[3])
    menu = (
        ((x0 + x) / width, (y0 + y) / height),
        ((x0 + x + w) / width, (y0 + y + h) / height),
    )
    return menu, image.text_lines(menu, label=label)


def selected(image: ImageChecker, rects: Sequence[Rect], *, label: str) -> int:
    """多个选项里，当前选中的是第几个（从 0 开始）。

    选中项是深色底，其他是白底，所以取平均亮度最低的那个区域。
    没有哪一项明显更暗时返回 -1。
    """
    min_highlight_gap = 40
    brightness = [image.brightness(rect, label=label) for rect in rects]
    darkest = int(np.argmin(brightness))
    others = [b for i, b in enumerate(brightness) if i != darkest]
    if not others or min(others) - brightness[darkest] < min_highlight_gap:
        return -1
    return darkest
