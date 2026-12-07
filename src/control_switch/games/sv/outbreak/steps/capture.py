"""capture：重启游戏把人放到闪光旁边，进战斗丢球，抓到后改球、存档。"""

import logging
import math
import time

from control_switch import actions as common_actions
from control_switch.actions import press_until, read_stable
from control_switch.actions.follow import push
from control_switch.games.sv import verify
from control_switch.games.sv.actions import save_game

from ..actions import restart_to_title_screen
from ..keys import PLAYER_POSITION
from ..pokemon_memory import BOX_SLOTS, POKEMON_SIZE, change_ball, read_position
from ..session import OutbreakSession
from ..types import describe


def capture(sw: OutbreakSession) -> str:
    """去抓 scan 读到的那只闪光（sw.target）。

    闪光已经在存档里：重启游戏它还在原来的坐标上。所以不从远处走过去，重启时在标题画面把人的坐标改到它旁边，
    进游戏后朝它走几步碰到它进战斗。战斗里按 X 选球丢出去，一直按 B 过完对话回到野外，
    存档，把球改成 config.keep_ball 再存一次档，推送。
    存档之后队伍和盒子里没有它，是旁边别的宝可梦先撞上来、抓的不是它：它还在存档里就重启再来，最多 3 次。
    抓完接着刷：人已经不在大量出现的中心、重启之后食力也没了，回到 initialize 重新设位置、做三明治。
    """
    config = sw.config
    target = sw.target
    if target is None:
        raise RuntimeError("要去抓的闪光没有记下来：capture 要先由 scan 把读到的闪光放进 sw.target")
    # 碰上的不是它（旁边别的宝可梦先撞上来）时最多再来几次
    attempts = 3
    for attempt in range(attempts):
        sw.frames.clear()
        restart_to_title_screen(sw)
        nearby = sw.blocks.read_overworld()
        # 上一次抓错之后存过档，它可能挪了地方；存档里没有它了就是被打倒或者跑了
        target = next((p for p in nearby if p.ec == target.ec), target if attempt == 0 else None)
        if target is None:
            break
        x, y, z = target.position
        stand_x, stand_z = _stand_spot(
            (x, z),
            [(p.position[0], p.position[2]) for p in nearby if p.ec != target.ec],
            config.capture_distance,
        )
        sw.blocks.write_floats(PLAYER_POSITION, (stand_x, y + config.center_height, stand_z))
        logging.info(f"人挪到{target.name}旁边 ({x:.0f}, {y:.0f}, {z:.0f})")
        # 人就放在它旁边 1 米，一进游戏可能马上被它碰上进战斗、根本看不到野外的画面：
        # 等野外或者战斗菜单，哪个先出来都行（真机上只等野外，战斗菜单开着等了 120 秒超时）
        common_actions.enter_game(sw)
        common_actions.wait_until(
            sw,
            lambda s: verify.is_overworld(s, config) or verify.is_battle_menu(s, config),
            "进游戏之后回到野外或者进了战斗",
            timeout=config.enter_timeout,
        )
        _walk_into(sw, x, z)
        _throw_ball(sw)
        # 抓到之后的对话、图鉴登记都能按 B 过；隔 0.8 秒按一下
        press_until(
            sw,
            lambda: sw.controller.click("B", 0),
            lambda s: verify.is_overworld(s, config),
            "抓到之后回到野外",
            interval=0.8,
            timeout=config.caught_timeout,
        )
        # 先存档：刚抓的那只要存一次档才出现在内存里队伍的数据里（真机上不存档等了 2 分钟都读不到）
        save_game(sw)
        # 不管改不改球，都要确认刚抓的那只真的在队伍或盒子里；没有就是抓的不是它
        caught = _find_and_change_ball(sw, target.ec)
        if caught is None:
            logging.warning(f"第 {attempt + 1} 次抓到的不是那只闪光，再来")
            continue
        if config.keep_ball:
            # 改的是内存，再存一次才进存档
            save_game(sw)
        logging.info(f"抓到了，已经存档：{caught}，{describe(target)}")
        sw.notifier.send_everyone(f"抓到了，已经存档，接着刷：{describe(target)}。{caught}")
        sw.target = None
        return "initialize"
    raise RuntimeError(
        f"试了 {attempts} 次，存档之后队伍和盒子里都没有那只闪光，没抓到：碰上的是旁边别的宝可梦，或者它已经不在了"
    )


def _stand_spot(
    target: tuple[float, float], others: list[tuple[float, float]], distance: float
) -> tuple[float, float]:
    """人站在闪光旁边哪里（x、z）：离它 distance 米的一圈上，挑离别的宝可梦最远的那个方向。

    从那里朝闪光走，先碰到的才是它：真机上固定站在 x 正方向 3 米，中间隔着另一只离闪光 1.2 米的斯魔茶，
    连着两次碰上、抓到的都是那一只。旁边没有别的宝可梦时站在 x 正方向。
    """
    # 一圈上试几个方向
    directions = 16
    spots = [
        (
            target[0] + distance * math.cos(2 * math.pi * i / directions),
            target[1] + distance * math.sin(2 * math.pi * i / directions),
        )
        for i in range(directions)
    ]
    if not others:
        return spots[0]
    return max(spots, key=lambda spot: min(math.dist(spot, other) for other in others))


def _walk_into(sw: OutbreakSession, x: float, z: float) -> None:
    """在野外朝 (x, z) 走，直到进了战斗（出战斗菜单）。走了 battle_timeout 秒还没进抛 TimeoutError。

    不知道镜头朝哪边，先往前推一下摇杆，看人的坐标往哪个方向变，那就是「前」；
    之后每次按「前」和目标方向的夹角推摇杆。左右推反了（人没有朝想走的方向动）就把夹角反过来。
    一直推到战斗菜单出来为止，不看是不是还在野外：闪光就在人旁边时，小地图上它的图标会盖住圆心的黄点，
    野外的判定认不出来（真机上因为这个以为已经碰到了，站着等了 53 秒超时）。放进战斗的动画里推摇杆没有影响。
    """
    config = sw.config
    pointer = config.player_pointer
    deadline = time.monotonic() + config.battle_timeout
    if verify.is_battle_menu(common_actions.capture(sw, "朝闪光走"), config):
        # 一进游戏就被碰上了，已经在战斗里
        return
    # 刚认出野外画面时人还动不了
    time.sleep(config.enter_wait)
    start = read_position(sw.memory, pointer)
    push(sw, "LEFT", 0.0, 1.0, config.walk_push)
    time.sleep(config.walk_settle)
    moved = read_position(sw.memory, pointer)
    forward = (moved[0] - start[0], moved[2] - start[2])
    if math.hypot(*forward) < 0.05:
        # 没动：可能已经被它碰到了，下面看画面
        forward = (1.0, 0.0)
    side = 1.0
    while not verify.is_battle_menu(common_actions.capture(sw, "朝闪光走"), config):
        if time.monotonic() >= deadline:
            raise TimeoutError(f"朝闪光走了 {config.battle_timeout} 秒，还没进战斗")
        here = read_position(sw.memory, pointer)
        wanted = (x - here[0], z - here[2])
        angle = side * math.atan2(
            forward[0] * wanted[1] - forward[1] * wanted[0],
            forward[0] * wanted[0] + forward[1] * wanted[1],
        )
        push(sw, "LEFT", math.sin(angle), math.cos(angle), config.walk_push)
        time.sleep(config.walk_settle)
        after = read_position(sw.memory, pointer)
        step = (after[0] - here[0], after[2] - here[2])
        if math.hypot(*step) > 0.05 and step[0] * wanted[0] + step[1] * wanted[1] < 0:
            side = -side


def _throw_ball(sw: OutbreakSession) -> None:
    """战斗菜单上按 X 出球的列表，按右一个个换到 config.throw_ball，按 A 丢出去。"""
    config = sw.config
    # 战斗里按 X 出来的球的列表：选中的球的名字
    ball_name = ((0.36, 0.68), (0.64, 0.745))
    # 球的列表是循环的，最多看这么多个
    limit = 40
    press_until(
        sw,
        lambda: sw.controller.click("X", 0),
        lambda s: bool(s.read_text(ball_name, label="球的名字")),
        "球的列表",
        interval=1.5,
    )
    for _ in range(limit):
        name = read_stable(
            sw, lambda s: s.read_text(ball_name, label="球的名字") or None, "选中的球"
        )
        if config.throw_ball in name:
            sw.controller.click("A", 0)
            logging.info(f"丢出{config.throw_ball}")
            return
        sw.controller.click("DRIGHT", 0.3)
    raise RuntimeError(f"球的列表里看了 {limit} 个也没有{config.throw_ball}")


def _find_and_change_ball(sw: OutbreakSession, ec: int) -> str | None:
    """找刚抓到的那只（加密常数是 ec），config.keep_ball 不空就把它的球改成 keep_ball，返回一句说明。
    要先存过档才找得到。

    队伍没满时它在队伍里，满了在盒子里：先找队伍的每一格，再一个盒子一个盒子找。都没有返回 None。
    """
    config = sw.config
    ball = config.keep_ball
    sw.blocks.locate()
    base = config.party_pointer
    for slot in range(config.party_size):
        pointer = (*base[:2], base[2] + 8 * slot, *base[3:])
        found = change_ball(sw.memory, sw.pkhex, pointer, 1, ec, ball)
        if found is not None:
            return f"队伍第 {slot + 1} 只{found.name}" + _ball_text(found.ball, ball)
    for box in range(config.box_count):
        # 盒子是连着放的，最后一级的偏移往后加
        pointer = (
            *config.box_pointer[:-1],
            config.box_pointer[-1] + box * BOX_SLOTS * POKEMON_SIZE,
        )
        found = change_ball(sw.memory, sw.pkhex, pointer, BOX_SLOTS, ec, ball)
        if found is not None:
            row, col = divmod(found.index, config.box_columns)
            return f"盒子 {box + 1} 第 {row + 1} 行第 {col + 1} 列{found.name}" + _ball_text(
                found.ball, ball
            )
    return None


def _ball_text(before: str, after: str) -> str:
    """改球的说明：原来是什么球、改成了什么；没改球（after 是空的）只说原来的球。"""
    return f"的球从{before}改成{after}" if after else f"的球是{before}，没有改球"
