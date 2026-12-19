"""BagItemChanged：包包里选中了别的道具。"""

from control_switch.clients import Screenshot

from .bag_item import BagItem


class BagItemChanged(BagItem):
    """选中的道具名连着几张都是同一个、并且不是 last，value 是新的道具名。"""

    description = "包包里换了选中的道具"
    interval = 0.5

    def __init__(self, last: str):
        super().__init__()
        self._last = last

    def _read(self, screenshot: Screenshot) -> str | None:
        name = super()._read(screenshot)
        return None if name == self._last else name
