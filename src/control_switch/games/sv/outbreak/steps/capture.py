"""capture：重启游戏把人放到闪光旁边，进战斗丢球，抓到后改球、存档。"""

import logging
import math
import time

from control_switch.flow import (
    capture as screenshot,
)
from control_switch.flow import (
    enter_game,
    press_until,
    read_stable,
    restart_to_title,
    wait_until,
)
from control_switch.games.sv import verify
from control_switch.games.sv.actions import save_game
from control_switch.games.sv.outbreak.blocks import PLAYER_POSITION

from ..session import OutbreakSession

# 战斗里按 X 出来的球的列表：选中的球的名字
_BALL_NAME = ((0.36, 0.68), (0.64, 0.745))


def capture(sw: OutbreakSession) -> str:
    """去抓 scan 读到的那只闪光（sw.target）。

    闪光已经在存档里：重启游戏它还在原来的坐标上。所以不从远处走过去，重启时在标题画面把人的坐标改到它旁边，
    进游戏后朝它走几步碰到它进战斗。战斗里按 X 选球丢出去，一直按 B 过完对话回到野外，
    把球改成 config.keep_ball，存档，推送。
    """
    config = sw.config
    target = sw.target
    assert target is not None
    sw.frames.clear()
    x, y, z = target["position"]
    restart_to_title(sw)
    time.sleep(config.title_wait)
    sw.blocks.locate()
    sw.blocks.write_floats(
        PLAYER_POSITION, (x + config.capture_distance, y + config.center_height, z)
    )
    logging.info(f"人挪到{target['name']}旁边 ({x:.0f}, {y:.0f}, {z:.0f})")
    enter_game(sw)
    wait_until(
        sw,
        lambda s: verify.is_overworld(s, config),
        "进游戏之后回到野外",
        timeout=config.enter_timeout,
    )
    _walk_into(sw, x, z)
    _throw_ball(sw)
    # 抓到之后的对话、图鉴登记都能按 B 过；隔 0.8 秒按一下
    press_until(
        sw,
        lambda: sw.click("B", 0),
        lambda s: verify.is_overworld(s, config),
        "抓到之后回到野外",
        interval=0.8,
        timeout=config.caught_timeout,
    )
    # 刚认出野外画面时人还动不了
    time.sleep(config.enter_wait)
    sw.blocks.locate()
    caught = _change_ball(sw) if config.keep_ball else "没有改球"
    save_game(sw)
    logging.info(f"抓到了，已经存档：{caught}")
    sw.notifier.send_everyone(f"闪光{target['name']}抓到了，已经存档。{caught}")
    return "done"


def _walk_into(sw: OutbreakSession, x: float, z: float) -> None:
    """在野外朝 (x, z) 走，直到进了战斗（出战斗菜单）。走了 battle_timeout 秒还没进抛 TimeoutError。

    不知道镜头朝哪边，先往前推一下摇杆，看人的坐标往哪个方向变，那就是「前」；
    之后每次按「前」和目标方向的夹角推摇杆。左右推反了（人没有朝想走的方向动）就把夹角反过来。
    离开野外的画面（碰到了，在放进战斗的动画）就不再读坐标、不再推，等战斗菜单。
    """
    config = sw.config
    pointer = config.player_pointer
    deadline = time.monotonic() + config.battle_timeout
    # 刚认出野外画面时人还动不了
    time.sleep(config.enter_wait)
    start = sw.blocks.read_position(pointer)
    sw.push("LEFT", 0.0, 1.0, config.walk_push)
    time.sleep(config.walk_settle)
    moved = sw.blocks.read_position(pointer)
    forward = (moved[0] - start[0], moved[2] - start[2])
    if math.hypot(*forward) < 0.05:
        # 没动：可能已经被它碰到了，下面看画面
        forward = (1.0, 0.0)
    side = 1.0
    while verify.is_overworld(screenshot(sw, "朝闪光走"), config):
        if time.monotonic() >= deadline:
            raise TimeoutError(f"朝闪光走了 {config.battle_timeout} 秒，还没进战斗")
        here = sw.blocks.read_position(pointer)
        wanted = (x - here[0], z - here[2])
        angle = side * math.atan2(
            forward[0] * wanted[1] - forward[1] * wanted[0],
            forward[0] * wanted[0] + forward[1] * wanted[1],
        )
        sw.push("LEFT", math.sin(angle), math.cos(angle), config.walk_push)
        time.sleep(config.walk_settle)
        if not verify.is_overworld(screenshot(sw, "朝闪光走"), config):
            break
        after = sw.blocks.read_position(pointer)
        step = (after[0] - here[0], after[2] - here[2])
        if math.hypot(*step) > 0.05 and step[0] * wanted[0] + step[1] * wanted[1] < 0:
            side = -side
    wait_until(
        sw,
        lambda s: verify.is_battle_menu(s, config),
        "和闪光进战斗",
        timeout=config.battle_timeout,
    )


def _throw_ball(sw: OutbreakSession) -> None:
    """战斗菜单上按 X 出球的列表，按右一个个换到 config.throw_ball，按 A 丢出去。"""
    config = sw.config
    # 球的列表是循环的，最多看这么多个
    limit = 40
    press_until(
        sw,
        lambda: sw.click("X", 0),
        lambda s: bool(s.read_text(_BALL_NAME)),
        "球的列表",
        interval=1.5,
    )
    for _ in range(limit):
        name = read_stable(sw, lambda s: s.read_text(_BALL_NAME) or None, "选中的球")
        if config.throw_ball in name:
            sw.click("A", 0)
            logging.info(f"丢出{config.throw_ball}")
            return
        sw.click("DRIGHT", 0.3)
    raise RuntimeError(f"球的列表里看了 {limit} 个也没有{config.throw_ball}")


def _change_ball(sw: OutbreakSession) -> str:
    """把队伍里最后一只（刚抓到的）的球改成 config.keep_ball，返回一句说明。队伍满了抓到的进了盒子，不改。"""
    config = sw.config
    base = config.party_pointer
    for slot in reversed(range(config.party_size)):
        pointer = (*base[:2], base[2] + 8 * slot, *base[3:])
        changed = sw.blocks.set_party_ball(pointer, config.keep_ball)
        if changed is None:
            continue
        if slot == config.party_size - 1:
            # 队伍本来就是满的，最后一格不是刚抓的：把它的球改回去
            sw.blocks.set_party_ball(pointer, changed[1])
            return "队伍是满的，抓到的进了盒子，球没有改"
        return f"队伍第 {slot + 1} 只{changed[0]}的球从{changed[1]}改成{config.keep_ball}"
    return "队伍里没有宝可梦，球没有改"
