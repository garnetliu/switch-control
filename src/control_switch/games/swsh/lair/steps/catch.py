"""打赢之后抓宝可梦，普通关再决定要不要换。"""

import logging
import re

from control_switch.actions import press_until, wait_until
from control_switch.games.swsh.lair import readers, run_plan
from control_switch.games.swsh.lair.session import LairSession
from control_switch.games.swsh.lair.team_status import UNKNOWN_POKEMON


def catch(sw: LairSession) -> str:
    """抓当前这只；首领抓完返回 "select_pokemon"，普通对手抓完在换不换的界面决定换不换，返回 "path"。

    读和算分开：「捕捉 / 不捕捉」界面和换不换的界面都调读的函数（readers 里按机器配置决定读不读，只记进 game），
    算换不换只在换不换的界面做（_decide）。
    """
    boss = sw.game.in_boss_battle
    wait_until(
        sw,
        lambda screen: screen.has_text(
            sw.config.rects.catch_option, "捕捉", label="「捕捉 / 不捕捉」"
        ),
        "「捕捉 / 不捕捉」",
    )
    if boss:
        _catch_pokemon(sw, boss)
        sw.game.caught.append(sw.game.boss)
        sw.game.save()
        logging.info("抓了首领，这一局结束")
        return "select_pokemon"
    readers.record_hps_after_battle(sw)
    _catch_pokemon(sw, boss)
    _swap_pokemon(sw)
    sw.game.save()
    return "path"


def _stage_encounter(sw: LairSession) -> str | None:
    """这一关的对手：路线图上这一关记着的（能读内存的是按 seed 算的，没破解的是战斗里读到的）；没记着是 None。"""
    maps = sw.game.maps
    assert maps is not None
    row, col = maps["route"][maps["current_index"]]
    return maps["rows"][str(row)][col]["encounter"] or None


def _caught_name(sw: LairSession, read: str | None) -> str | None:
    """刚抓到的是谁：路线图上这一关记着的优先（战斗里读到的对手，或者按 seed 算的）；没记着就用换不换的界面上读到的 read。
    都没有是 None。
    """
    return _stage_encounter(sw) or read


def _decide(sw: LairSession, read: str | None = None) -> bool:
    """这一关抓到后自己换不换（算和判定都在 run_plan.decide_catch），决定记进 game.choices。

    read 是换不换的界面上读到的刚抓到的那只（没读到或没读过是 None）。
    """
    decision = run_plan.decide_catch(sw, _caught_name(sw, read))
    sw.game.choices.append(decision.take)
    return decision.take


def _catch_pokemon(sw: LairSession, boss: bool) -> None:
    """在「捕捉 / 不捕捉」的界面上选「捕捉」，在选球界面向左翻到要用的球，扔出去。"""
    ball = sw.config.legendary_ball if boss else sw.config.base_ball
    logging.info(f"抓第 {sw.game.num_caught + 1} 只")
    press_until(
        sw,
        lambda: sw.controller.click("A", 0),
        lambda screen: (
            not screen.has_text(sw.config.rects.catch_option, "捕捉", label="「捕捉 / 不捕捉」")
        ),
        "「捕捉」消失",
    )

    image = wait_until(
        sw,
        lambda screen: screen.has_text(sw.config.rects.ball_use, "使用", label="选球界面"),
        "选球界面",
    )

    max_turns = 30
    # 按左这么久球的名字都没变，就是包里只有这一种球
    switch_timeout = 5.0
    for _ in range(max_turns):
        name = image.read_text(sw.config.rects.ball_name, label="球的名字").strip()
        if ball in name:
            break
        try:
            image = press_until(
                sw,
                lambda: sw.controller.click("DLEFT", 0),
                lambda screen, before=name: (
                    screen.read_text(sw.config.rects.ball_name, label="球的名字").strip()
                    not in ("", before)
                ),
                "换到左边那种球",
                timeout=switch_timeout,
            )
        except TimeoutError:
            logging.warning(f"没有{ball}，也没有别的球，扔现在选中的{name}")
            ball = name
            break
    else:
        name = image.read_text(sw.config.rects.ball_name, label="球的名字").strip()
        logging.warning(f"翻了 {max_turns} 下也没找到{ball}，扔现在选中的{name}")
        ball = name
    count = image.read_text(sw.config.rects.ball_count, label="球的数量").strip()
    logging.info(f"选好了{ball}，还有 {count}")
    digits = re.sub(r"\D", "", count)
    if digits:
        sw.game.record_ball(ball, int(digits) - 1)

    press_until(
        sw,
        lambda: sw.controller.click("A", 0),
        lambda screen: not screen.read_text(sw.config.rects.ball_name, label="球的名字").strip(),
        "扔出球，选球界面消失",
    )
    sw.game.num_caught += 1


def _swap_pokemon(sw: LairSession) -> None:
    """等换不换的界面，读界面上的数据，决定换不换，按决定选，等结果并按结果更新队伍。"""
    image = wait_until(
        sw,
        lambda screen: screen.has_text(
            sw.config.rects.swap_options[0], "替换", label="换不换的界面"
        ),
        "换不换的界面",
    )
    read = readers.record_swap_screen(sw, image)
    caught = _caught_name(sw, read)
    recorded = _stage_encounter(sw)
    if recorded and read and recorded != read:
        logging.warning(
            f"换不换的界面上读到刚抓到的是 {read}，路线图上这一关记的是 {recorded}，用后一个"
        )
    sw.game.caught.append(caught or "")
    # 这一关是自己现在这只打的
    sw.game.fielded.append(sw.game.team[0][0])
    _apply_swap(sw, caught, _decide(sw, read))


def _apply_swap(sw: LairSession, caught: str | None, take: bool) -> None:
    """选换或不换，等画面变黑。

    换了就把自己这只记成新抓的、满血（读不出是谁就记成不知道，下一场战斗再读），研究员要用；
    队友换没换这里看不到，等下一场战斗重新读队伍。
    """
    own_name = sw.game.team[0][0]
    new_name = caught or UNKNOWN_POKEMON

    logging.info(f"决定{'换成 ' + new_name if take else '不换，继续用 ' + own_name}")
    # 换按 A，不换按 B，一直按到画面变黑
    press_until(
        sw,
        lambda: sw.controller.click("A" if take else "B", 0),
        lambda screen: screen.is_black(),
        "换不换之后的黑屏",
    )
    if take:
        sw.game.team[0] = (new_name, 1.0)
        sw.game.save()
