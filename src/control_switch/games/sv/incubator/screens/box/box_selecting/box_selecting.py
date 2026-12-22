"""BoxSelecting：盒子里的选择模式。"""

from pathlib import Path

from control_switch.clients import Screenshot, Template
from control_switch.types import Rect

from ..box import Box


class BoxSelecting(Box):
    """选择模式（按过减号、Y，或者拿起了宝可梦、持有物），光标停在有宝可梦或蛋的格子上：
    底栏只剩「＋ 显示宝可梦」和「B 返回」，「＋ 显示宝可梦」挪到「返回」左边。
    不在选择模式时，这个位置是「X 切换模式」。
    光标在空格上时没有「＋ 显示宝可梦」，认不出来。
    """

    description = "盒子的选择模式"
    # 从按下到认出来，减号、Y 最慢 0.37 秒，选「移动」拿起持有物最慢 0.6 秒。补按早了会多按一下，
    # 减号会退出选择模式。间隔从松开按键开始算，约在按下后 0.84 秒补按
    interval = 0.7
    # 「＋」图标：模板是圆形图标本身，圆外面透明不比；找的范围比图标每边宽 4 像素（720p）
    PLUS_ICON = Template(Path(__file__).with_name("box_show_plus.png"))
    PLUS_AREA: Rect = ((1054 / 1280, 677 / 720), (1084 / 1280, 707 / 720))
    PLUS_MIN_SCORE = 0.96
    # 「＋」右边的字
    SHOW: Rect = ((1081 / 1280, 679 / 720), (1173 / 1280, 705 / 720))
    # 这个位置会出现的字，遇到新的直接加进来
    SHOW_TEXTS = ("显示宝可梦",)

    def _check(self, screenshot: Screenshot) -> bool:
        # 先看图标：不是选择模式时不用再认盒子画面
        return (
            screenshot.similarity(self.PLUS_AREA, self.PLUS_ICON, label="底栏的＋图标")
            > self.PLUS_MIN_SCORE
            and super()._check(screenshot)
            and self._match_text(
                screenshot.read_text(self.SHOW, label="显示宝可梦"), self.SHOW_TEXTS
            )
            is not None
        )
