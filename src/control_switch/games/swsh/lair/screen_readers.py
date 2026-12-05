"""没破解的机器看画面认游戏里的数据，和 memory.py 对应：readers.py 在不能读内存时调这里。"""

import logging
import time
from dataclasses import dataclass
from difflib import SequenceMatcher

from control_switch.actions import wait_until
from control_switch.games.swsh.lair.game_config import RentalCardRects
from control_switch.verify import ImageChecker

from .session import LairSession

__all__ = ["read_rentals", "wait_rental_dialog_gone"]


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
        _save_unrecognized(sw, image)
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


def _normalize(text: str) -> str:
    """去掉空白：OCR 在字之间有时多出空格。"""
    return "".join(text.split())


def _save_unrecognized(sw: LairSession, image: ImageChecker) -> None:
    """把认不出租借宝可梦的这张截图存下来，之后能对着看。"""
    folder = sw.config.log_dir / "rentals-unrecognized"
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"{time.strftime('%Y%m%d-%H%M%S')}.jpg"
    image.save(str(path))
    logging.warning(f"截图存在 {path}")
