"""LobbyCodeMenu：问要不要用输入的密码。"""

from control_switch.clients import Screenshot
from control_switch.games.swsh.screens import DialogBlackNarrow

from ..dialog_side_menu import DialogSideMenu


class LobbyCodeMenu(DialogBlackNarrow, DialogSideMenu):
    """「确定要使用 1234 5678 作为密码吗？」，密码是 code。"""

    ITEMS = 2
    # 键盘收起来要一会儿，太快补按会按到组队页面上。最慢 0.96 秒
    interval = 1

    def __init__(self, code: str) -> None:
        super().__init__()
        self.TEXTS = (f"确定要使用{code}",)
        self.description = f"问要不要用 {code} 作为密码"

    def _check(self, screenshot: Screenshot) -> bool:
        return self._has_menu(screenshot) and self._has_dialog(screenshot)
