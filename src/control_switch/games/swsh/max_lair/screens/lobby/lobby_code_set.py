"""LobbyCodeSet：设好了组队密码。"""

import re

from control_switch.clients import Screenshot
from control_switch.types import Rect

from .lobby_start import LobbyStart


class LobbyCodeSet(LobbyStart):
    """还没开始组队，右上角的密码是 code。"""

    CODE: Rect = ((1040 / 1280, 25 / 720), (1250 / 1280, 60 / 720))

    def __init__(self, code: str) -> None:
        super().__init__()
        self._code = code
        self.description = f"组队密码是 {code}"

    def _check(self, screenshot: Screenshot) -> bool:
        if not super()._check(screenshot):
            return False
        return re.sub(r"\D", "", screenshot.read_text(self.CODE, label="组队密码")) == self._code
