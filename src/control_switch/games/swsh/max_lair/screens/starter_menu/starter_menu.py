"""StarterMenu：轮到这台机器选初始宝可梦，或者选上了。"""

from collections.abc import Mapping, Sequence

from control_switch.clients import Screenshot, TextMatcher
from control_switch.games.swsh.screens import LargeDialogMenu
from control_switch.types import Rect

from ...clients import PokemonData
from .starter import Starter


class StarterMenu(Starter, LargeDialogMenu):
    """右边三张宝可梦的卡片，有一张旁边有箭头，三张都到位了。轮到别人选的时候没有箭头，不算。

    前面的人选走的那张会换成别的宝可梦，从右边滑进来，这时箭头已经有了，要等它滑到位。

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
    # 卡片上第一个属性（图标和属性名连着的那一条）的左、上、下三条边，每种属性都一样，卡片到位了才在这里
    FIRST_TYPE_LEFT: Rect = ((709 / 1280, 119 / 720), (715 / 1280, 142 / 720))
    FIRST_TYPE_TOP: Rect = ((716 / 1280, 113 / 720), (838 / 1280, 119 / 720))
    FIRST_TYPE_BOTTOM: Rect = ((716 / 1280, 142 / 720), (838 / 1280, 148 / 720))
    # 三条边里最低的那条：到位的 0.98 以上，在滑动、缩小的最高 0.13
    MIN_TYPE_LINE = 0.8
    # 选的时间是 20 秒，到了游戏自己选
    timeout = 25.0
    # 按 A 之后画面要变一会儿
    interval = 1.0

    def __init__(self, item: int = 0, chosen: str | None = None):
        """chosen 是选的那只卡片上的名字，用 name 读的，在第 item 张；不给 chosen 是等轮到这台机器。"""
        self._item = item
        self._chosen = chosen
        if chosen is not None:
            self.description = f"选上了{chosen}"

    def name(self, item: int) -> str:
        """第 item 张卡片上读到的名字，原样返回，可能有读错的字。"""
        return self._read_name(self.screenshot, item)

    def starters(self, data: PokemonData) -> tuple[str, ...]:
        """三张卡片从上往下是哪只租借宝可梦，返回 name_id。有一张认不出就抛 ScreenMismatchError。"""
        # 卡片上的名字不带样子，一个名字可能有几只
        by_name: dict[str, list[str]] = {}
        for name_id, pokemon in data.rentals.items():
            by_name.setdefault(pokemon.card_name, []).append(name_id)
        return tuple(self._starter(item, by_name, data) for item in range(self.ITEMS))

    def _starter(self, item: int, by_name: Mapping[str, Sequence[str]], data: PokemonData) -> str:
        """第 item 张卡片是哪只：先读名字，有同名的在同名的里面比图标。"""
        name = self.screenshot.read_choice(
            self._row(self.FIRST_TEXT, item), data.rental_card_names, label="宝可梦的名字"
        )
        if name is None:
            raise self._unreadable(
                f"第 {item + 1} 张卡片是哪只宝可梦，名字读到的是「{self.name(item)}」"
            )
        name_ids = by_name[name]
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
        if scores[best] < self.MIN_ICON:
            raise self._unreadable(f"第 {item + 1} 张卡片是哪种样子的{name}")
        return best

    def _check(self, screenshot: Screenshot) -> bool:
        if self._chosen is not None:
            return not self._is_chosen(self._read_name(screenshot, self._item), self._chosen)
        return (
            self._selected(screenshot) is not None
            and super()._check(screenshot)
            and all(self._in_place(screenshot, item) for item in range(self.ITEMS))
        )

    def _in_place(self, screenshot: Screenshot, item: int) -> bool:
        """第 item 张卡片到位了：第一个属性的三条边都在。"""
        label = "卡片的第一个属性"
        left = screenshot.line_ratio(self._row(self.FIRST_TYPE_LEFT, item), "vertical", label=label)
        top, bottom = (
            screenshot.line_ratio(self._row(edge, item), "horizontal", label=label)
            for edge in (self.FIRST_TYPE_TOP, self.FIRST_TYPE_BOTTOM)
        )
        return min(left, top, bottom) >= self.MIN_TYPE_LINE

    def _is_chosen(self, name: str, chosen: str) -> bool:
        """卡片上的名字 name 是不是选的那只 chosen，最多差一个字：同一张卡片每次读到的可能差一个字。"""
        if name == chosen:
            return True
        # 选的那只没读到字时是空的，什么都对得上，只能要一样
        return bool(chosen) and self._match_text(name, (chosen,)) is not None

    def _read_name(self, screenshot: Screenshot, item: int) -> str:
        text = screenshot.read_text(self._row(self.FIRST_TEXT, item), label="宝可梦的名字")
        return TextMatcher.normalize(text)
