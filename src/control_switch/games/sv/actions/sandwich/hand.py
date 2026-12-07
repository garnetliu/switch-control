"""做三明治时画面上的手：在画面里找到它，推摇杆把它移到指定的框里。"""

import logging
import math
import time
from functools import cache
from importlib.resources import files
from typing import Literal

import cv2
import numpy as np

from control_switch.actions import capture
from control_switch.actions.follow import push
from control_switch.games.sv.session import SvSession
from control_switch.types import Rect
from control_switch.verify import ImageChecker

from .view import FULL_SCREEN

# 手的两种样子：空手、抓着东西
HandKind = Literal["free", "grabbing"]


@cache
def hand_template(kind: HandKind) -> np.ndarray:
    """手的模板：白色的部分是 1，其余是 0。kind 是 "free"（空手）或 "grabbing"（抓着东西）。"""
    path = files("control_switch.games.sv") / "data" / f"sandwich_hand_{kind}.png"
    template = cv2.imread(str(path), cv2.IMREAD_GRAYSCALE)
    if template is None:
        raise RuntimeError(f"读不到手的模板 {path}")
    return (template > 0).astype(np.uint8)


def hand_in_image(image: ImageChecker, kind: HandKind, area: Rect) -> tuple[float, float] | None:
    """在 area 里找做三明治的手，返回手的中心（占画面宽高的比例）；没有返回 None。

    手是白色的、有黑边：找白色的连通区域，大小、宽高比、白色占外框的比例、形状都和模板差不多的就是手
    （上游 SandwichHandMatcher）。空手至少占画面的 0.00193，抓着东西的至少 0.00174；
    宽高比和白色比例的误差不超过 15%，和模板形状不一样的像素不超过 10%。
    """
    template = hand_template(kind)
    min_ratio = 0.00193 if kind == "free" else 0.00174
    image.mark(area, "三明治的手")
    bgr = image.bgr
    height, width = bgr.shape[:2]
    (left, top), (right, bottom) = area
    x0, y0 = round(left * width), round(top * height)
    x1, y1 = round(right * width), round(bottom * height)
    mask = cv2.inRange(bgr[y0:y1, x0:x1], (150, 150, 150), (255, 255, 255))
    count, labels, stats, centroids = cv2.connectedComponentsWithStats(mask, connectivity=8)
    template_aspect = template.shape[1] / template.shape[0]
    template_fill = float(template.mean())
    best: tuple[float, tuple[float, float]] | None = None
    for i in range(1, count):
        x, y, w, h, size = (int(value) for value in stats[i])
        if size < min_ratio * height * width:
            continue
        if abs(w / h / template_aspect - 1) > 0.15:
            continue
        if abs(size / (w * h) / template_fill - 1) > 0.15:
            continue
        piece = (labels[y : y + h, x : x + w] == i).astype(np.uint8)
        resized = cv2.resize(template, (w, h), interpolation=cv2.INTER_NEAREST)
        mismatch = float(np.abs(resized.astype(float) - piece.astype(float)).mean())
        if mismatch > 0.1:
            continue
        center = ((x0 + float(centroids[i][0])) / width, (y0 + float(centroids[i][1])) / height)
        if best is None or mismatch < best[0]:
            best = (mismatch, center)
    return None if best is None else best[1]


def is_plate_label_yellow(image: ImageChecker) -> bool:
    """盘子的标签是黄色：从盘子里抓着东西时标签会变黄，没抓着（盘子空了）不变。黄色至少占画面的 0.0000965。"""
    yellow = cv2.inRange(
        image.crop(((0.397, 0.268), (0.600, 0.312)), label="盘子标签"),
        (0, 161, 180),
        (100, 255, 255),
    )
    height, width = image.bgr.shape[:2]
    return int(np.count_nonzero(yellow)) >= 0.0000965 * height * width


def hand_box(location: tuple[float, float]) -> Rect:
    """以手的中心为中心、手那么大（宽 0.071、高 0.106）的框（上游 hand_location_to_box）。"""
    x, y = location
    return ((x - 0.0355, y - 0.053), (x + 0.0355, y + 0.053))


def expand_box(area: Rect) -> Rect:
    """把手的框往外扩，下一次在这里找手（上游 expand_box）：左上角往外扩 1.5 倍宽高，宽高变成 4 倍。"""
    (left, top), (right, bottom) = area
    width, height = right - left, bottom - top
    x = max(0.0, left - width * 1.5)
    y = max(0.0, top - height * 1.5)
    return ((x, y), (x + min(width * 4, 1.0 - x), y + min(height * 4, 1.0 - y)))


def find_hand(
    sw: SvSession, kind: HandKind, area: Rect, seconds: float
) -> tuple[tuple[float, float], ImageChecker] | None:
    """在 area 里找手，最多找 seconds 秒；area 里没有就再在整个画面里找一次。返回手的中心和那张截图。"""
    deadline = time.monotonic() + seconds
    while True:
        image = capture(sw, "找手")
        location = hand_in_image(image, kind, area)
        if location is None and area != FULL_SCREEN:
            location = hand_in_image(image, kind, FULL_SCREEN)
        if location is not None:
            return location, image
        if time.monotonic() >= deadline:
            return None
        time.sleep(sw.config.capture_interval)


def recover_hand(
    sw: SvSession, kind: HandKind, pressing_a: bool
) -> tuple[tuple[float, float], ImageChecker]:
    """5 秒没找到手：手可能在屏幕边上。往右下推到头（4 秒）再往左推一点（0.8 秒），每次推完等 0.8 秒，
    然后在整个画面里找 1 秒。找不到抛 RuntimeError。"""
    logging.info("没找到手，把它移到画面中间再在整个画面里找")
    for x, y, seconds in ((1.0, -1.0, 4.0), (-1.0, 0.0, 0.8)):
        push(sw, "LEFT", x, y, seconds)
        time.sleep(0.8)
    found = find_hand(sw, kind, FULL_SCREEN, 1.0)
    if found is None:
        raise RuntimeError(f"移到画面中间之后还是没找到{'抓着东西的' if pressing_a else ''}手")
    return found


def move_hand(
    sw: SvSession,
    kind: HandKind,
    pressing_a: bool,
    start: Rect,
    end: Rect,
    check_label: bool = False,
) -> tuple[Rect, bool]:
    """把手从 start 里移到 end（上游 move_sandwich_hand_and_check_if_plates_empty）。

    每一轮找到手的位置，按距离推一下摇杆（推 0.16 秒，推完等 0.08 秒）：按 16:9 算屏幕上的距离，
    4 格（宽度的 1/4）以内按距离推，再远满推；手的中心进了 end 的框就算到了，最多 120 秒。
    pressing_a 为真时一直按着 A，到了松开，等 0.1 秒让手把东西放下。check_label 为真时，到了的那一刻看盘子的标签是不是黄色。
    返回手最后所在的框，和盘子的标签是不是黄色（没看就是 False）。
    """
    target = ((end[0][0] + end[1][0]) / 2, (end[0][1] + end[1][1]) / 2)
    half_width = (end[1][0] - end[0][0]) / 2
    half_height = (end[1][1] - end[0][1]) / 2
    area = start
    deadline = time.monotonic() + 120.0
    if pressing_a:
        sw.controller.press("A")
    try:
        while True:
            found = find_hand(sw, kind, area, 5.0) or recover_hand(sw, kind, pressing_a)
            location, image = found
            box_around_hand = hand_box(location)
            area = expand_box(box_around_hand)
            dx, dy = target[0] - location[0], target[1] - location[1]
            if abs(dx) < half_width and abs(dy) < half_height:
                logging.info(f"手到了目标框里 {location}")
                return box_around_hand, check_label and is_plate_label_yellow(image)
            if time.monotonic() > deadline:
                raise TimeoutError("120 秒了，手还是没移到目标框里")
            real_x, real_y = dx * 16, dy * 9
            distance = math.hypot(real_x, real_y)
            strength = min(distance * 0.25, 1.0)
            push(sw, "LEFT", real_x * strength / distance, -real_y * strength / distance, 0.16)
            time.sleep(0.08)
    finally:
        if pressing_a:
            sw.controller.release("A")
            if kind == "grabbing":
                time.sleep(0.1)
