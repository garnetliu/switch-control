"""ResearcherMenu：和研究员说话时的菜单，选着「现在就出发」。"""

from control_switch.clients import Screenshot
from control_switch.games.swsh.screens import DialogWhite

from .dialog_side_menu import DialogSideMenu


class ResearcherMenu(DialogWhite, DialogSideMenu):
    """研究员问要不要出发，白色对话框上面的菜单刚出来时箭头在第一项「现在就出发」上。"""

    description = "研究员的菜单"
    ITEMS = 3
    SELECTED_TEXT = "现在就出发"

    def _check(self, screenshot: Screenshot) -> bool:
        if not (self._has_menu(screenshot) and self._has_dialog(screenshot)):
            return False
        return self._match_text(self._selected_text(screenshot), (self.SELECTED_TEXT,)) is not None
