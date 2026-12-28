"""Overworld：野外，可以操作。"""

import cv2
import numpy as np

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Hsv, Point, Rect


class Overworld(Screen):
    """野外：右下角有小地图。小地图圆心有人位置的黄色圆点，外圈上青、绿、黄、红四种颜色至少有三种。

    小地图跟着镜头转，圆点一直在圆心；外圈的色段跟着镜头转，所以只看每种颜色在圈上占多少，不看在哪。
    只看一种颜色不行：盒子画面那里是青色，野餐画面是绿色，沙漠地形孵化动画时整片地面都是土黄色。
    """

    description = "野外"
    # 进游戏读档最多等几秒
    timeout = 120.0
    # 按 B 退回野外：关菜单、关对话框的动画最多几秒
    interval = 1.5
    # 人位置的黄色圆点（720p 下圆心 (1160, 598) 上下左右 6 像素），黄色占比超过 DOT_MIN。
    # 亮度下限 245：画面完全亮起来时圆点亮度是 252 到 255，飞行落地、读档后画面从黑慢慢变亮，
    # 没亮完时人还不能动，不算野外。实测野外 0.95 以上，别的画面都不到 0.02
    DOT: Rect = ((0.9016, 0.8222), (0.9109, 0.8389))
    DOT_MIN = 0.8
    # 小地图外圈的圆心和两个半径（占画面高度的比例）：正好落在外圈的彩色弧线上，取两圈防止偏一两个像素
    RING_CENTER: Point = (0.90625, 0.8333)
    RING_RADII = (0.124, 0.128)
    # 青、绿、黄、红，每种可以有几段 HSV 范围；红色的 H 跨在 0 和 180 两头，分两段
    RING_COLORS: tuple[tuple[tuple[Hsv, Hsv], ...], ...] = (
        (((80, 100, 150), (105, 255, 255)),),
        (((40, 100, 150), (80, 255, 255)),),
        (((20, 100, 150), (35, 255, 255)),),
        (((0, 80, 150), (10, 255, 255)), ((170, 80, 150), (180, 255, 255))),
    )
    # 至少 RING_COLORS_MIN 种颜色在圈上各占 RING_COLOR_MIN 以上：小地图上宝可梦的图标会挡住外圈的一段，
    # 挡住的那种颜色会不够（实测绿色被咕咕、斯魔茶的图标挡到只剩 6.5%）
    RING_COLOR_MIN = 0.1
    RING_COLORS_MIN = 3

    def _ring_hsv(self, screenshot: Screenshot) -> np.ndarray:
        """两圈上各均匀取 360 个点，返回这些点的 HSV（1 行的图）。"""
        height, width = screenshot.bgr.shape[:2]
        center_x, center_y = self.RING_CENTER[0] * width, self.RING_CENTER[1] * height
        angles = np.linspace(0, 2 * np.pi, 360, endpoint=False)
        points = []
        for radius in self.RING_RADII:
            xs = np.clip((center_x + radius * height * np.cos(angles)).astype(int), 0, width - 1)
            ys = np.clip((center_y + radius * height * np.sin(angles)).astype(int), 0, height - 1)
            points.append(screenshot.bgr[ys, xs])
        return cv2.cvtColor(np.concatenate(points)[np.newaxis], cv2.COLOR_BGR2HSV)

    def _check(self, screenshot: Screenshot) -> bool:
        if (
            screenshot.color_ratio(self.DOT, (20, 150, 245), (35, 255, 255), label="小地图圆点")
            <= self.DOT_MIN
        ):
            return False
        hsv = self._ring_hsv(screenshot)
        enough = sum(
            float(
                np.mean(np.any([cv2.inRange(hsv, low, high) > 0 for low, high in ranges], axis=0))
            )
            >= self.RING_COLOR_MIN
            for ranges in self.RING_COLORS
        )
        return enough >= self.RING_COLORS_MIN
