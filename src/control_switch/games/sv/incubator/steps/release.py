"""放生：孵完一盒之后，查闪光、换亲代、放生、换回野餐队伍、存档。"""

import logging
import time
from functools import cache
from importlib.resources import files

import cv2
import numpy as np

from control_switch.actions import capture, press_until, read_stable, restart, wait_until
from control_switch.games.sv import actions
from control_switch.games.sv import verify as sv_verify
from control_switch.verify import ImageChecker

from .. import verify
from ..actions import (
    box_drop,
    box_goto,
    box_hold,
    box_move_cursor,
    option_move,
    read_mon,
    read_species,
    swap_team,
)
from ..config import IncubatorConfig
from ..session import IncubatorSession
from ..types import Cursor, Mon, TeamType


def release(sw: IncubatorSession) -> str:
    """孵蛋队伍孵完之后：

    1. 队伍里除了带队的还有宝可梦，先放进放蛋的盒子。
    2. 放蛋的盒子里一只都没有：换回野餐队伍，存档，去拿蛋。
    3. 有：亲代的特性、六项、性格没有全和目标一样，就找比亲代好的：设置了 ability_target 先比特性，
       再比目标不是「最棒」的几项对上的数，再比性格，最后比「最棒」的几项；
       再看有没有要留的：闪光，或者六项全和 iv_target 一样的。
       - 没有要留的，也不用换亲代：重启游戏回档，回到 initialize 重新判断。
       - 否则：要换亲代就换，要留的放到留东西的盒子，其余的都放生，换回野餐队伍，存档，去拿蛋。
    """
    config = sw.config

    box_goto(sw, sw.boxes.egg)
    slots = _occupied(sw)
    if not slots:
        logging.info("放蛋的盒子里没有宝可梦，换回野餐队伍去拿蛋")
        return _finish(sw)
    mons = _read_box(sw, slots)

    better = None
    # 特性（设置了才算）、个体六项和性格全对上了就不再换亲代
    if sum(sw.parent_matched) < bool(config.ability_target) + len(config.iv_target) + 1:
        candidates = [
            (slot, mon) for slot, mon in mons if mon.matched > sw.parent_matched and not mon.shiny
        ]
        if candidates:
            better = max(candidates, key=lambda item: item[1].matched)

    # 要留的：闪光，或者六项全和 iv_target 一样的；换成亲代的那只不算
    keeps = [
        (slot, mon) for slot, mon in mons if mon.shiny and (better is None or slot != better[0])
    ]

    if better is None and not keeps:
        logging.info("没有要留的，也没有比亲代好的，重启游戏回档")
        restart(sw)
        # restart 在黑屏时就返回了，看画面等游戏加载完回到野外，再等一会儿让人能动
        wait_until(
            sw, lambda s: sv_verify.is_overworld(s, config), "重启之后回到野外", timeout=120.0
        )
        # 存档都是在换回野餐队伍之后存的，回档后队伍是野餐队伍
        sw.team_type = TeamType.FETCH
        return TeamType.FETCH

    if better is not None:
        logging.info(
            f"换亲代：{better[1].name}，特性{better[1].ability}，"
            f"和目标一样的（特性，不是最棒的，性格，最棒的）{better[1].matched}"
        )
        _swap_parent(sw, better[0], better[1])
        sw.parent_matched = better[1].matched
    # 有要留的才去留东西的盒子找空格
    if keeps:
        keep_slots = _empty_slots(sw, sw.boxes.keep)
        for slot, mon in keeps:
            logging.info(
                f"{mon.name}（闪光 {mon.shiny}，特性{mon.ability}，和目标一样的 {mon.matched}）"
                f"放到盒子 {sw.boxes.keep}"
            )
            _move_between_boxes(sw, sw.boxes.egg, slot, sw.boxes.keep, keep_slots.pop(0))
    # 剩下的都放生：换亲代时换下来的旧亲代就在原来那一格
    box_goto(sw, sw.boxes.egg)
    kept = {slot for slot, _ in keeps}
    for slot, _ in mons:
        if slot in kept:
            continue
        box_move_cursor(sw, *slot)
        _release_one(sw, slot[2])
    return _finish(sw)


def _finish(sw: IncubatorSession) -> str:
    """换回野餐队伍，翻到放蛋的盒子，退回野外存档，返回去拿蛋。"""
    swap_team(sw)
    # 野餐收的蛋放进最后看的那个盒子；换队伍停在锚点盒子，不翻回去蛋会放进锚点盒子
    box_goto(sw, sw.boxes.egg)
    actions.exit_to_overworld(sw)
    actions.save_game(sw)
    return TeamType.FETCH


# ---- 读盒子 ----


def _occupied(sw: IncubatorSession) -> list[Cursor]:
    """当前盒子里哪些格子有宝可梦：光标先移到盒子名上（不挡住格子），截一张图看。"""
    box_move_cursor(sw, "other", 0, 0)
    return verify.box_occupied(capture(sw, "盒子里有宝可梦的格子"), sw.config)


def _read_box(sw: IncubatorSession, slots: list[Cursor]) -> list[tuple[Cursor, Mon]]:
    """读当前盒子里 slots 这些格子的宝可梦，返回（格子，宝可梦）。"""
    mons: list[tuple[Cursor, Mon]] = []
    for slot in slots:
        box_move_cursor(sw, *slot)
        mon = read_mon(sw)
        logging.info(f"第 {slot[1]} 行第 {slot[2]} 列：{mon}")
        if mon.shiny:
            _notify_shiny(sw, mon)
        mons.append((slot, mon))
    return mons


def _notify_shiny(sw: IncubatorSession, mon: Mon) -> None:
    """光标在刚读出来的闪光上时截一张图，连同种类、性格、个体对上几项推送出去。"""
    sw.config.shiny_dir.mkdir(parents=True, exist_ok=True)
    path = sw.config.shiny_dir / f"shiny-{time.strftime('%Y%m%d-%H%M%S')}-sv-incubator.jpg"
    capture(sw, "闪光").save(str(path))
    sw.notifier.send_everyone(
        f"孵蛋孵出闪光{mon.name}（{mon.nature}，{mon.ability}，和目标一样的 {mon.matched}），"
        f"会放到盒子 {sw.boxes.keep}",
        [path],
    )


def _empty_slots(sw: IncubatorSession, box: int) -> list[Cursor]:
    """编号是 box 的盒子里所有的空格，从左上角开始。"""
    config = sw.config
    box_goto(sw, box)
    occupied = set(_occupied(sw))
    empty: list[Cursor] = []
    for row in range(config.box_rows):
        for col in range(config.box_columns):
            slot: Cursor = ("slots", row, col)
            if slot not in occupied:
                empty.append(slot)
    return empty


# ---- 拿起、放下 ----


def _move_between_boxes(
    sw: IncubatorSession, source_box: int, source: Cursor, target_box: int, target: Cursor
) -> None:
    """把 source_box 盒子 source 那一格的宝可梦按 Y 拿起来，换到 target_box 盒子放到 target；target 有宝可梦就交换。"""
    box_goto(sw, source_box)
    box_move_cursor(sw, *source)
    box_hold(sw, "Y")
    box_goto(sw, target_box)
    box_move_cursor(sw, *target)
    box_drop(sw)


def _swap_parent(sw: IncubatorSession, slot: Cursor, new: Mon) -> None:
    """换亲代：锚点盒子第 0 行第 1 列的旧亲代用操作菜单的「移动」拿起来，放到放蛋的盒子 slot 那一格，和新亲代 new 交换。

    换完旧亲代身上不能留持有物：带着持有物的操作菜单多一行「收回持有物」，「放生」不在第 4 行，后面放生会选错。
    - 新亲代是第一只性格和 nature_target 一样的：旧亲代的持有物收回包包，新亲代带上不变之石，
      之后孵出来的性格都和它一样。
    - 其余情况：旧亲代的持有物移给新亲代。
    """
    config = sw.config
    box_goto(sw, sw.boxes.anchor)
    box_move_cursor(sw, "slots", 0, 1)
    # 光标默认在第 0 行「移动」
    _choose_operation(sw, 1, 0)
    has_item = read_stable(sw, verify.operation_has_item, "操作菜单有没有「收回持有物」")
    # 多按一下 A 会把刚拿起来的放回原处，隔 1 秒才补按
    press_until(
        sw, lambda: sw.controller.click("A", 0), verify.is_box_selecting, "拿起旧亲代", interval=1.0
    )
    wait_until(sw, lambda s: verify.box_cursor(s, config) is not None, "拿起来之后光标的箭头")
    box_goto(sw, sw.boxes.egg)
    box_move_cursor(sw, *slot)
    box_drop(sw)
    # 交换完光标还在这一格，上面是旧亲代
    if new.matched[2] and not sw.parent_matched[2]:
        if has_item:
            logging.info("旧亲代的持有物收回包包")
            _take_item(sw)
        logging.info(f"新亲代的性格是{new.nature}，带上不变之石")
        box_goto(sw, sw.boxes.anchor)
        box_move_cursor(sw, "slots", 0, 1)
        _give_item(sw, "不变之石")
        _switch_tab(sw, 0, "整理")
    elif has_item:
        logging.info("旧亲代带着持有物，移给新亲代")
        _move_item(sw, sw.boxes.anchor, ("slots", 0, 1))


def _take_item(sw: IncubatorSession) -> None:
    """把光标所在宝可梦的持有物收回包包，做完停在「持有物」模式。

    「持有物」模式按 A 出菜单（移动、更换、收回、取消），选第 2 行「收回」，直接收回，没有对话。
    """
    config = sw.config
    _switch_tab(sw, 1, "持有物")
    press_until(
        sw,
        lambda: sw.controller.click("A", 0),
        lambda s: sv_verify.has_dialog_box(s, config),
        "持有物的菜单",
        1,
    )
    # 光标默认在第 0 行「移动」，往下两行是「收回」
    sw.controller.click("DDOWN", 0.3)
    sw.controller.click("DDOWN", 0.3)
    sw.controller.click("A", 0)
    wait_until(sw, lambda s: not sv_verify.has_dialog_box(s, config), "收回持有物")


def _give_item(sw: IncubatorSession, item: str) -> None:
    """让光标所在的、没带持有物的宝可梦带上包包里的 item，做完停在「持有物」模式。

    「持有物」模式按 A 出菜单（携带、取消），选「携带」进包包。包包每次都从第一个口袋「回复」打开，
    按右换到「道具」口袋，往下一个个看右边的道具名找到 item，按 A 出小菜单（携带、取消），再按 A，
    出「让宝可梦携带了……」的对话，按 A 关掉，按 B 回到盒子。
    """
    config = sw.config
    # 包包画面：左上角的口袋名，右边选中的道具名，底下的对话
    title = ((0.035, 0.085), (0.16, 0.14))
    name = ((0.585, 0.495), (0.80, 0.55))
    dialog = ((0.25, 0.74), (0.75, 0.84))
    # 一个口袋里最多看多少个道具
    limit = 400
    _switch_tab(sw, 1, "持有物")
    press_until(
        sw,
        lambda: sw.controller.click("A", 0),
        lambda s: sv_verify.has_dialog_box(s, config),
        "持有物的菜单",
        1,
    )
    # 光标默认在第 0 行「携带」
    sw.controller.click("A", 0)
    wait_until(sw, lambda s: bool(s.read_text(title, label="包包口袋名")), "包包")
    press_until(
        sw,
        lambda: sw.controller.click("DRIGHT", 0),
        lambda s: s.read_text(title, label="包包口袋名") == "道具",
        "包包的「道具」口袋",
        interval=1.0,
    )
    first = read_stable(
        sw, lambda s: s.read_text(name, label="选中的道具") or None, "包包里选中的道具"
    )
    current = first
    for _ in range(limit):
        if item in current:
            break
        sw.controller.click("DDOWN", 0.2)
        current = read_stable(
            sw, lambda s: s.read_text(name, label="选中的道具") or None, "包包里选中的道具"
        )
        if current == first:
            raise RuntimeError(f"包包的「道具」口袋里没有{item}")
    else:
        raise RuntimeError(f"包包的「道具」口袋里看了 {limit} 个也没找到{item}")
    # 第一下 A 出小菜单，第二下 A 选「携带」
    press_until(
        sw,
        lambda: sw.controller.click("A", 0),
        lambda s: "携带了" in s.read_text(dialog, label="携带对话"),
        f"带上{item}",
        interval=1.0,
    )
    sw.controller.click("A", 0)
    wait_until(
        sw, lambda s: "携带了" not in s.read_text(dialog, label="携带对话"), "关掉携带了的对话"
    )
    press_until(
        sw,
        lambda: sw.controller.click("B", 0),
        lambda s: verify.box_tab(s) == 1,
        "从包包回到盒子",
        interval=2.0,
    )


def _move_item(sw: IncubatorSession, box: int, slot: Cursor) -> None:
    """把光标所在宝可梦的持有物移到 box 盒子 slot 那一格的宝可梦身上，移完切回「整理」模式。

    按 X 切到「持有物」模式，按 A 出菜单（移动、更换、收回、取消），选「移动」拿起持有物，
    翻到目标盒子，光标移到目标上按 A 放下。
    """
    config = sw.config
    _switch_tab(sw, 1, "持有物")
    press_until(
        sw,
        lambda: sw.controller.click("A", 0),
        lambda s: sv_verify.has_dialog_box(s, config),
        "持有物的菜单",
        1,
    )
    # 光标默认在第 0 行「移动」
    press_until(
        sw, lambda: sw.controller.click("A", 0), verify.is_box_selecting, "拿起持有物", interval=1.0
    )
    wait_until(sw, lambda s: verify.box_cursor(s, config) is not None, "拿起持有物之后光标的箭头")
    box_goto(sw, box)
    box_move_cursor(sw, *slot)
    box_drop(sw)
    _switch_tab(sw, 0, "整理")


def _switch_tab(sw: IncubatorSession, tab: int, name: str) -> None:
    """按 X 切到第 tab 个模式（0「整理」、1「持有物」、2「对战队伍」，按一下往后换一个），已经在了就不按。"""
    if read_stable(sw, verify.box_tab, "盒子的模式") == tab:
        return
    # 切换有一小段动画，隔 1 秒才补按，不然会多切一个
    press_until(
        sw,
        lambda: sw.controller.click("X", 0),
        lambda s: verify.box_tab(s) == tab,
        f"切到「{name}」模式",
        interval=1.0,
    )


# ---- 放生 ----


def _choose_operation(sw: IncubatorSession, col: int, target: int) -> None:
    """光标在盒子第 col 列的格子上，按 A 出操作菜单，把光标移到第 target 行（移动、查看能力、携带持有物、标记、放生、取消）。"""
    config = sw.config
    press_until(
        sw,
        lambda: sw.controller.click("A", 0),
        lambda s: sv_verify.has_dialog_box(s, config),
        "盒子的操作菜单",
        1,
    )
    option_move(sw, lambda s: _operation_row(s, col), 6, target, "操作菜单选中的一项")


def _release_one(sw: IncubatorSession, col: int) -> None:
    """放生光标所在格子（盒子第 col 列）里的宝可梦：操作菜单选「放生」（第 4 行），确认框选「是」，按 A 过「再见」的对话。"""
    config = sw.config
    name = read_species(sw)
    _choose_operation(sw, col, 4)
    press_until(
        sw,
        lambda: sw.controller.click("A", 0),
        lambda s: sv_verify.is_prompt(s, config),
        "放生确认",
        interval=1,
    )
    # 确认框的光标默认在「否」（第 1 项），移到「是」（第 0 项）
    option_move(sw, lambda s: _prompt_row(s, config), 2, 0, "放生确认选中的一项")
    # 对话框第一行「已将……放生了。」，第二行「再见，……！」
    first_line = ((0.28, 0.75), (0.72, 0.81))
    second_line = ((0.28, 0.81), (0.72, 0.88))
    # 按 A 选「是」，直到第一行出现「放生了」
    press_until(
        sw,
        lambda: sw.controller.click("A", 0),
        lambda s: "放生了" in s.read_text(first_line, label="放生对话"),
        f"已将{name}放生了",
        interval=1,
    )
    wait_until(sw, lambda s: "再见" in s.read_text(second_line, label="放生对话"), f"再见，{name}")
    press_until(
        sw,
        lambda: sw.controller.click("A", 0),
        lambda s: not sv_verify.has_dialog_box(s, config),
        "放生后对话框消失",
        interval=1,
    )
    logging.info(f"放生了{name}")


@cache
def _operation_arrow(height: int) -> tuple[np.ndarray, np.ndarray]:
    """操作菜单选中那一行左边的箭头的模板和掩码：盒子光标的空心倒三角（data/box_cursor.png）转成尖朝右。

    height 是截图的高度，不是 1080 行时按比例缩放。掩码只留三角形那一圈。
    """
    path = files("control_switch.games.sv") / "data" / "box_cursor.png"
    image = cv2.imread(str(path), cv2.IMREAD_UNCHANGED)
    if image is None:
        raise RuntimeError(f"读不到箭头的模板 {path}")
    image = cv2.rotate(image, cv2.ROTATE_90_COUNTERCLOCKWISE)
    if height != 1080:
        scale = height / 1080
        size = (round(image.shape[1] * scale), round(image.shape[0] * scale))
        image = cv2.resize(image, size, interpolation=cv2.INTER_AREA)
    # 缩放后掩码边上会出现半透明的值，过半的才算
    mask = np.where(image[..., 3] >= 128, 255, 0).astype(np.uint8)
    return image[..., :3], cv2.merge([mask] * 3)


def _operation_row(image: ImageChecker, col: int) -> int | None:
    """光标在盒子第 col 列时按 A 出来的操作菜单（移动、查看能力、携带持有物、标记、放生、取消）选中的是第几行；
    认不出返回 None。

    菜单上下位置固定，左右跟着格子的列走，每往右一列移 0.0656。选中那行左边有个尖朝右的箭头，
    每一行框住箭头（第 0 行中心在 0.222，每行隔 0.0556，框比行距高，相邻两行的框有重叠），
    在框里比箭头的模板，取匹配度最高并且超过 0.8 的那一行。
    """
    left = 0.303 + 0.0656 * col
    # 箭头会左右晃 12 像素左右，框比箭头宽 25 像素、高 10 像素
    right = 0.350 + 0.0656 * col
    template, mask = _operation_arrow(image.bgr.shape[0])
    best: tuple[float, int] | None = None
    for row in range(6):
        center = 0.222 + 0.0556 * row
        rect = ((left, center - 0.040), (right, center + 0.040))
        image.mark(rect, "操作菜单箭头")
        area = image.crop(rect, label="操作菜单箭头")
        if area.shape[0] < template.shape[0] or area.shape[1] < template.shape[1]:
            continue
        result = cv2.matchTemplate(area, template, cv2.TM_CCOEFF_NORMED, mask=mask)
        # 整块颜色一样的区域算出来是 nan 或 inf
        score = float(np.nan_to_num(result, nan=0.0, posinf=0.0, neginf=0.0).max())
        if score >= 0.8 and (best is None or score > best[0]):
            best = (score, row)
    return None if best is None else best[1]


def _prompt_row(image: ImageChecker, config: IncubatorConfig) -> int | None:
    """放生确认框选中的是「是」（0）还是「否」（1），两个都不像或都像返回 None。"""
    # 「是」「否」左边箭头的位置，上下差一行
    yes = sv_verify.gradient_arrow(
        image, ((0.7161, 0.5713), (0.7625, 0.6639)), config, "放生确认箭头"
    )
    no = sv_verify.gradient_arrow(
        image, ((0.7161, 0.6269), (0.7625, 0.7195)), config, "放生确认箭头"
    )
    if yes == no:
        return None
    return 0 if yes else 1
