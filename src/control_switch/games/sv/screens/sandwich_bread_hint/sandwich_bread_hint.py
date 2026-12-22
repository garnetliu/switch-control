"""SandwichBreadHint：做三明治，馅料放完了，手抓着上面那片面包。"""

from pathlib import Path

from control_switch.clients import Screenshot, Template
from control_switch.screens import Screen
from control_switch.types import Rect


class SandwichBreadHint(Screen):
    """底部的提示是「A 加上面包」。最后一片馅料放下约 1.6 秒后出来，按 A 面包就放下去。

    提示的底框是半透明的，会透出盘子和桌布，所以只比「A」图标、读后面的字。
    """

    description = "做三明治加上面包"
    interval = 2.0
    # 「A」图标：模板是圆形图标本身，圆外面透明不比；找的范围比图标每边宽 4 像素（720p）
    ICON = Template(Path(__file__).with_name("add_bread_a.png"))
    ICON_AREA: Rect = ((580 / 1280, 677 / 720), (610 / 1280, 707 / 720))
    ICON_MIN_SCORE = 0.96
    # 「A」右边的字
    TEXT: Rect = ((622 / 1280, 679 / 720), (701 / 1280, 705 / 720))
    # 这个位置会出现的字，遇到新的直接加进来
    TEXTS = ("加上面包",)

    def _check(self, screenshot: Screenshot) -> bool:
        # 文字识别慢，放最后
        return (
            screenshot.similarity(self.ICON_AREA, self.ICON, label="底部提示的 A 图标")
            > self.ICON_MIN_SCORE
            and self._match_text(screenshot.read_text(self.TEXT, label="加上面包"), self.TEXTS)
            is not None
        )
