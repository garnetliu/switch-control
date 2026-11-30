from control_switch.flow import capture, press_until, read_stable

from .. import verify
from ..session import IncubatorSession
from ..types import Mon
from .read_species import read_species


def read_mon(sw: IncubatorSession) -> Mon:
    """读光标所在格子里的宝可梦：种类、评定页和 iv_target 一样的项数、是不是闪光。蛋的项数是 (-1, -1)。"""
    name = read_species(sw)
    if name == "蛋":
        return Mon(name, (-1, -1), False)
    shiny = _read_shiny(sw)
    return Mon(name, _read_matched(sw), shiny)


def _read_shiny(sw: IncubatorSession) -> bool:
    """面板上有没有闪光的星星，连着几帧一样才算。"""
    return read_stable(sw, verify.panel_shiny, "闪光的星星")


def _read_matched(sw: IncubatorSession) -> tuple[int, int]:
    """切到评定页，数六项判定词里和 iv_target 一样的有几项：不在评定页就按 PLUS 切过去。

    返回（目标不是「最棒」的对上几项，目标是「最棒」的对上几项）。
    按了 3 秒还切不到评定页，说明游戏里评定功能没解锁，返回 (-1, -1)。
    """
    image = capture(sw, "评定页")
    if not verify.is_judge_page(image):
        try:
            image = press_until(
                sw,
                lambda: sw.click("PLUS", 0),
                verify.is_judge_page,
                "评定页",
                timeout=3.0,
            )
        except TimeoutError:
            return -1, -1
    hp, attack, defense, speed, sp_defense, sp_attack = verify.panel_stats(image)
    # panel_stats 按面板上的位置排，换成 iv_target 的顺序
    stats = (hp, attack, defense, sp_attack, sp_defense, speed)
    pairs = list(zip(sw.config.iv_target, stats, strict=True))
    other = sum(word in text for word, text in pairs if word != "最棒")
    best = sum(word in text for word, text in pairs if word == "最棒")
    return other, best
