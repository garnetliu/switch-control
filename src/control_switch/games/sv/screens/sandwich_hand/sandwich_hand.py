"""SandwichHand：做三明治时画面上的手。"""

from pathlib import Path

from control_switch.clients import Screenshot, Template
from control_switch.screens import Screen
from control_switch.types import Point, Rect


class SandwichHand(Screen):
    """做三明治的画面上找得到手：张开的手，或者抓着东西的手（grabbing）。找到时手的中心记在 position。

    手是白色带黑边，按白色（S 30 以下、V 230 以上）取出轮廓，和同一个文件夹里手的 PNG 比形状。
    面包上的芝士、桌布的花纹不够白，不会连到手上。只能在做三明治的画面上用：
    自由模式右上角「自由发挥吧！」的白字和抓着的手比得很像。
    """

    # 找手的区域：底部的按键提示不算
    AREA: Rect = ((0.0, 0.0), (1.0, 0.93))
    # 手的面积（占画面高度平方的比例）：模板的 0.7 到 1.5 倍
    FREE_SIZE = (0.0035, 0.0074)
    GRABBING_SIZE = (0.0031, 0.0067)
    MAX_DIFFERENCE = 0.1
    # 手的形状：黑底白图
    FREE_SHAPE = Template(Path(__file__).with_name("hand_free.png"))
    GRABBING_SHAPE = Template(Path(__file__).with_name("hand_grabbing.png"))
    timeout = 10.0
    # 选好签子按 A 之后约 7 秒才出现手
    interval = 10.0

    def __init__(self, grabbing: bool) -> None:
        super().__init__()
        self.grabbing = grabbing
        self.description = "做三明治抓着东西的手" if grabbing else "做三明治张开的手"
        # 最近一次找到的手的中心
        self.position: Point | None = None

    def locate(self, screenshot: Screenshot) -> Point | None:
        """手的中心（比例坐标），找不到返回 None。"""
        closest = screenshot.closest_shape(
            self.AREA,
            (0, 0, 230),
            (180, 30, 255),
            self.GRABBING_SHAPE if self.grabbing else self.FREE_SHAPE,
            size=self.GRABBING_SIZE if self.grabbing else self.FREE_SIZE,
            label=self.description,
        )
        if closest is None or closest[0] > self.MAX_DIFFERENCE:
            return None
        return closest[1]

    def _check(self, screenshot: Screenshot) -> bool:
        self.position = self.locate(screenshot)
        return self.position is not None
