"""ResearcherMenu：和研究员说话时的菜单，选着「现在就出发」。"""

from control_switch.clients import Screenshot
from control_switch.games.swsh.screens import DialogMenu, DialogWhite
from control_switch.types import Rect


class ResearcherMenu(DialogWhite, DialogMenu):
    """研究员问要不要出发，白色对话框上面的菜单刚出来时箭头在第一项「现在就出发」上。"""

    description = "研究员的菜单"
    ITEMS = 3
    # 箭头左右晃，实测占 x 849～889、y 427～465（720p），四周留 4 到 6 像素
    FIRST_ARROW: Rect = ((844 / 1280, 423 / 720), (895 / 1280, 469 / 720))
    FIRST_TEXT: Rect = ((877 / 1280, 428 / 720), (1043 / 1280, 464 / 720))
    ROW_HEIGHT = 40 / 720
    SELECTED_TEXT = "现在就出发"

    def _check(self, screenshot: Screenshot) -> bool:
        if not super()._check(screenshot):
            return False
        return self._match_text(self._selected_text(screenshot), (self.SELECTED_TEXT,)) is not None
