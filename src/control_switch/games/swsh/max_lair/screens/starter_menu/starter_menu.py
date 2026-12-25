"""StarterMenu：轮到这台机器选初始宝可梦，或者选上了。"""

from collections.abc import Mapping, Sequence

from control_switch.clients import Screenshot, TextMatcher
from control_switch.games.swsh.screens import LargeDialogMenu
from control_switch.types import Rect

from ...clients import PokemonData
from .starter import Starter


class StarterMenu(Starter, LargeDialogMenu):
    """右边三张宝可梦的卡片，有一张旁边有箭头。轮到别人选的时候没有箭头，不算。

    给了 chosen 是等它选上：选上之后那张卡片会换成别的宝可梦，上面不是它的名字了就是选上了。
    """

    description = "轮到选初始宝可梦"
    ITEMS = 3
    FIRST_ARROW: Rect = ((570 / 1280, 143 / 720), (640 / 1280, 215 / 720))
    # 卡片上的名字和图标，图标的框四周留了空，图标在里面挪着找
    FIRST_TEXT: Rect = ((620 / 1280, 205 / 720), (851 / 1280, 238 / 720))
    FIRST_ICON: Rect = ((612 / 1280, 122 / 720), (716 / 1280, 210 / 720))
    # 是这只的最低 0.87
    MIN_ICON = 0.8
    ROW_HEIGHT = 187 / 720
    # 前面最多三个人先选，每人 20 秒
    timeout = 100.0
    # 按 A 之后画面要变一会儿
    interval = 1.0

    def __init__(self, item: int = 0, chosen: str | None = None):
        """chosen 是选的那只卡片上的名字，用 name 读的，在第 item 张；不给 chosen 是等轮到这台机器。"""
        self._item = item
        self._chosen = chosen
        if chosen is not None:
            self.description = f"选上了{chosen}"
            # 按 A 时卡片会缩小一下，名字会读错一两张，不算
            self.stable_for = 0.5

    def name(self, item: int) -> str:
        """第 item 张卡片上读到的名字，原样返回，可能有读错的字。"""
        return self._read_name(self.screenshot, item)

    def starters(self, data: PokemonData) -> tuple[str | None, ...]:
        """三张卡片从上往下是哪只租借宝可梦，返回 name_id，认不出的是 None。"""
        # 卡片上的名字不带样子，一个名字可能有几只
        by_name: dict[str, list[str]] = {}
        for name_id, pokemon in data.rentals.items():
            by_name.setdefault(pokemon.card_name, []).append(name_id)
        return tuple(self._starter(item, by_name, data) for item in range(self.ITEMS))

    def _starter(
        self, item: int, by_name: Mapping[str, Sequence[str]], data: PokemonData
    ) -> str | None:
        """第 item 张卡片是哪只：先读名字，有同名的在同名的里面比图标，名字认不出的和全部比图标。"""
        name = self._match_text(self.name(item), by_name)
        name_ids = list(data.rentals) if name is None else by_name[name]
        if len(name_ids) == 1:
            return name_ids[0]
        scores = {
            name_id: max(
                self.screenshot.similarity(
                    self._row(self.FIRST_ICON, item), icon, label="宝可梦的图标"
                )
                for icon in data.icons[name_id]
            )
            for name_id in name_ids
        }
        best = max(scores, key=lambda name_id: scores[name_id])
        return best if scores[best] >= self.MIN_ICON else None

    def _check(self, screenshot: Screenshot) -> bool:
        if self._chosen is not None:
            return not self._is_chosen(self._read_name(screenshot, self._item))
        return self._selected(screenshot) is not None and super()._check(screenshot)

    def _is_chosen(self, name: str) -> bool:
        """卡片上的名字 name 是不是选的那只，最多差一个字：同一张卡片每次读到的可能差一个字。"""
        if name == self._chosen:
            return True
        # 选的那只没读到字时是空的，什么都对得上，只能要一样
        return bool(self._chosen) and self._match_text(name, (self._chosen,)) is not None

    def _read_name(self, screenshot: Screenshot, item: int) -> str:
        text = screenshot.read_text(self._row(self.FIRST_TEXT, item), label="宝可梦的名字")
        return TextMatcher.normalize(text)
