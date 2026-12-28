"""SandwichHand：做三明治时画面上的手。"""

from pathlib import Path

from control_switch.clients import Screenshot, Template
from control_switch.screens import Screen
from control_switch.types import Point, Rect


class SandwichHand(Screen):
    """做三明治的画面上找得到手：张开的手，或者抓着东西的手（grabbing）。找到时手的中心记在 position。

    用同一个文件夹里张开、抓着两张手的模板（白色和黑边，外面透明）在 AREA 里找，
    自己那张的分数到 MIN_SCORE、并且比另一张高才算：张开的手拿抓着的模板比也有 0.96 左右。
    手刚出现时有半透明、放大的动画，那几张分数不到 MIN_SCORE。
    """

    # 找手的区域：左右到盘子边往里一点，上面到放馅料的木盘顶上，下面到面包往下一点
    AREA: Rect = ((0.312, 0.074), (0.688, 0.741))
    MIN_SCORE = 0.95
    FREE = Template(Path(__file__).with_name("hand_free.png"))
    GRABBING = Template(Path(__file__).with_name("hand_grabbing.png"))
    timeout = 10.0
    # 选好签子按 A 之后约 7 秒才出现手
    interval = 10.0

    def __init__(self, grabbing: bool) -> None:
        super().__init__()
        self.grabbing = grabbing
        self.description = "做三明治抓着东西的手" if grabbing else "做三明治张开的手"
        # 最近一次找到的手的中心
        self.position: Point | None = None

    def _check(self, screenshot: Screenshot) -> bool:
        own, other = (self.GRABBING, self.FREE) if self.grabbing else (self.FREE, self.GRABBING)
        found = screenshot.best_match(self.AREA, own, label=self.description)
        other_score = screenshot.similarity(self.AREA, other, label=self.description)
        if found is None or found[0] < self.MIN_SCORE or found[0] <= other_score:
            self.position = None
            return False
        self.position = found[1]
        return True
