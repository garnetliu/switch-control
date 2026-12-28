"""InternetMenuGone：Y 通信关掉了。"""

from control_switch.clients import Screenshot

from .internet_menu import InternetMenu


class InternetMenuGone(InternetMenu):
    """画面上没有 Y 通信。"""

    description = "Y 通信关掉了"

    def _check(self, screenshot: Screenshot) -> bool:
        return not super()._check(screenshot)
