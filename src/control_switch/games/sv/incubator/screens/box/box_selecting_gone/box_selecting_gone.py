"""BoxSelectingGone：退出了盒子的选择模式。"""

from pathlib import Path

from control_switch.clients import Screenshot, Template
from control_switch.types import Rect

from ..box import Box


class BoxSelectingGone(Box):
    """底栏「返回」左边又是「X 切换模式」了，选择模式里没有它。"""

    description = "退出盒子的选择模式"
    # 从按下 A 到认出来，放宝可梦 0.37～0.49 秒，放持有物最慢 0.64 秒。补按早了会多按一下 A，
    # 打开宝可梦的操作菜单。间隔从松开 A 开始算，约在按下后 0.84 秒补按
    interval = 0.7
    # 「X」图标：模板是圆形图标本身，圆外面透明不比；找的范围比图标每边宽 4 像素（720p）。
    # 比左上角的 X 图标小一点，不能共用模板
    SWITCH_ICON = Template(Path(__file__).with_name("box_switch_mode_x.png"))
    SWITCH_AREA: Rect = ((1072 / 1280, 677 / 720), (1102 / 1280, 707 / 720))
    SWITCH_MIN_SCORE = 0.96
    # 「X」右边的字
    SWITCH: Rect = ((1099 / 1280, 679 / 720), (1171 / 1280, 705 / 720))
    # 这个位置会出现的字，遇到新的直接加进来
    SWITCH_TEXTS = ("切换模式",)

    def _check(self, screenshot: Screenshot) -> bool:
        # 先看图标：还在选择模式时不用再认盒子画面
        return (
            screenshot.similarity(self.SWITCH_AREA, self.SWITCH_ICON, label="底栏的 X 图标")
            > self.SWITCH_MIN_SCORE
            and super()._check(screenshot)
            and self._match_text(
                screenshot.read_text(self.SWITCH, label="切换模式"), self.SWITCH_TEXTS
            )
            is not None
        )
