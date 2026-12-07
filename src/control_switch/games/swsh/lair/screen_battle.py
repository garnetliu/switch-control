"""没破解的机器在战斗里看画面认数据：队伍四只是谁、血量、自己的 PP，和对手是谁。

screen_readers.py 把这里的 read_team、read_opponent 当作自己的函数给 readers.py 用。
坐标和读法参考 PokemonAutomation 的 BattleMenuReader，画面上读不出来的地方不抛错，沿用原来的值并记警告：
读错一点只会让算出的得分差一点，抛错会停掉整个脚本。
"""

import logging
import re
import time
from difflib import SequenceMatcher

import cv2
import numpy as np

from control_switch.actions import capture, press_until, wait_until
from control_switch.types import Rect
from control_switch.verify import ImageChecker

from .battle_menus import battle_menu_shown, cheer_menu_shown, move_list_shown
from .screen_text import normalize, save_screenshot
from .session import LairSession
from .sprite_icons import match_score
from .team_status import UNKNOWN_POKEMON, TeamStatus

__all__ = [
    "close_move_list",
    "close_opponent_screens",
    "open_move_list",
    "open_opponent_list",
    "read_opponent",
    "read_team",
    "stage_type_of",
    "wait_battle_screen",
]


def wait_battle_screen(sw: LairSession) -> ImageChecker:
    """等战斗菜单（「战斗 / 宝可梦 / 逃走」，自己倒下时第一项是「助威」）或者招式列表出来，
    再等左上角的队友面板和左下角自己的血条都画好（它们比菜单晚一会儿才滑进来），返回那一刻的截图。

    等不到不抛错，记警告，返回最后一张截图：这时画面上有什么就读什么。
    """
    try:
        wait_until(
            sw,
            lambda screen: battle_menu_shown(sw, screen) or move_list_shown(sw, screen),
            "战斗菜单",
            interval=sw.config.wait.interval,
            timeout=sw.config.wait.timeout,
        )
    except TimeoutError as error:
        logging.warning(f"{error}，就按现在的画面读")
        return capture(sw, "战斗菜单")
    # 面板滑进来要不了几秒；等不到（比如倒下的队友框是什么样还不知道）就不再等
    panels_timeout = min(3.0, sw.config.wait.timeout)
    try:
        return wait_until(
            sw,
            lambda screen: _panels_drawn(sw, screen),
            "队友面板和自己的血条画好",
            interval=sw.config.wait.interval,
            timeout=panels_timeout,
        )
    except TimeoutError:
        logging.warning("队友面板或者自己的血条还没画好，就按现在的画面读")
        return capture(sw, "战斗菜单")


def _panels_drawn(sw: LairSession, image: ImageChecker) -> bool:
    """左上角三个队友的面板和左下角自己的血条都画好了：
    队友的图标框是白底（倒下的是纯色的蓝），自己的血条读得出来（自己倒下、第一项是「助威」时不看血条）。
    """
    min_brightness = 150
    boxes_drawn = all(
        float(image.crop(icon, "gray").mean()) >= min_brightness or _is_fallen(image, icon)
        for icon in sw.config.rects.ally_icons
    )
    own_drawn = (
        cheer_menu_shown(sw, image) or _hp_ratio(image, sw.config.rects.own_hp_bar) is not None
    )
    return boxes_drawn and own_drawn


def open_move_list(sw: LairSession) -> ImageChecker | None:
    """已经在战斗菜单上，按 A 打开招式列表，返回那一刻的截图；没打开记警告返回 None。"""
    try:
        return press_until(
            sw,
            lambda: sw.click("A", 0),
            lambda screen: move_list_shown(sw, screen),
            "招式列表",
            interval=sw.config.wait.press_interval,
            timeout=sw.config.wait.timeout,
        )
    except TimeoutError as error:
        logging.warning(str(error))
        return None


def close_move_list(sw: LairSession) -> None:
    """招式列表上按 B 回到战斗菜单。"""
    press_until(
        sw,
        lambda: sw.click("B", 0),
        lambda screen: battle_menu_shown(sw, screen) and not move_list_shown(sw, screen),
        "回到战斗菜单",
        interval=sw.config.wait.press_interval,
        timeout=sw.config.wait.timeout,
    )


def open_opponent_list(sw: LairSession) -> ImageChecker | None:
    """已经在战斗菜单上，按 Y 打开宝可梦列表（上面一张对手的卡片，下面一排我方四张，光标在自己那张上），
    返回那一刻的截图；没打开记警告返回 None。
    """
    try:
        press_until(
            sw,
            lambda: sw.click("Y", 0),
            lambda screen: not battle_menu_shown(sw, screen),
            "宝可梦列表",
            interval=sw.config.wait.press_interval,
            timeout=sw.config.wait.timeout,
        )
    except TimeoutError as error:
        logging.warning(str(error))
        return None
    return _settled(sw, "宝可梦列表")


def close_opponent_screens(sw: LairSession) -> None:
    """宝可梦列表上一直按 B，到回到战斗菜单为止（预期按一次）。"""
    press_until(
        sw,
        lambda: sw.click("B", 0),
        lambda screen: battle_menu_shown(sw, screen),
        "回到战斗菜单",
        interval=sw.config.wait.press_interval,
        timeout=sw.config.wait.timeout,
    )


def _settled(sw: LairSession, what: str) -> ImageChecker:
    """界面切进来有动画，等一会儿再截。"""
    settle = 1.0
    time.sleep(settle)
    return capture(sw, what)


def read_team(sw: LairSession) -> TeamStatus:
    """队伍四只的名字、血量比例，和自己四个招式的 PP。

    第一只是 game.team[0]（不知道是谁时，UNKNOWN_POKEMON，读左下角的名字认）；三个队友按图标库认，血量按血条的颜色算，倒下的（图标是纯色）是 0。
    认不出的名字、读不出的血量沿用 game.team 里原来的，记警告。
    PP：战斗菜单上就按 A 打开招式列表读四格「现在/上限」再退出，已经在招式列表上就直接读；读不出的那格当满 PP。
    """
    previous = sw.game.team
    if not previous:
        raise RuntimeError("不知道自己带的是哪只（game.team 是空的），没法看画面读队伍")
    image = wait_battle_screen(sw)
    own = previous[0][0]
    if own == UNKNOWN_POKEMON:
        own = _read_own_name(sw, image)
        logging.info(f"自己带的是 {own}（画面左下角读到的）")
    team = [(own, _read_hp(sw, image, sw.config.rects.own_hp_bar, _old_hp(previous, 0)))]
    for index in range(len(sw.config.rects.ally_icons)):
        team.append(_read_ally(sw, image, index, previous))
    return TeamStatus(team=team, own_pp=_read_own_pp(sw, image, own))


def _read_own_name(sw: LairSession, image: ImageChecker) -> str:
    """左下角自己的名字对应的 name_id（自己带的是谁不知道时用，比如研究员换了之后）。

    同名不同样子的分不出，取第一只并记警告；认不出抛 RuntimeError。
    """
    texts = [normalize(image.read_text(sw.config.rects.own_name))]
    candidates = _named(_rental_names(sw), texts, fuzzy=True)
    if not candidates:
        save_screenshot(sw, image, "own-unrecognized")
        raise RuntimeError(f"读不出自己带的是哪只：{texts}")
    if len(candidates) > 1:
        logging.warning(f"自己有几种样子分不出，取第一只：{candidates}")
    return candidates[0]


def read_opponent(sw: LairSession) -> str:
    """对手的 name_id。

    第 4 场首领已知（game.boss）直接用首领。其他按顶部的名字在数据文件里找，读不到隔 1 秒重读，共 5 次
    （名字要完整出现，或者只错一个字并且这样的名字只有一个；最后一次还允许按相似度认），每次先直接读，认不出再只留白色笔画读一遍（名字压在 NPC 的帽子、脸上时用），
    还不行抛 RuntimeError、存截图。
    同名不同样子的（有 11 种）：先用路线图上这一关的属性挑，还分不出就**按 Y 打开宝可梦列表、认对手卡片上的图标、
    再按 B 退回战斗菜单**（所以调用时要在战斗菜单上）；还是分不出取第一只并记警告。
    """
    game = sw.game
    if game.in_boss_battle and game.boss:
        return game.boss
    pool = _boss_names(sw) if game.in_boss_battle else _rental_names(sw)
    attempts, retry_wait = 5, 1.0
    attempt = 0
    while True:
        attempt += 1
        image = capture(sw, "对手的名字")
        texts = [normalize(image.read_text(sw.config.rects.opponent_name))]
        candidates = _named(pool, texts, fuzzy=False)
        if not candidates:
            # 名字压在 NPC 的帽子、脸上时直接读会被背景带偏，只留白色笔画再读一遍
            texts.append(normalize(image.read_white_text(sw.config.rects.opponent_name)))
            candidates = _named(pool, texts, fuzzy=attempt == attempts)
        if candidates:
            return _pick_opponent(sw, candidates)
        if attempt == attempts:
            save_screenshot(sw, image, "opponent-unrecognized")
            raise RuntimeError(f"读不出对手的名字：{texts}")
        time.sleep(retry_wait)


def _old_hp(previous: list[tuple[str, float]], index: int) -> float | None:
    """game.team 里第 index 只原来的血量比例，没有这一只是 None。"""
    return previous[index][1] if index < len(previous) else None


def _read_ally(
    sw: LairSession, image: ImageChecker, index: int, previous: list[tuple[str, float]]
) -> tuple[str, float]:
    """第 index 个队友（从 0 数）：(name_id, 血量比例)。"""
    position = index + 1
    icon = sw.config.rects.ally_icons[index]
    fallen = _is_fallen(image, icon)
    old_name = previous[position][0] if position < len(previous) else None
    name = None if fallen else _identify_ally(sw, image, icon)
    if name is None:
        if old_name is None:
            raise RuntimeError(f"队友 {position} 认不出是哪只，game.team 里也没有原来的")
        if not fallen:
            logging.warning(f"队友 {position} 的图标认不出，沿用原来的 {old_name}")
        name = old_name
    if fallen:
        return name, 0.0
    return name, _read_hp(
        sw, image, sw.config.rects.ally_hp_bars[index], _old_hp(previous, position)
    )


def _is_fallen(image: ImageChecker, rect: Rect) -> bool:
    """队友倒下了：图标框是一整块纯色的蓝（上游的 {0, 0.39, 0.61}，也就是 RGB (0, 99, 156)），没有图案。

    还没画出来的图标框也是纯色，但是深褐色，不能算倒下。
    """
    max_std, fallen_bgr, max_distance = 6.0, (156, 99, 0), 40
    area = image.crop(rect)
    if float(np.std(image.crop(rect, "gray"))) >= max_std:
        return False
    mean = area.reshape(-1, 3).mean(axis=0)
    return bool(np.all(np.abs(mean - fallen_bgr) <= max_distance))


def _icon_template_rect(rect: Rect) -> Rect:
    """图标区域四周各缩进 15%：拿这一块在图标库的图里找，位置差几个像素也能对上。"""
    margin = 0.15
    (left, top), (right, bottom) = rect
    dx, dy = (right - left) * margin, (bottom - top) * margin
    return (left + dx, top + dy), (right - dx, bottom - dy)


def _identify_ally(sw: LairSession, image: ImageChecker, icon: Rect) -> str | None:
    """图标库里最像这个队友图标的那只，不够像返回 None。"""
    min_score = 0.8
    area = image.crop(_icon_template_rect(icon))
    scores = {
        name_id: match_score(sprite, area)
        for name_id, sprite in sw.data.ally_icons(image.bgr.shape[0]).items()
    }
    best = max(scores, key=lambda name_id: scores[name_id])
    return best if scores[best] >= min_score else None


def _read_hp(sw: LairSession, image: ImageChecker, rect: Rect, old: float | None) -> float:
    """血条按颜色算比例；读不出沿用 old 并记警告，old 也没有（game.team 里没这一只）就当满血。"""
    ratio = _hp_ratio(image, rect)
    if ratio is not None:
        return ratio
    logging.warning(f"血条读不出来，沿用原来的血量 {old}")
    return 1.0 if old is None else old


def _hp_ratio(image: ImageChecker, rect: Rect) -> float | None:
    """血条区域里从左边起一段颜色均匀的绿、黄或红占整条的比例，右边是灰色的空槽；读不出返回 None。

    一列里一半以上的像素够鲜艳（饱和度和亮度都不低）就算这一列有血；有血的列要从最左边连着、颜色是同一类，
    右边不能再有鲜艳的列。比如噪点、别的画面会读不出来。血量空了（0）也读不出来：倒下的看图标。
    """
    min_saturation, min_value, min_columns = 100, 100, 1
    hsv = image.crop(rect, "hsv")
    vivid = (hsv[:, :, 1] >= min_saturation) & (hsv[:, :, 2] >= min_value)
    filled = vivid.mean(axis=0) >= 0.5
    width = filled.size
    if width == 0:
        return None
    length = width if filled.all() else int(np.argmin(filled))
    if length < min_columns or not _is_track(hsv[:, length:]):
        return None
    return length / width if _is_bar_color(hsv[:, :length, 0]) else None


def _is_track(hsv: np.ndarray) -> bool:
    """血条右边没血的部分是灰色的槽（饱和度低、亮度中等）；血是满的（右边只剩血条尽头的一两列）也算。

    面板还在滑进来、没画出来的地方不是这个颜色。
    """
    max_saturation, min_value, max_value, min_share, min_width = 70, 70, 140, 0.9, 4
    # 最后一列是血条尽头的白边，不算
    hsv = hsv[:, :-1]
    if hsv.shape[1] < min_width:
        return True
    track = (
        (hsv[:, :, 1] <= max_saturation) & (hsv[:, :, 2] >= min_value) & (hsv[:, :, 2] <= max_value)
    )
    return float(track.mean()) >= min_share


def _is_bar_color(hue: np.ndarray) -> bool:
    """这一段的色相有九成以上是同一种血条的颜色：绿、黄或红（OpenCV 的 H 是 0 到 180，红色在两头）。"""
    red_to, yellow_to, green_to, red_from, min_share = 15, 35, 90, 165, 0.9
    classes = (
        (hue < red_to) | (hue >= red_from),
        (hue >= red_to) & (hue < yellow_to),
        (hue >= yellow_to) & (hue < green_to),
    )
    return any(float(color.mean()) >= min_share for color in classes)


def _read_own_pp(sw: LairSession, image: ImageChecker, own_name: str) -> list[int]:
    """自己四个招式剩的 PP；读不出的那格是数据文件里的上限。"""
    if move_list_shown(sw, image):
        return _pp_on_move_list(sw, image, own_name)
    if not battle_menu_shown(sw, image):
        return _full_pp(sw, own_name)
    opened = open_move_list(sw)
    if opened is None:
        return _full_pp(sw, own_name)
    own_pp = _pp_on_move_list(sw, opened, own_name)
    close_move_list(sw)
    return own_pp


def _full_pp(sw: LairSession, own_name: str) -> list[int]:
    """数据文件里这只每个招式的 PP 上限。"""
    return [move.pp for move in sw.data.pokemon_object(own_name).moves]


def _pp_on_move_list(sw: LairSession, image: ImageChecker, own_name: str) -> list[int]:
    """招式列表上每个招式的「现在/上限」读现在这个数，读不出的那格用上限。"""
    pattern = re.compile(r"(\d+)\s*/\s*\d+")
    own_pp = []
    for index, full in enumerate(_full_pp(sw, own_name)):
        found = pattern.search(image.read_text(sw.config.rects.move_pp[index]))
        if found is None:
            logging.warning(f"第 {index + 1} 个招式的 PP 读不出来，当满 PP {full}")
        own_pp.append(int(found.group(1)) if found else full)
    return own_pp


Pool = list[tuple[str, str]]


def _rental_names(sw: LairSession) -> Pool:
    """租借宝可梦：[(name_id, 去掉空白的名字), ...]，画面上显示的别名也在里面。"""
    language = sw.config.language
    return _with_aliases(
        sw,
        [
            (name_id, normalize(pokemon["names"][language]))
            for name_id, pokemon in sw.data.rental_pokemon().items()
        ],
    )


def _boss_names(sw: LairSession) -> Pool:
    """首领：[(name_id, 去掉空白的名字), ...]。"""
    language = sw.config.language
    return _with_aliases(
        sw,
        [
            (name_id, normalize(boss.names[language]))
            for name_id, boss in sw.data.boss_pokemon_objects().items()
        ],
    )


def _with_aliases(sw: LairSession, pool: Pool) -> Pool:
    """名字表加上画面上显示的别名（数据文件里的名字和游戏里的不一样的，见 GameData.name_aliases）。"""
    aliases = [
        (name_id, normalize(alias))
        for name_id, names in sw.data.name_aliases().items()
        for alias in names
    ]
    return pool + [
        (name_id, name) for name_id, name in aliases if any(name_id == i for i, _ in pool)
    ]


def _named(pool: Pool, texts: list[str], fuzzy: bool) -> list[str]:
    """名字出现在读到的文字里的 name_id。同时出现几个名字（比如「雷丘」在「阿罗拉雷丘」里）时取最长的名字。

    没有一个出现、fuzzy 是 True 时（OCR 会错一两个字，比如「鬃岩狼人」读成「聚岩狼人」、「胖可丁」读成「胖可”」），
    找和读到的文字最像的名字：相似度不低于 0.6，并且比第二像的（另一只宝可梦的名字）高出 0.1 以上，同名的几只一起给出；
    最像的有几只不同名的宝可梦打平时认不准，返回空。
    """
    found = [(i, n) for i, n in pool if n and any(n in t for t in texts)]
    if found:
        longest = max(len(name) for _, name in found)
        return _unique([name_id for name_id, name in found if len(name) == longest])
    # 读到的文字（去掉头尾的标点）和名字一样长、只错一个字，并且这样的名字只有一个：就是它。
    # 两个字的名字错一个字相似度只有 0.5，过不了下面的线（真机上「狃拉」读成过「狂拉」「狙拉。」）
    punctuation = "。.,，、·…!！?？:：;；'\"“”‘’"
    # 带标点和去掉标点的两种都比：「胖可丁」读成过「胖可”」，去掉标点就成了只和「胖丁」差一个字
    trimmed = [*texts, *(text.strip(punctuation) for text in texts)]
    one_off = {
        name
        for _, name in pool
        if any(
            len(name) == len(text) and sum(a != b for a, b in zip(name, text)) == 1
            for text in trimmed
        )
    }
    if len(one_off) == 1:
        return _unique([name_id for name_id, name in pool if name in one_off])
    if not fuzzy:
        return []
    min_ratio, min_gap = 0.6, 0.1
    ids_by_name: dict[str, set[str]] = {}
    for name_id, name in pool:
        ids_by_name.setdefault(name, set()).add(name_id)
    scores = {
        name: max(SequenceMatcher(None, name, t).ratio() for t in texts) for name in ids_by_name
    }
    best = max(scores.values())
    best_ids = [ids_by_name[name] for name, score in scores.items() if score == best]
    # 最像的几个名字对应的不是同一批宝可梦（打平了），或者和别的宝可梦的名字差得不够多：认不准
    if best < min_ratio or any(ids != best_ids[0] for ids in best_ids):
        return []
    others = [score for name, score in scores.items() if ids_by_name[name] != best_ids[0]]
    if others and best - max(others) < min_gap:
        return []
    return _unique([name_id for name_id, name in pool if scores[name] == best])


def _unique(name_ids: list[str]) -> list[str]:
    """去掉重复，顺序不变。"""
    return list(dict.fromkeys(name_ids))


def _pick_opponent(sw: LairSession, candidates: list[str]) -> str:
    """名字对上了几只（同名不同样子）时，先用路线图上这一关的属性挑，还分不出就打开宝可梦列表，
    拿对手卡片上的小图标和对手图标库比；都分不出取第一只并记警告。
    """
    if len(candidates) > 1:
        stage_type = stage_type_of(sw)
        matched = [
            name_id
            for name_id in candidates
            if stage_type in sw.data.pokemon_object(name_id).type_ids
        ]
        candidates = matched or candidates
    if len(candidates) > 1:
        found = _identify_by_list_icon(sw, candidates)
        if found is not None:
            return found
        logging.warning(f"对手有几种样子分不出，取第一只：{candidates}")
    return candidates[0]


def _identify_by_list_icon(sw: LairSession, candidates: list[str]) -> str | None:
    """按 Y 打开宝可梦列表，列表上对手卡片的图标和 candidates 这几只的图标比明暗，比完退回战斗菜单。

    现在不在战斗菜单上、列表没打开、几只一样像（比如只差颜色的）返回 None。
    """
    if not battle_menu_shown(sw, wait_battle_screen(sw)):
        logging.warning("现在不在战斗菜单上，不打开宝可梦列表")
        return None
    image = open_opponent_list(sw)
    if image is None:
        return None
    area = _opponent_icon_area(sw, image)
    close_opponent_screens(sw)
    icons = sw.data.opponent_icons(image.bgr.shape[0])
    scores = sorted(
        ((match_score(icons[name_id], area), name_id) for name_id in candidates), reverse=True
    )
    min_score, min_gap = 0.3, 0.05
    (best_score, best), (second_score, _) = scores[0], scores[1]
    if best_score < min_score or best_score - second_score < min_gap:
        logging.warning(f"列表上对手的图标分不出是哪一只：{scores}")
        return None
    return best


def _opponent_icon_area(sw: LairSession, image: ImageChecker) -> np.ndarray:
    """宝可梦列表上对手图标那一块的灰度图，性别标记涂成白色。"""
    rects = sw.config.rects
    area = image.crop(rects.opponent_list_icon, "gray").copy()
    (left, top), (right, bottom) = rects.opponent_list_icon
    height, width = area.shape
    cx, cy = rects.opponent_list_badge_center
    center = (
        round((cx - left) / (right - left) * width),
        round((cy - top) / (bottom - top) * height),
    )
    radius = round(rects.opponent_list_badge_radius * image.bgr.shape[1])
    cv2.circle(area, center, radius, 255, -1)
    return area


def stage_type_of(sw: LairSession) -> str | None:
    """路线图上现在这一关记着的属性，没有路线图返回 None。"""
    maps = sw.game.maps
    if maps is None or not 0 <= maps["current_index"] < len(maps["route"]):
        return None
    row, col = maps["route"][maps["current_index"]]
    nodes = maps["rows"].get(str(row), [])
    return nodes[col]["type"] if col < len(nodes) else None
