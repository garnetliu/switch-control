"""步骤要游戏里的数据都调这里的函数：破解和没破解怎么拿，由这里决定。

能读内存（sw.has_memory）时调 memory.py 里对应的函数；不能读内存时看画面认的调 screen_readers.py，
其余不能读内存的抛 RuntimeError。
用 memory.xxx(sw) 的写法调，测试里才能换掉模块上的函数。
"""

import logging
from collections.abc import Sequence
from dataclasses import dataclass

from control_switch.verify import ImageChecker

from . import memory, screen_readers
from .session import LairSession
from .team_status import TeamStatus

__all__ = [
    "Legends",
    "TeamStatus",
    "log_battle_data",
    "note_ore",
    "read_balls",
    "read_hps_after_battle",
    "read_lair_notes",
    "read_legends",
    "read_opponent",
    "read_ore",
    "read_rentals",
    "read_seed",
    "read_team",
    "record_hps_after_battle",
    "record_swap_screen",
    "try_read_lair_notes",
    "try_read_legends",
]


@dataclass(frozen=True)
class Legends:
    """存档里和神兽有关的数据。

    other_version 是这个版本遇不到的神兽。caught（抓过的神兽）和 ultra_beasts_unlocked
    （究极异兽解锁了没有）读不出来时是 None，原因在 error。
    """

    other_version: tuple[str, ...]
    caught: tuple[str, ...] | None
    ultra_beasts_unlocked: bool | None
    error: str | None = None


def _require_memory(sw: LairSession, what: str) -> None:
    if not sw.has_memory:
        raise RuntimeError(f"没破解的机器还不能{what}（任务 12～14 再做）")


def read_legends(sw: LairSession) -> Legends:
    """读剑还是盾、抓过的神兽、究极异兽解锁了没有。

    不是剑或盾抛 RuntimeError；读不出抓过哪些神兽不抛错，caught 是 None、原因在 error。
    """
    _require_memory(sw, "读存档里的神兽")
    other_version = memory.other_version(sw)
    try:
        caught, unlocked = memory.caught_legends(sw)
    except RuntimeError as error:
        return Legends(other_version, None, None, str(error))
    return Legends(other_version, caught, unlocked)


def read_lair_notes(sw: LairSession) -> list[int]:
    """四个 Lair note 的种类编号。"""
    _require_memory(sw, "读 Lair note")
    return memory.read_lair_notes(sw)


def try_read_legends(sw: LairSession) -> Legends | None:
    """能读内存时同 read_legends；不能读内存返回 None（神兽名单只有按 seed 算租借和首领要用，没破解用配置里的）。"""
    return read_legends(sw) if sw.has_memory else None


def try_read_lair_notes(sw: LairSession) -> list[int] | None:
    """能读内存时同 read_lair_notes；不能读内存返回 None（不知道传说菜单里有哪些首领、什么顺序）。"""
    return read_lair_notes(sw) if sw.has_memory else None


def read_seed(sw: LairSession) -> int:
    """这一局的冒险 seed。"""
    _require_memory(sw, "读 seed")
    return memory.read_seed(sw)


def read_rentals(sw: LairSession) -> list[str]:
    """选宝可梦界面上三只租借宝可梦的 name_id，顺序和界面一样；没破解的看画面认，认不出的那一格是 ""。

    能读内存时读完内存把三只交给 sw.samples.rentals（存样本）。
    """
    if not sw.has_memory:
        return screen_readers.read_rentals(sw)
    name_ids = memory.read_rentals(sw)
    sw.samples.rentals(sw, name_ids)
    return name_ids


def read_team(sw: LairSession) -> TeamStatus:
    """队伍每只是谁、血量比例，和自己的 PP；没破解的看画面认（要在战斗菜单出来的时候调）。

    能读内存时读完内存把队伍交给 sw.samples.battle_team（存样本）。
    """
    if not sw.has_memory:
        return screen_readers.read_team(sw)
    status = memory.read_team(sw)
    sw.samples.battle_team(sw, status)
    return status


def read_hps_after_battle(sw: LairSession) -> list[tuple[str, float]]:
    """打赢之后（「捕捉 / 不捕捉」的界面上）我方四只的血量比例，第一只是自己；极巨化的按普通状态算，倒下的按满血算。"""
    _require_memory(sw, "读打完的血量")
    return memory.read_hps_after_battle(sw)


def record_hps_after_battle(sw: LairSession) -> None:
    """「捕捉 / 不捕捉」的界面上调：能读内存时读打完的血量记进 game.team；不能读内存时什么都不做（血量在换不换的界面看画面读，
    见 record_swap_screen）。读不出来（RuntimeError）记警告，game.team 还是这一场开始时读到的。
    """
    if not sw.has_memory:
        return
    try:
        sw.game.team = read_hps_after_battle(sw)
    except RuntimeError as error:
        logging.warning(f"打完的血量没读出来，用这一场开始时的：{error}")


def record_swap_screen(sw: LairSession, image: ImageChecker) -> str | None:
    """换不换的界面上调，image 是这个界面的截图：不能读内存时看画面读队伍四只的血量记进 game.team，
    返回刚抓到的那只的 name_id（认不出是 None）；能读内存时血量已经在「捕捉 / 不捕捉」的界面读过，
    这里什么都不读，返回 None（刚抓到的是谁由调用的地方按路线图上这一关记着的取）。
    """
    if sw.has_memory:
        return None
    hps = screen_readers.read_swap_hps(sw, image)
    if hps is None:
        logging.warning("换不换的界面上队伍的血量没读全，用原来的")
    else:
        sw.game.team = [(name, hp) for (name, _), hp in zip(sw.game.team, hps)]
    return screen_readers.read_caught(sw, image)


def read_opponent(sw: LairSession) -> str:
    """对手的 name_id；没破解的看画面认。能读内存时读完内存把对手交给 sw.samples.battle_opponent（存样本）。"""
    if not sw.has_memory:
        return screen_readers.read_opponent(sw)
    name_id = memory.read_opponent(sw)
    sw.samples.battle_opponent(sw, name_id)
    return name_id


def log_battle_data(sw: LairSession, names: Sequence[str]) -> None:
    """记回合数据的日志。不能读内存时什么都不做：这只是复盘用的日志。"""
    if sw.has_memory:
        memory.log_battle_data(sw, names)


def note_ore(sw: LairSession, image: ImageChecker) -> None:
    """和科学家对话时每看到一张截图调一次：记下右上角显示着极矿石数量的那一张，read_ore 读的时候用。

    极矿石只在对话的某几句显示，读数量的时候对话早就过去了。能读内存的机器交给 sw.samples.note_ore：存样本要用这一张。
    """
    if sw.has_memory:
        sw.samples.note_ore(sw, image)
    else:
        screen_readers.note_ore(sw, image)


def read_ore(sw: LairSession) -> int | None:
    """极矿石的数量；没破解的看 note_ore 记下的那张截图，右上角没有数量或读不出是 None。

    没破解时这一局只看一次画面，之后再调给同样的结果（见 screen_readers.read_ore）。
    能读内存时每次都读内存，读完把数量交给 sw.samples.ore（存样本）。
    """
    if not sw.has_memory:
        return screen_readers.read_ore(sw)
    count = memory.ore_count(sw)
    sw.samples.ore(sw, count)
    return count


def read_balls(sw: LairSession) -> dict[str, int]:
    """球的数量；没破解的只知道这一局在选球界面看到过哪些球、各多少个，一次都没看到过是空的。

    能读内存时不知道道具编号的球不在结果里。
    """
    if not sw.has_memory:
        return screen_readers.read_balls(sw)
    return memory.ball_counts(sw)
