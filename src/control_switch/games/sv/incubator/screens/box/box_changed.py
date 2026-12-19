"""BoxChanged：换到了别的盒子。"""

from control_switch.clients import Screenshot

from .box import Box


class BoxChanged(Box):
    """盒子编号连着几张都是同一个、并且不是 last，value 是新的编号。"""

    description = "换盒子"

    def __init__(self, last: int):
        super().__init__()
        self._last = last

    def _read(self, screenshot: Screenshot) -> int | None:
        number = super()._read(screenshot)
        return None if number == self._last else number
