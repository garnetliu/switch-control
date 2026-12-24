"""SelectPokemonMenu：打完一局，选一只抓到的宝可梦带走。"""

from control_switch.clients import Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect


class SelectPokemonMenu(Screen):
    """右上方写着「选1只要带回去的宝可梦吧！」，下面是抓到的宝可梦。不管选着哪一只。"""

    description = "选要带走的宝可梦"
    HINT: Rect = ((0.58, 0.20), (0.95, 0.29))
    HINT_TEXT = "选1只要带回去的宝可梦"

    def _check(self, screenshot: Screenshot) -> bool:
        text = screenshot.read_text(self.HINT, label=self.description)
        return self._match_text(text, (self.HINT_TEXT,)) is not None
