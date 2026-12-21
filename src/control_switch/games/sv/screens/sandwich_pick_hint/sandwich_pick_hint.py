"""SandwichPickHint：做三明治，面包放好了，要插签子。"""

from pathlib import Path

from control_switch.clients import Screenshot, Template
from control_switch.screens import Screen
from control_switch.types import Rect


class SandwichPickHint(Screen):
    """底部的提示是「A 插三明治签」。按 A 插好之后自己放吃的动画，最后出结果画面。"""

    description = "做三明治插签子"
    # 底部的提示：模板在截图上 ((566, 677), (714, 707))（720p），每边放宽 6 像素找
    HINT = Template(Path(__file__).with_name("sandwich_pick_hint.png"))
    HINT_AREA: Rect = ((560 / 1280, 671 / 720), (720 / 1280, 713 / 720))
    MIN_SIMILARITY = 0.93
    interval = 2.0

    def _check(self, screenshot: Screenshot) -> bool:
        return (
            screenshot.similarity(self.HINT_AREA, self.HINT, label="底部的提示")
            >= self.MIN_SIMILARITY
        )
