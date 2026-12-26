"""SelectPokemonMenuDrawn：列表左边的宝可梦画出来了。"""

from control_switch.clients import Screenshot
from control_switch.types import Rect

from .select_pokemon_menu import SelectPokemonMenu


class SelectPokemonMenuDrawn(SelectPokemonMenu):
    """箭头在第 item 只上，左边的宝可梦也画出来了。"""

    description = "列表左边的宝可梦画出来了"
    stable_count = 2
    POKEMON: Rect = ((0.02, 0.18), (0.55, 0.86))
    # 背景是粉色的，不是粉色的超过这么多就是画出来了。粉色的宝可梦最少 0.038
    MIN_NOT_PINK = 0.02

    def __init__(self, item: int):
        """item 是第几只，从 0 开始。"""
        self._item = item

    def _check(self, screenshot: Screenshot) -> bool:
        pink = screenshot.color_ratio(
            self.POKEMON, (140, 80, 0), (180, 255, 255), label=self.description
        )
        return (
            1 - pink > self.MIN_NOT_PINK
            and super()._check(screenshot)
            and self._selected(screenshot) == self._item
        )
