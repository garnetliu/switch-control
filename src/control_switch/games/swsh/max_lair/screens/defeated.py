"""Defeated：打输了。"""

from control_switch.clients import Screenshot, TextMatcher
from control_switch.games.swsh.screens import DialogBlackAll
from control_switch.screens import Screen


class Defeated(Screen):
    """黑屏上写着两行字，第二行是「被风刮到巢穴外了……」。倒下的次数用完、回合用完都是这一句。"""

    description = "「被风刮到巢穴外了」"
    TEXT = "巢穴外"

    def _check(self, screenshot: Screenshot) -> bool:
        # 没有对话框，字的位置和战斗里的文字第二行一样
        text = screenshot.read_text(DialogBlackAll.TEXT_AREAS[1], label=self.description)
        return self.TEXT in TextMatcher.normalize(text)
