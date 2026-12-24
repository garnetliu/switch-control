"""Researcher：站在研究员面前，还没说话。"""

from pathlib import Path

from control_switch.clients import Screenshot, Template
from control_switch.screens import Screen
from control_switch.types import Rect


class Researcher(Screen):
    """可以走动的时候，左下角有 Y 通信的图标。只看图标，不看面前是不是研究员，要说话才能确认。"""

    description = "站在研究员面前"
    # 图标外面是透明的，不比
    ICON = Template(Path(__file__).with_name("internet_menu_icon.png"))
    # 图标实测占 x 0～74、y 649～720（720p），右边和上边留 6 像素
    ICON_AREA: Rect = ((0.0, 643 / 720), (80 / 1280, 1.0))
    # 站着的时候 0.99 以上；刚开口说话、图标正在缩小时 0.947，别的画面不到 0.87
    ICON_MIN_SCORE = 0.96

    def _check(self, screenshot: Screenshot) -> bool:
        score = screenshot.similarity(self.ICON_AREA, self.ICON, label="Y 通信的图标")
        return score >= self.ICON_MIN_SCORE
