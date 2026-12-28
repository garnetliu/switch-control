"""BlobFinder：在截图上找亮块。"""

import cv2
import numpy as np

from control_switch.clients import Screenshot
from control_switch.types import Rect

from ..types import Blob


class BlobFinder:
    """在截图的一块区域里找比背景亮的图案，量出每一块的位置、大小和形状，不管它是什么。"""

    # 数有几个角时，简化成多边形允许偏离周长的多少
    _CORNER_TOLERANCE = 0.06

    def __init__(self, area: Rect, min_brightness: int):
        """area: 找哪块区域。min_brightness: 灰度（0 到 255）不低于它的像素才算亮。"""
        self._area = area
        self._min_brightness = min_brightness

    def find(self, screenshot: Screenshot, *, label: str) -> list[Blob]:
        """亮的像素连成的每一块。label 写在判断什么，出错存图时写在区域旁边。"""
        gray = cv2.cvtColor(screenshot.crop(self._area, label), cv2.COLOR_BGR2GRAY)
        bright = cv2.inRange(gray, self._min_brightness, 255)
        contours, _ = cv2.findContours(bright, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_NONE)
        height, width = screenshot.bgr.shape[:2]
        # 和 crop 裁剪时一样取整，区域左上角在整张图上的像素位置
        (left, top), _ = self._area
        offset = (round(left * width), round(top * height))
        return [
            self._measure(contour, offset, (width, height))
            for contour in contours
            # 只有一个点、一条线的没有形状
            if cv2.contourArea(contour) > 0
        ]

    def _measure(self, contour: np.ndarray, offset: tuple[int, int], size: tuple[int, int]) -> Blob:
        """量一块的轮廓 contour。offset 是区域左上角的像素位置，size 是整张图的宽高。"""
        width, height = size
        x, y, w, h = cv2.boundingRect(contour)
        left, top = x + offset[0], y + offset[1]
        hull = cv2.convexHull(contour)
        tolerance = self._CORNER_TOLERANCE * cv2.arcLength(hull, True)
        return Blob(
            rect=((left / width, top / height), ((left + w) / width, (top + h) / height)),
            width=w / height,
            height=h / height,
            corners=len(cv2.approxPolyDP(hull, tolerance, True)),
            fill=cv2.contourArea(contour) / cv2.contourArea(hull),
        )
