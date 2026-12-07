from control_switch.actions import capture, press_until, read_stable
from control_switch.verify import ImageChecker

from .. import verify
from ..session import IncubatorSession
from ..types import Mon
from .read_species import read_species


def read_mon(sw: IncubatorSession) -> Mon:
    """读光标所在格子里的宝可梦：种类、和目标一样的项数、是不是闪光、性格。蛋的项数是 (-1, -1, -1)，性格是空的。"""
    name = read_species(sw)
    if name == "蛋":
        return Mon(name, (-1, -1, -1), False, "")
    shiny = _read_shiny(sw)
    ivs = _read_ivs(sw)
    if ivs is None:
        return Mon(name, (-1, -1, -1), shiny, "")
    nature = read_stable(sw, _nature, "面板的性格")
    other, best = ivs
    return Mon(name, (other, int(nature == sw.config.nature_target), best), shiny, nature)


def _nature(image: ImageChecker) -> str | None:
    """面板上「性格」右边那一格的字，读不出返回 None。"""
    return image.read_text(((0.755, 0.535), (0.86, 0.58)), label="性格") or None


def _read_shiny(sw: IncubatorSession) -> bool:
    """面板上有没有闪光的星星，连着几帧一样才算。"""
    return read_stable(sw, verify.panel_shiny, "闪光的星星")


def _read_ivs(sw: IncubatorSession) -> tuple[int, int] | None:
    """切到评定页，数六项判定词里和 iv_target 一样的有几项：不在评定页就按 PLUS 切过去。

    返回（目标不是「最棒」的对上几项，目标是「最棒」的对上几项）。
    按了 3 秒还切不到评定页，说明游戏里评定功能没解锁，返回 None。
    """
    image = capture(sw, "评定页")
    if not verify.is_judge_page(image):
        try:
            image = press_until(
                sw,
                lambda: sw.controller.click("PLUS", 0),
                verify.is_judge_page,
                "评定页",
                timeout=3.0,
            )
        except TimeoutError:
            return None
    hp, attack, defense, speed, sp_defense, sp_attack = verify.panel_stats(image)
    # panel_stats 按面板上的位置排，换成 iv_target 的顺序
    stats = (hp, attack, defense, sp_attack, sp_defense, speed)
    pairs = list(zip(sw.config.iv_target, stats, strict=True))
    other = sum(word in text for word, text in pairs if word != "最棒")
    best = sum(word in text for word, text in pairs if word == "最棒")
    return other, best
