"""没破解的机器看画面认游戏里的数据，和 memory.py 对应：readers.py 在不能读内存时调这里。"""

import logging
import re
from dataclasses import dataclass
from difflib import SequenceMatcher

import cv2

from control_switch.actions import capture, wait_until
from control_switch.games.swsh.lair.game_config import RentalCardRects
from control_switch.verify import ImageChecker

from .screen_battle import read_opponent, read_team
from .screen_text import normalize as _normalize
from .screen_text import save_screenshot
from .session import LairSession

__all__ = [
    "note_ore",
    "read_balls",
    "read_opponent",
    "read_ore",
    "read_rentals",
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
        lambda screen: not screen.has_color(rect, lower, upper, ratio),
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
        name=_normalize(image.read_text(rects.name)),
        types=_read_types(sw, image, rects),
        ability=_normalize(image.read_text(rects.ability)),
        moves=frozenset(
            move for move in (_normalize(image.read_text(rect)) for rect in rects.moves) if move
        ),
    )


def _read_types(sw: LairSession, image: ImageChecker, rects: RentalCardRects) -> frozenset[str]:
    """读属性标签：区域里认出的文字里包含哪些属性名（一个或两个）。"""
    texts = [_normalize(text) for text, _ in image.text_lines(rects.types)]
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


def note_ore(sw: LairSession, image: ImageChecker) -> None:
    """和科学家对话时每看到一张截图调一次：右上角那条橙色的细条出现，说明这时显示着极矿石数量，把这张截图记下。

    只记截图，数字等 read_ore 再读（读一次就够，不用每张都认）。
    """
    if not _ore_shown(sw, image):
        return
    if sw.game.ore_screen is None:
        first_line = image.read_text(sw.config.rects.white_center_line1)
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
    return image.has_color(sw.config.rects.ore_bar, lower, upper, ratio)


def _read_ore_digits(sw: LairSession, image: ImageChecker) -> str:
    """认右上角的数字：橙色底上的白字（饱和度低），变成白底黑字，四周补白边再识别。"""
    # 饱和度不超过 80、亮度不低于 200 的是字；白边每边 20 像素
    text_max_saturation, text_min_value, border = 80, 200, 20
    hsv = image.crop(sw.config.rects.ore_count, "hsv")
    text_on_white = cv2.bitwise_not(
        cv2.inRange(hsv, (0, 0, text_min_value), (180, text_max_saturation, 255))
    )
    padded = cv2.copyMakeBorder(
        text_on_white, border, border, border, border, cv2.BORDER_CONSTANT, value=255
    )
    whole = ImageChecker(cv2.cvtColor(padded, cv2.COLOR_GRAY2BGR))
    return whole.read_text(((0.0, 0.0), (1.0, 1.0)))
