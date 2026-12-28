"""Lobby：组队页面。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect


class Lobby(Screen):
    """组队页面，左上角的标题是「极巨大冒险」。不管有没有对话框、菜单选着哪一项。"""

    description = "组队页面"
    TITLE: Rect = ((20 / 1280, 30 / 720), (400 / 1280, 92 / 720))
    TITLE_TEXT = "极巨大冒险"
    # 按键之后画面要变一会儿，太快补按会按到下一个画面上。最慢 0.7 秒
    interval = 2.0

    def _check(self, screenshot: Screenshot) -> bool:
        text = screenshot.read_text(self.TITLE, label="组队页面的标题")
        return self._match_text(text, (self.TITLE_TEXT,)) is not None
