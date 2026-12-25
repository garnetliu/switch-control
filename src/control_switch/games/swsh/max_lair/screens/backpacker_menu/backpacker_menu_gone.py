"""BackpackerMenuGone：背包客的道具关掉了。"""

from control_switch.clients import Screenshot

from .backpacker_menu import BackpackerMenu


class BackpackerMenuGone(BackpackerMenu):
    """画面上没有背包客的道具。"""

    description = "背包客的道具关掉了"
    interval = 1.0

    def _check(self, screenshot: Screenshot) -> bool:
        return not super()._check(screenshot)
