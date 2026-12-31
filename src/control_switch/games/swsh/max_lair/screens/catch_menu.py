"""CatchMenu：打赢之后问抓不抓。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect


class CatchMenu(Screen):
    """画面右下角的「捕捉 / 不捕捉」，刚出来时选着「捕捉」。"""

    description = "「捕捉 / 不捕捉」"
    # Battle 里排在第一个，等多久按它算：从出完招等到下一句，要等四个人都选好
    timeout = 50.0
    CATCH: Rect = ((0.82, 0.835), (0.99, 0.905))
    CATCH_TEXT = "捕捉"

    def _check(self, screenshot: Screenshot) -> bool:
        text = screenshot.read_text(self.CATCH, label=self.description)
        return self._match_text(text, (self.CATCH_TEXT,)) is not None
