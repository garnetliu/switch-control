"""没破解的机器看画面认游戏里的数据，和 memory.py 对应：readers.py 在不能读内存时调这里。"""

import logging
import re
from collections import Counter
from dataclasses import dataclass
from difflib import SequenceMatcher
from itertools import pairwise
from typing import cast

import cv2

from control_switch.actions import capture, wait_until
from control_switch.games.swsh.lair.game_config import RentalCardRects
from control_switch.types import Rect
from control_switch.verify import ImageChecker

from .map import MapType
from .map_type_reader import LabelFinder, classify_map_type
from .screen_battle import read_opponent, read_team, stage_type_of
from .screen_text import normalize as _normalize
from .screen_text import save_screenshot
from .session import LairSession

__all__ = [
    "RouteMapReader",
    "ScreenMap",
    "note_ore",
    "read_balls",
    "read_caught",
    "read_opponent",
    "read_ore",
    "read_rentals",
    "read_swap_hps",
    "read_team",
    "take_ore_screen",
    "wait_rental_dialog_gone",
]


@dataclass(frozen=True)
class CardText:
    """一张租借宝可梦卡片上读到的文字；读不出的是空字符串，没有的属性不在 types 里。"""

    name: str
    types: frozenset[str]
    ability: str
    moves: frozenset[str]


def wait_rental_dialog_gone(sw: LairSession) -> ImageChecker:
    """等选宝可梦界面左下角的对话框消失，返回那一刻的截图。

    对话框是半透明的深灰色底：区域里一半以上是暗色就还在。
    """
    # 亮度不超过 100 的像素占区域一半以上，算对话框还在
    lower, upper, ratio = (0, 0, 0), (180, 255, 100), 0.5
    rect = sw.config.rects.rental_dialog
    return wait_until(
        sw,
        lambda screen: (
            not screen.has_color(rect, lower, upper, ratio, label="选宝可梦界面的对话框")
        ),
        "选宝可梦界面的对话框消失",
    )


def read_rentals(sw: LairSession) -> list[str]:
    """选宝可梦界面上三只租借宝可梦的 name_id，顺序和界面一样；认不出的那一格是 ""，并记警告、存截图。"""
    image = wait_rental_dialog_gone(sw)
    cards = [_read_card(sw, image, rects) for rects in sw.config.rects.rental_cards]
    name_ids = [_identify(sw, card) for card in cards]
    unrecognized = [index for index, name_id in enumerate(name_ids) if not name_id]
    for index in unrecognized:
        logging.warning(f"选宝可梦界面第 {index + 1} 张卡片认不出是哪只：{cards[index]}")
    if unrecognized:
        save_screenshot(sw, image, "rentals-unrecognized")
    return name_ids


def _read_card(sw: LairSession, image: ImageChecker, rects: RentalCardRects) -> CardText:
    """读一张卡片：名字、属性标签、特性、四个招式。"""
    return CardText(
        name=_normalize(image.read_text(rects.name, label="租借宝可梦的名字")),
        types=_read_types(sw, image, rects),
        ability=_normalize(image.read_text(rects.ability, label="租借宝可梦的特性")),
        moves=frozenset(
            move
            for move in (
                _normalize(image.read_text(rect, label="租借宝可梦的招式")) for rect in rects.moves
            )
            if move
        ),
    )


def _read_types(sw: LairSession, image: ImageChecker, rects: RentalCardRects) -> frozenset[str]:
    """读属性标签：区域里认出的文字里包含哪些属性名（一个或两个）。"""
    texts = [
        _normalize(text) for text, _ in image.text_lines(rects.types, label="租借宝可梦的属性")
    ]
    return frozenset(
        type_name for type_name in _type_names(sw) if any(type_name in t for t in texts)
    )


def _type_names(sw: LairSession) -> frozenset[str]:
    """游戏里所有属性的名字。"""
    language = sw.config.language
    return frozenset(
        type_names[language]
        for pokemon in sw.data.rental_pokemon().values()
        for type_names in pokemon["types"]
    )


def _identify(sw: LairSession, card: CardText) -> str:
    """按卡片上的文字找是哪只，找不到或找不准返回 ""。

    名字完全一样的只有一只就是它；有几只（同名不同样子）时，按属性、特性、招式挑出全对上的那一只（特性和招式允许多认或少认一两个字）。
    名字读错了（一只都没有）也按属性、特性、招式在所有租借宝可梦里找。全对上的不是正好一只就认不出。
    """
    language = sw.config.language
    rentals = sw.data.rental_pokemon()
    named = [
        name_id
        for name_id, pokemon in rentals.items()
        if _normalize(pokemon["names"][language]) == card.name
    ]
    if len(named) == 1:
        return named[0]
    matched = [name_id for name_id in named or rentals if _matches(sw, rentals[name_id], card)]
    return matched[0] if len(matched) == 1 else ""


def _matches(sw: LairSession, pokemon: dict, card: CardText) -> bool:
    """卡片上的属性和数据里的这只全一样，特性、四个招式都对得上（OCR 会多认或少认一两个字，见 _similar）。"""
    language = sw.config.language
    return (
        card.types == {type_names[language] for type_names in pokemon["types"]}
        and _similar(card.ability, pokemon["abilities"][language])
        and all(
            any(_similar(read, move["names"][language]) for read in card.moves)
            for move in pokemon["moves"]
            if move["id_num"]
        )
    )


def _similar(read: str, expected: str) -> bool:
    """OCR 读到的文字和数据里的文字是不是同一个：相似度不低于 0.6（多认或少认一个字还是同一个）。"""
    min_ratio = 0.6
    return bool(read) and SequenceMatcher(None, read, _normalize(expected)).ratio() >= min_ratio


def read_swap_hps(sw: LairSession, image: ImageChecker) -> list[float] | None:
    """换不换的界面上队伍四只的血量比例，自上而下（第一只是自己）；四行「现在/上限」没读全返回 None。"""
    lines = sorted(
        image.text_lines(sw.config.rects.swap_hp, label="队伍的血量"),
        key=lambda line: line[1][0][1],
    )
    found = [match for text, _ in lines if (match := re.fullmatch(r"(\d+)/(\d+)", text))]
    if len(found) != 4 or not all(int(match[2]) for match in found):
        return None
    return [int(match[1]) / int(match[2]) for match in found]


def read_caught(sw: LairSession, image: ImageChecker) -> str | None:
    """换不换的界面上刚抓到的那只（第二个选项旁边的新卡片）的 name_id，认不出是 None。

    只读名字。名字对上几只（同名不同样子）时，用路线图上这一关的属性挑，还分不出就认不出。
    """
    name = _normalize(image.read_text(sw.config.rects.caught_name, label="刚抓到的宝可梦名字"))
    if not name:
        return None
    language = sw.config.language
    rentals = sw.data.rental_pokemon()
    named = [
        name_id
        for name_id, pokemon in rentals.items()
        if _normalize(pokemon["names"][language]) == name
    ]
    if len(named) > 1:
        stage_type = stage_type_of(sw)
        named = [name_id for name_id in named if stage_type in rentals[name_id]["type_ids"]]
    return named[0] if len(named) == 1 else None


def note_ore(sw: LairSession, image: ImageChecker) -> None:
    """和科学家对话时每看到一张截图调一次：右上角那条橙色的细条出现，说明这时显示着极矿石数量，把这张截图记下。

    只记截图，数字等 read_ore 再读（读一次就够，不用每张都认）。
    """
    if not _ore_shown(sw, image):
        return
    if sw.game.ore_screen is None:
        first_line = image.read_text(sw.config.rects.white_center_line1, label="对话框第一行")
        logging.info(f"右上角显示着极矿石数量，对话框第一行是「{first_line}」")
    sw.game.ore_screen = image


def take_ore_screen(sw: LairSession) -> ImageChecker | None:
    """取走 note_ore 记下的、显示着极矿石数量的截图（取走之后清掉，下一次从头记）；没记过是 None。"""
    image = sw.game.ore_screen
    sw.game.ore_screen = None
    return image


def read_ore(sw: LairSession) -> int | None:
    """没破解时这一局极矿石的数量：右上角没有数量或读不出是 None。

    第一次调用时读 note_ore 记下的截图，没记过就读现在的画面，结果记进 game.run_ore；
    这一局之后再调直接给记下的，不再看画面（战报要用）。
    """
    if not sw.game.run_ore_read:
        sw.game.run_ore = _read_ore(sw, take_ore_screen(sw) or capture(sw, "读极矿石"))
        sw.game.run_ore_read = True
    return sw.game.run_ore


def read_balls(sw: LairSession) -> dict[str, int]:
    """这一局在选球界面看到过的球和数量（steps/catch.py 记的，见 GameState.record_ball）；一次都没看到过是空的。"""
    return dict(sw.game.balls_seen)


def _read_ore(sw: LairSession, image: ImageChecker) -> int | None:
    """读一张截图右上角的极矿石数量；没有数量或读不出是 None。"""
    if not _ore_shown(sw, image):
        return None
    digits = re.sub(r"\D", "", _read_ore_digits(sw, image))
    return int(digits) if digits else None


def _ore_shown(sw: LairSession, image: ImageChecker) -> bool:
    """右上角那条细条是橙色的：这时屏幕上显示着极矿石的数量。"""
    # 橙色：色相 5～25、饱和度和亮度都不低于 150；细条里一半以上是橙色
    lower, upper, ratio = (5, 150, 150), (25, 255, 255), 0.5
    return image.has_color(sw.config.rects.ore_bar, lower, upper, ratio, label="极矿石数量的橙条")


def _read_ore_digits(sw: LairSession, image: ImageChecker) -> str:
    """认右上角的数字：橙色底上的白字（饱和度低），变成白底黑字，四周补白边再识别。"""
    # 饱和度不超过 80、亮度不低于 200 的是字；白边每边 20 像素
    text_max_saturation, text_min_value, border = 80, 200, 20
    hsv = image.crop(sw.config.rects.ore_count, "hsv", label="极矿石数量")
    text_on_white = cv2.bitwise_not(
        cv2.inRange(hsv, (0, 0, text_min_value), (180, text_max_saturation, 255))
    )
    padded = cv2.copyMakeBorder(
        text_on_white, border, border, border, border, cv2.BORDER_CONSTANT, value=255
    )
    whole = ImageChecker(cv2.cvtColor(padded, cv2.COLOR_GRAY2BGR))
    return whole.read_text(((0.0, 0.0), (1.0, 1.0)), label="极矿石数量")


# ---------------------------------------------------------------- 路线图（没有 seed 时看开场镜头）


@dataclass(frozen=True)
class ScreenMap:
    """画面上读到的路线图：地图类型，和 {层号: 这一层每个节点的属性（从左到右，没认出来的是 None）}。"""

    type: MapType
    types: dict[str, list[str | None]]
    # 首领的属性（地图上标的那一个，首领是双属性时也只标一个）；没读到是 None
    boss: str | None = None


class RouteMapReader:
    """没有 seed 时，开场镜头往上移动的过程中一帧一帧看画面，读整张路线图：地图类型和每层每个节点的属性。

    镜头从起点往上扫，画面上最多同时有三层标签：第 1 层 2 个、第 2 层和第 3 层各 4 个（每个标签是属性图标加文字）。
    和 MapTypeReader 一样先在最左一列找，再按它的高度在另外三列的窄条里找；一帧里四列都找到的一排标签叫「整排」。
    - 第 2、3 层：第 2 层的整排，地图类型按最高和最低标签的纵向间距定（classify_map_type，和 MapTypeReader 一样），
      第几层按整排四个标签相邻的横向间距定（GameConfig.path_row_gaps，同一种地图类型里第 2、3 层的间距不一样）；
      第 3 层的纵向间距和第 2 层不一样，只按横向间距认，最后只取和第 2 层投出来的类型一致的；每一层按各帧里出现次数最多的那一排属性定，地图类型按出现次数最多的定。
    - 第 1 层：先在左边标签常在的那一列（FIRST_ROW_BANDS 的第一个）整列找，找到了再在右边那一列里它上下很窄的一条里找，
      每个位置按出现次数多的属性。别的层的标签从没出现在这两列里（7 份样本核对过）。
    - 首领：只有一个标签，镜头扫到最上面停住时停在固定的高度上，只在 BOSS_BAND 那一列的这一条里找，按出现次数多的属性。
    开场的选宝可梦界面也是这个脚本截到的帧，卡片上有属性标签，所以只看左上角有红心的帧（_map_shown）。
    认不出的节点属性是 None（算分时按全部租借的平均）；没读到地图类型（没有一排对得上间距）抛 RuntimeError。
    """

    # 第 1 层两个标签的图标左边缘常在的位置（占画面宽度的比例），三种地图类型各量过样本，两边各留一点
    FIRST_ROW_BANDS = ((0.28, 0.41), (0.68, 0.78))
    # 首领标签的图标左边缘常在的位置
    BOSS_BAND = (0.455, 0.62)

    def __init__(self, sw: LairSession):
        self._sw = sw
        self._finder = LabelFinder(sw)
        self._map_types: Counter[MapType] = Counter()
        self._rows: dict[tuple[MapType, int], Counter[tuple[str, ...]]] = {}
        self._first: tuple[Counter[str], Counter[str]] = (Counter(), Counter())
        self._boss: Counter[str] = Counter()

    def update(self, image: ImageChecker) -> MapType | None:
        """吃一帧画面；已经读到地图类型时返回它，否则返回 None。不是路线图的帧（选宝可梦界面等）不算。"""
        if self._map_shown(image):
            width = image.bgr.shape[1]
            for types, xs, spread in self._whole_rows(image, image.bgr.shape[0]):
                gaps = [(right - left) / width for left, right in pairwise(xs)]
                found = self._classify(gaps, spread)
                if found is not None:
                    map_type, layer = found
                    # 地图类型只由第 2 层的整排投票（第 3 层的纵向间距和第 2 层不一样，认不出类型）
                    if layer == 2:
                        self._map_types[map_type] += 1
                    self._rows.setdefault((map_type, layer), Counter())[types] += 1
            self._vote_first_row(image)
            self._vote_boss(image)
        return self._map_types.most_common(1)[0][0] if self._map_types else None

    def result(self) -> ScreenMap:
        """读到的路线图。没读到地图类型抛 RuntimeError；第 2、3 层没读到的节点属性是 None。"""
        if not self._map_types:
            raise RuntimeError("没读到路线图类型")
        map_type = self._map_types.most_common(1)[0][0]
        rows: dict[int, list[str | None]] = {}
        for layer in (2, 3):
            counter = self._rows.get((map_type, layer))
            rows[layer] = list(counter.most_common(1)[0][0]) if counter else [None] * 4
        return ScreenMap(
            type=map_type,
            boss=self._boss.most_common(1)[0][0] if self._boss else None,
            types={
                "1": [votes.most_common(1)[0][0] if votes else None for votes in self._first],
                "2": rows[2],
                "3": rows[3],
            },
        )

    @staticmethod
    def _map_shown(image: ImageChecker) -> bool:
        """画面是路线图：左上角有一排红色的心（命数）。选宝可梦界面等没有，它们的卡片上有属性标签，会被当成路线图的标签。"""
        hearts: Rect = ((0.02, 0.035), (0.14, 0.07))
        min_ratio = 0.1
        # 红色的色相在 OpenCV 的 0～180 里跨过两头
        red = image.color_ratio(
            hearts, (0, 150, 150), (8, 255, 255), label="路线图的红心"
        ) + image.color_ratio(hearts, (172, 150, 150), (180, 255, 255), label="路线图的红心")
        return red >= min_ratio

    def _classify(self, gaps: list[float], spread: float) -> tuple[MapType, int] | None:
        """整排是哪种地图类型的第几层；不像路线图的一排返回 None。

        gaps 是相邻四个标签的横向间距（占画面宽度的比例），spread 是最高和最低标签的纵向间距（占画面高度的比例）。
        第 2 层的整排：地图类型按纵向间距定（classify_map_type，和 MapTypeReader 一样），只在这种类型的第 2 层里比横向间距。
        第 3 层的纵向间距和第 2 层不一样、对不上 classify_map_type，只按横向间距在各种类型的第 3 层里比；
        它是哪种类型的第 3 层，最后由第 2 层投出来的类型来取舍（result）。
        横向间距和最像的那一层差得太多（平均差超过 path_row_gap_tolerance）返回 None。
        """
        config = self._sw.config
        vertical_type = classify_map_type(config, spread)
        errors = {
            (map_type, layer): sum(abs(gap - standard) for gap, standard in zip(gaps, standards))
            / len(gaps)
            for map_type, layers in config.path_row_gaps.items()
            for layer, standards in layers.items()
            if layer == 3 or map_type == vertical_type
        }
        best = min(errors, key=lambda key: errors[key])
        return (
            (cast(MapType, best[0]), best[1])
            if errors[best] <= config.path_row_gap_tolerance
            else None
        )

    def _vote_first_row(self, image: ImageChecker) -> None:
        """第 1 层：先在左边标签常在的那一列整列找；找到一个，再在右边那一列里它上下很窄的一条里找另一个，各记一票。"""
        # 右边标签比左边标签高多少、低多少（占画面高度的比例）：6 份样本里最高 0.019、最低 0.013，上下各多留 0.02
        rise, drop = 0.039, 0.033
        height = image.bgr.shape[0]
        (left, right), (other_left, other_right) = self.FIRST_ROW_BANDS
        left_votes, right_votes = self._first
        for type_id, y in self._finder.find(image, ((left, 0.0), (right, 1.0))):
            left_votes[type_id] += 1
            top = max(y - round(rise * height), 0)
            bottom = min(y + round(drop * height) + self._finder.icon_height(image), height)
            strip: Rect = ((other_left, top / height), (other_right, bottom / height))
            # 窄条里只有一个标签，取最像的那个
            for other, _ in self._finder.find(image, strip)[:1]:
                right_votes[other] += 1

    def _vote_boss(self, image: ImageChecker) -> None:
        """首领标签：镜头扫到最上面停住时，它停在固定的高度上，只在那一条里找，找到的属性记一票。

        首领只有一个标签，旁边没有别的标签可以先找；停住的那段时间够长（样本里十几帧）。
        """
        # 停住时图标顶边的高度（占画面高度的比例）：6 份样本里在 0.318–0.340，上下各留 0.03，下边再加图标的高度
        top, bottom = 0.288, 0.370
        height = image.bgr.shape[0]
        left, right = self.BOSS_BAND
        strip: Rect = ((left, top), (right, bottom + self._finder.icon_height(image) / height))
        for type_id, _ in self._finder.find(image, strip)[:1]:
            self._boss[type_id] += 1

    def _whole_rows(
        self, image: ImageChecker, height: int
    ) -> list[tuple[tuple[str, ...], list[int], float]]:
        """这一帧里所有的整排：(每列的属性, 每列图标左边缘的横坐标（像素）, 纵向间距（占画面高度的比例）)。"""
        config = self._sw.config
        width = image.bgr.shape[1]
        columns = config.rects.path_columns
        rise = round(config.label_rise * height)
        drop = round(config.label_drop * height)
        first: Rect = ((columns[0][0], 0.0), (columns[0][1], 1.0))
        rows: list[tuple[tuple[str, ...], list[int], float]] = []
        for type_id, x0, y in self._finder.locate(image, first):
            top = max(y - rise, 0)
            bottom = min(y + drop + self._finder.icon_height(image), height)
            labels = [(type_id, round(columns[0][0] * width) + x0, y)]
            for left, right in columns[1:]:
                strip: Rect = ((left, top / height), (right, bottom / height))
                near = [
                    (other, round(left * width) + x, top + y2)
                    for other, x, y2 in self._finder.locate(image, strip)
                ]
                if not near:
                    break
                labels.append(min(near, key=lambda label: abs(label[2] - y)))
            ys = [label[2] for label in labels]
            if (
                len(labels) == len(columns)
                and (max(ys) - min(ys)) <= config.row_max_spread * height
            ):
                rows.append(
                    (
                        tuple(label[0] for label in labels),
                        [label[1] for label in labels],
                        (max(ys) - min(ys)) / height,
                    )
                )
        return rows
