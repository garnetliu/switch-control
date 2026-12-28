"""整个包共用的类型：画面上的区域、点、线段、圆、颜色、一张画面、手柄的按键名和摇杆名、截图上检查过的区域。"""

from typing import Literal, NamedTuple

import numpy as np

# 区域，比例坐标 ((左, 上), (右, 下))
Rect = tuple[tuple[float, float], tuple[float, float]]
# 点，比例坐标 (x, y)
Point = tuple[float, float]
# 线段，比例坐标 (一头, 另一头)
Line = tuple[Point, Point]
# 圆：(圆心, 半径)，半径是占画面高度的比例
Circle = tuple[Point, float]
# 颜色，OpenCV 的 HSV：H 取 0 到 180，S、V 取 0 到 255
Hsv = tuple[int, int, int]
# 一张画面：botbase 给的是 JPEG 字节；采集卡给的是读到的那一帧（BGR 数组），不编码
Picture = bytes | np.ndarray
# 手柄的按键名（D 开头的四个是十字键）和摇杆名，全包只在这里写一次
Button = Literal[
    "A", "B", "X", "Y", "L", "R", "ZL", "ZR",
    "PLUS", "MINUS", "LSTICK", "RSTICK", "HOME", "CAPTURE",
    "DUP", "DDOWN", "DLEFT", "DRIGHT",
]  # fmt: skip
Side = Literal["LEFT", "RIGHT"]


class Mark(NamedTuple):
    """截图上检查过的一个区域：rect 是区域，label 是这次检查在判断什么，出错存图时写在框旁边。"""

    rect: Rect
    label: str
