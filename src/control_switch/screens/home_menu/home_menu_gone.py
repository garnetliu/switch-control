"""HomeMenuGone：离开 HOME 菜单。"""

from control_switch.clients import Screenshot

from .home_menu import HomeMenu


class HomeMenuGone(HomeMenu):
    """不是 HOME 菜单了：在 HOME 菜单上按 HOME 回到游戏。游戏里是什么画面不固定，只能等 HOME 菜单离开。"""

    description = "离开 HOME 菜单"

    def _check(self, screenshot: Screenshot) -> bool:
        return not super()._check(screenshot)
