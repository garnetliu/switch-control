"""SelectPokemonMenu：打完一局，选一只抓到的宝可梦带走。"""

from control_switch.clients import Screenshot
from control_switch.games.swsh.screens import LargeDialogMenu
from control_switch.types import Rect


class SelectPokemonMenu(LargeDialogMenu):
    """右上方写着「选1只要带回去的宝可梦吧！」，下面是抓到的宝可梦，按抓到的先后排，最多 4 只。不管选着哪一只。"""

    description = "选要带走的宝可梦"
    # 首领抓完要半分多钟才出来
    timeout = 120.0
    # 在列表上移箭头也按这个间隔补按，用的是 main 上移箭头的 1 秒；更短的会不会多移一格没在真机上试过
    interval = 1.0
    HINT: Rect = ((0.58, 0.20), (0.95, 0.29))
    HINT_TEXT = "选1只要带回去的宝可梦"
    ITEMS = 4
    # 箭头左右晃
    FIRST_ARROW: Rect = ((720 / 1280, 238 / 720), (795 / 1280, 308 / 720))
    ROW_HEIGHT = 96 / 720
    # 每一只右上角没有字的一小块，选中的是黑的，没选中的是白的，没有这一只的是后面的粉色
    FIRST_BLANK: Rect = ((1100 / 1280, 252 / 720), (1130 / 1280, 262 / 720))
    MAX_PINK = 0.5

    def items(self) -> int:
        """抓到了几只。"""
        blanks = (self._row(self.FIRST_BLANK, item) for item in range(self.ITEMS))
        return sum(
            self.screenshot.color_ratio(blank, (140, 80, 0), (180, 255, 255), label="有没有这一只")
            < self.MAX_PINK
            for blank in blanks
        )

    def _check(self, screenshot: Screenshot) -> bool:
        # 弹出别的菜单时列表的箭头就没有了
        if not super()._check(screenshot):
            return False
        text = screenshot.read_text(self.HINT, label=self.description)
        return self._match_text(text, (self.HINT_TEXT,)) is not None
