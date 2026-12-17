"""Overworld：野外，可以操作。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Circle, Rect

from .dialog import Dialog


class Overworld(Screen):
    """野外：右下角小地图圆心是人位置的亮黄色圆点，小地图的外圈是一个完整的圆，并且没有对话框。

    主菜单、野餐、篮子、盒子、地图、战斗都没有这样的外圈和圆点。
    弹着对话框时小地图还在，但人动不了，不算野外。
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
    # 找外圈的区域：小地图外圈外面再留十几个像素（720p）
    MAP_AREA: Rect = ((0.8203, 0.6806), (0.9922, 0.9861))
    # 小地图外圈：720p 上圆心 (1160, 599.5)、半径 88 个像素
    RING: Circle = ((0.90625, 0.8326), 0.1222)
    # 半径可以差 4 个像素，圆心可以偏 4 个像素（720p）
    RING_RADIUS_TOLERANCE = 4 / 720
    RING_CENTER_TOLERANCE = 4 / 720
    # 外圈要多完整。实测野外 0.70 到 0.95（0.70 是宝可梦图标挡住外圈一段的），别的画面 0.30 也找不到
    RING_MIN_PERFECTNESS = 0.5

    def _check(self, screenshot: Screenshot) -> bool:
        if (
            screenshot.color_ratio(self.DOT, (20, 150, 245), (35, 255, 255), label="小地图圆点")
            <= self.DOT_MIN
        ):
            return False
        return screenshot.has_circle(
            self.MAP_AREA,
            self.RING,
            radius_tolerance=self.RING_RADIUS_TOLERANCE,
            center_tolerance=self.RING_CENTER_TOLERANCE,
            min_perfectness=self.RING_MIN_PERFECTNESS,
            label="小地图外圈",
        ) and not Dialog().matches(screenshot)
