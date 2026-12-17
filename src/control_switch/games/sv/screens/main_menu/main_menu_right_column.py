"""MainMenuRightColumn：主菜单，光标在右边那一列。"""

from control_switch.clients import Screenshot

from .main_menu import MainMenu


class MainMenuRightColumn(MainMenu):
    """主菜单，光标停在右边那一列（包包到付费新增内容）的某一行。光标会停在上次选的地方，可能在左边的队伍上。"""

    description = "主菜单光标在右边"
    stable_for = 0.0
    interval = 0.6

    def _check(self, screenshot: Screenshot) -> bool:
        return super()._check(screenshot) and any(
            screenshot.color_ratio(place, (20, 150, 180), (35, 255, 255), label="右边的光标")
            > self.CURSOR_MIN
            for place in self.RIGHT_PLACES
        )
