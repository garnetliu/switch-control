"""SandwichBreadHint：做三明治，馅料放完了，手抓着上面那片面包。"""

from pathlib import Path

from control_switch.clients import Screenshot, Template
from control_switch.screens import Screen
from control_switch.types import Rect


class SandwichBreadHint(Screen):
    """底部的提示是「A 加上面包」。最后一片馅料放下约 1.6 秒后出来，按 A 面包就放下去。"""

    description = "做三明治加上面包"
    # 底部的提示：模板在截图上 ((566, 677), (714, 707))（720p），每边放宽 6 像素找
    HINT = Template(Path(__file__).with_name("sandwich_bread_hint.png"))
    HINT_AREA: Rect = ((560 / 1280, 671 / 720), (720 / 1280, 713 / 720))
    MIN_SIMILARITY = 0.93
    interval = 2.0

    def _check(self, screenshot: Screenshot) -> bool:
        return (
            screenshot.similarity(self.HINT_AREA, self.HINT, label="底部的提示")
            >= self.MIN_SIMILARITY
        )
