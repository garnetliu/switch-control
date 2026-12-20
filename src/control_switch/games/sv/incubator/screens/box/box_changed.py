"""BoxChanged：换到了别的盒子。"""

from control_switch.clients import Screenshot

from .box import Box


class BoxChanged(Box):
    """盒子画面上盒子名读得出来，并且不是 last。"""

    description = "换盒子"

    def __init__(self, last: str):
        super().__init__()
        self._last = last

    def _check(self, screenshot: Screenshot) -> bool:
        if not super()._check(screenshot):
            return False
        name = self._name(screenshot)
        return bool(name) and name != self._last
