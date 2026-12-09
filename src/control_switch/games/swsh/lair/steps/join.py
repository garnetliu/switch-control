import logging
import time
import unicodedata
from collections.abc import Callable
from typing import cast

from control_switch.actions import (
    capture,
    press_until,
    wait_until,
)
from control_switch.games.swsh.actions import move_menu_option
from control_switch.games.swsh.lair import readers, run_plan
from control_switch.games.swsh.lair.map import Maps
from control_switch.games.swsh.lair.session import LairSession
from control_switch.games.swsh.verify import menu_last_item, menu_options, menu_selected
from control_switch.verify import ImageChecker
from control_switch.verify.text import levenshtein


def join(sw: LairSession) -> str:
    _prepare_run(sw)
    # 记下开始时间，清掉上一局打到一半的数据
    sw.game.start_run()
    _read_legends(sw)
    boss = _select_target(sw)
    sw.game.unspecified = boss is None
    sw.game.save()
    kept = _select_starter(sw)
    _select_path(sw, kept)
    return "path"


def _prepare_run(sw: LairSession) -> None:
    """每一局开始前的准备：开新日志、清截图、过掉科学家的对话、读极矿石和球。

    游戏要停在科学家面前。一直按 A，把中途退出的罚款提醒（「是 / 否」光标默认在「是」上，
    按 A 就是付）和其它提示都过掉，直到开场白的菜单「现在就出发 / 我想听讲解 / 还是先算了」出现；
    再一直按 B，直到对话框消失。按键超时抛 TimeoutError。
    """
    # 每一局一个日志文件：新的一局从这里开始，换一个新文件
    sw.log.new_round()
    # 上一局没出错，截图丢掉
    sw.frames.clear()
    # 极矿石和球都是这一局读到的，先清掉上一局的
    sw.game.clear_run_readings()

    rects = sw.config.rects

    def opening_menu_shown(screen: ImageChecker) -> bool:
        readers.note_ore(sw, screen)
        return (
            menu_last_item(screen, rects.menu_search, dialog=rects.white_center_line1)
            == "还是先算了"
        )

    def dialog_gone(screen: ImageChecker) -> bool:
        readers.note_ore(sw, screen)
        return not screen.read_text(rects.white_center_line1, label="开场白的对话框")

    press_until(sw, lambda: sw.controller.click("A", 0), opening_menu_shown, "开场白的菜单")
    press_until(sw, lambda: sw.controller.click("B", 0), dialog_gone, "对话框消失")
    # 罚款在上面的对话里已经付过了，这时读到的是付完之后的数量
    ore = readers.read_ore(sw)
    if ore is None:
        logging.info("极矿石：没读到（只有锁定地图、重启游戏后交罚款的那段对话才显示）")
    else:
        sw.game.dynite_ore = ore
        sw.game.save()
        logging.info(f"极矿石还有 {ore} 个")
    counts = readers.read_balls(sw)
    if not counts:
        logging.info("球：没读到")
    for ball in dict.fromkeys((sw.config.base_ball, sw.config.legendary_ball)):
        if ball in counts:
            logging.info(f"抓宝可梦用的{ball}还有 {counts[ball]} 个")
        else:
            logging.warning(f"不知道{ball}的道具编号，没读数量")


def _read_legends(sw: LairSession) -> None:
    """从存档读已经抓到哪些神兽、究极异兽解锁了没有，写进配置：按 seed 算租借和首领要用（见 GameData.lair_legends）。

    先按 Title ID 设 config.lair_other_version（这个版本遇不到的神兽）：不是剑或盾抛 RuntimeError，不吞。
    读不出抓过哪些神兽才用配置里手写的，只记一条警告。
    """
    legends = readers.try_read_legends(sw)
    if legends is None:
        logging.info("读不了内存，不读存档里的神兽（只有按 seed 算租借和首领要用）")
        return
    sw.config.lair_other_version = legends.other_version
    if legends.caught is None or legends.ultra_beasts_unlocked is None:
        logging.warning(
            f"没读出抓过哪些神兽，用配置里写的 {sw.config.lair_caught}：{legends.error}"
        )
        return
    caught, unlocked = legends.caught, legends.ultra_beasts_unlocked
    if set(caught) != set(sw.config.lair_caught):
        logging.info(
            f"存档里抓过的神兽 {caught} 和配置里写的 {sw.config.lair_caught} 不一样，按存档的算"
        )
    if unlocked != sw.config.lair_ultra_beasts_unlocked:
        logging.info(
            f"存档里究极异兽{'解锁了' if unlocked else '没解锁'}，和配置里写的不一样，按存档的算"
        )
    sw.config.lair_caught = caught
    sw.config.lair_ultra_beasts_unlocked = unlocked
    logging.debug(f"抓过的神兽 {caught}，还能遇到 {len(sw.data.lair_legends())} 只")


def _select_target(sw: LairSession):
    """从科学家面前开始对话，在传说菜单里选中 BOSS 并确认，一直到进入选初始宝可梦的界面。

    _prepare_run 已经处理过中途退出的罚款和提醒，并关掉了对话框；这里按 A 重新开始对话：
    开场白 →「现在就出发 / 我想听讲解 / 还是先算了」→ 选「现在就出发」→
    「看来您手边有宝可梦所在位置的记录呢」→「请问您要去找哪个宝可梦呢」→ 传说菜单。
    返回选的是哪只神兽（name_id）。大厅菜单画完之后、选「发起单人挑战！」之前调 plan_run 算好整局的选择。

    BOSS 不在菜单里（刷到闪光带走之后那只就不在列表里了，或者存档改过）时，改成选菜单的第一项，
    这一局就刷它。Lair note 里一只神兽都没记下时，研究员不问找哪只、没有传说菜单，
    这一局就是不指定，返回 None。
    """
    rects = sw.config.rects
    bosses = sw.data.boss_pokemon()
    boss, index = _select_boss(sw, sw.config.boss)
    if index is None:
        if sw.config.boss is not None:
            logging.warning(
                f"Lair note 里一只神兽都没有，没有传说菜单，"
                f"这一局不刷「{bosses[sw.config.boss].name()}」，改成不指定"
            )
        else:
            logging.info("Lair note 里一只神兽都没有，没有传说菜单，这一局不指定")
    else:
        image = press_until(
            sw,
            lambda: sw.controller.click("A", 0),
            lambda screen: _legend_menu_drawn(sw, screen),
            "传说菜单",
            0.5,
        )
        if isinstance(index, str):
            # 没读到 Lair note，菜单里有哪些神兽只能看画面
            texts = [text for text, _ in menu_options(image, rects.menu_search)]
            logging.info(f"传说菜单里的神兽（画面上读的）：{'、'.join(texts[:-1])}")
            if boss is not None:
                boss, index = _find_boss_on_menu(sw, image, boss)
        wanted = "不指定" if boss is None else bosses[boss].name()
        if boss != sw.config.boss:
            logging.warning(
                f"Lair note 里没有「{bosses[cast(str, sw.config.boss)].name()}」，这一局改成刷「{wanted}」"
            )
        # 菜单顺序和 Lair note 一样，按位置选；菜单文字 OCR 会认错（「哞哞」读成「哗眸」）。
        # 没破解不知道位置，按文字找；文字里也没有就选第一项（见 _find_boss_on_menu）
        chosen = move_menu_option(
            sw,
            image,
            index,
            lambda: sw.controller.click("DDOWN", 0),
            "选择传说Boss",
            rects.menu_search,
        )
        logging.info(f"选择传说Boss选中了第 {chosen + 1} 项「{wanted}」")
    # 选好传说之后：「要保存目前为止的冒险记录吗？」→「是 / 否」→ 选「是」保存。
    # 一直按 A 到画面变黑（保存中）就停，参考 lib/game.py 的 _enter_game
    press_until(
        sw,
        lambda: sw.controller.click("A", 0),
        lambda screen: screen.is_black(),
        "保存时画面变黑",
    )
    # 保存要几秒。大厅里选「发起单人挑战！」，队友由电脑来当
    solo = "发起单人挑战！"
    image = wait_until(
        sw,
        lambda screen: _lobby_menu_drawn(sw, screen, solo),
        "极巨大冒险的大厅",
    )
    # 大厅菜单画完了、还没选「发起单人挑战！」：读 seed，把这一局要做的选择都算好
    run_plan.plan_run(sw, boss)
    move_menu_option(
        sw,
        image,
        solo,
        lambda: sw.controller.click("DDOWN", 0),
        "大厅菜单",
        area=sw.config.rects.lobby_menu,
    )
    sw.controller.click("A", 0)
    return boss


def _legend_menu_drawn(sw: LairSession, screen: ImageChecker) -> bool:
    """传说菜单画完了：最后一项是「不指定」，光标在第 1 项上。

    菜单是慢慢变清楚、变大的，半透明时就读得出字，但选项的位置还没到位
    （采集卡的机器上按那时的位置去认光标，多按了一次下，选成了第 2 项）。等第 1 项的底色变黑才算画完。
    """
    rects = sw.config.rects
    if menu_last_item(screen, rects.menu_search, dialog=rects.white_center_line1) != "不指定":
        return False
    options = menu_options(screen, rects.menu_search)
    return menu_selected(screen, [rect for _, rect in options], label="传说菜单的光标") == 0


def _lobby_menu_drawn(sw: LairSession, screen: ImageChecker, solo: str) -> bool:
    """大厅的菜单画完了：正好三项，第 2 项是「发起单人挑战！」，光标在第 1 项上。

    菜单是从旁边滑进来、慢慢变清楚的，半透明时就读得出字，但选项的位置还没到位
    （真机上按那时的位置去认光标，认错了）。等第 1 项的底色变黑才算画完。
    """
    options = menu_options(screen, sw.config.rects.lobby_menu)
    if len(options) != 3 or options[1][0] != solo:
        return False
    return menu_selected(screen, [rect for _, rect in options], label="大厅菜单的光标") == 0


def _select_starter(sw: LairSession) -> bool:
    """选首发，返回是不是沿用了锁定的这张图。

    读到选宝可梦界面上的三只（readers.read_rentals，没破解的看画面认），首发由 run_plan.plan_starter 定：
    能读内存的机器开局在大厅菜单已经按 seed 选好，没破解的在这里按画面选。屏幕只用来看光标停在哪只上，把光标移到选中的那只。
    能读内存时还要核对（run_plan.check_candidates）：读到的三只和 game.candidates 一样就直接选，不一样就多取随机数重算，
    从选首发起重新算。队友等第一场战斗再读（见 battle._read_team），选初始界面读不到队伍地址。
    """
    # 不能用面板高亮判断界面是否出来：刚切出来时面板还在淡入，选中位置会看错
    wait_until(
        sw,
        lambda screen: screen.has_text(
            sw.config.rects.starter_hint, "按顺序选择", label="选宝可梦的界面"
        ),
        "选宝可梦的界面",
    )

    shown = readers.read_rentals(sw)
    run_plan.plan_starter(sw, shown)
    kept = run_plan.check_candidates(sw, shown)
    if not kept:
        _log_map(sw)
    _move_starter_cursor(sw)
    sw.controller.click("A", 0)
    return kept


def _select_path(sw: LairSession, kept: bool) -> None:
    """决定这一局走哪条路线；沿用上一局的路线规划（kept）就不用再选。

    怎么选看机器和有没有 seed，由 run_plan.select_route 定，这里只提供「开场镜头往上移动、一帧一帧看画面」。
    只决定走哪条，真正在岔路口移动光标是下一步 path 的事。
    """
    if kept and cast(Maps, sw.game.maps)["route"]:
        logging.info("沿用上一局的路线规划")
        _log_map(sw)
    elif run_plan.select_route(sw, _scan_opening_shot):
        _log_map(sw)


def _scan_opening_shot(sw: LairSession, on_frame: Callable[[ImageChecker], object]) -> ImageChecker:
    """开场镜头往上移动时一帧一帧截图，每帧交给 on_frame，到路线图出现（「要走哪条路」）为止，返回路线图出现时的那一帧。

    每帧也交给 sw.samples.route_frame（存样本用）。路线图出现时日志记处理了多少帧、用了多久。等了 wait.timeout 秒路线图还没出现抛 TimeoutError。
    """
    wait_until(sw, lambda screen: not screen.is_black(), "开场黑屏结束")
    started = time.monotonic()
    deadline = started + sw.config.wait_timeout
    frames = 0
    while True:
        image = capture(sw, "读地图类型")
        if image.has_text(sw.config.rects.black_center_line1, "要走哪条路", label="岔路口"):
            sw.samples.route_scan_done(sw)
            seconds = time.monotonic() - started
            logging.info(f"开场镜头处理了 {frames} 帧，用了 {seconds:.1f} 秒")
            return image
        sw.samples.route_frame(sw, image)
        on_frame(image)
        frames += 1
        if time.monotonic() >= deadline:
            raise TimeoutError(f"等了 {sw.config.wait_timeout} 秒，路线图一直没有出现")


def _log_map(sw: LairSession) -> None:
    """把租借的六只和整张路线图写进日志。没有租借池（没破解，见 run_plan.plan_starter）不写。"""
    if not sw.game.rental_pool:
        return
    pool = [_name(sw, name_id) for name_id in sw.game.rental_pool]
    logging.info(
        f"租借的六只: 选宝可梦界面 {'、'.join(pool[:3])}；后面补上的 {'、'.join(pool[3:])}"
    )
    logging.info("路线图（* 是选的路线）:\n" + "\n".join(_path_diagram(sw)))


def _path_diagram(sw: LairSession) -> list[str]:
    """把这一局的路线图画成 4 行，画法照搬上游：三层节点从左到右，中间是各种地图类型的连线。

    节点和首领用中文名，选的路线上的节点前面加 *。
    """
    maps = sw.game.maps
    assert maps is not None
    route = {(row, col) for row, col in maps["route"]}
    labels = {
        row: [
            ("*" if (int(row), node["col"]) in route else "") + _name(sw, node["encounter"])
            for node in nodes
        ]
        for row, nodes in maps["rows"].items()
    }
    # 每个节点占一样的宽度，不够的用横线补齐；中文算 2 列
    width = max(_display_width(label) for row in labels.values() for label in row) + 1
    first, second, third = (
        [label + "─" * (width - _display_width(label)) for label in labels[row]]
        for row in ("1", "2", "3")
    )
    # 第 1、2 层之间和第 2、3 层之间的连线，按地图类型不同
    links = {
        "2x3": (["┬──", "└┮═", "─┼─", " └─"], ["┐┌─", "┴┼─", "┐╞═", "┴┴─"]),
        "3x2": (["┬──", "└┬─", "┬┶═", "└──"], ["┬┬─", "┘╞═", "┬┼─", "┘└─"]),
        "2x2": (["┬──", "└──", "┬──", "└──"], ["─┬─", "┐╞═", "┼┼─", "┘└─"]),
    }
    first_links, second_links = links[cast(str, maps["type"])]
    boss = sw.data.boss_pokemon()[sw.game.boss].name()
    sections = (
        [f"     ┌{first[0]}", "起点─┤" + " " * width, f"     └{first[1]}", " " * (6 + width)],
        first_links,
        second,
        second_links,
        [f"{third[0]}┐", f"{third[1]}┼─{boss}", f"{third[2]}┤", f"{third[3]}┘"],
    )
    return ["".join(section[line] for section in sections) for line in range(4)]


def _name(sw: LairSession, name_id: str) -> str:
    """宝可梦的中文名；同名不同样子的在后面标出来。"""
    name = sw.data.pokemon_object(name_id).name(sw.config.language)
    forms = (("-galar", "伽勒尔"), ("-alola", "阿罗拉"), ("-midday", "白昼"), ("-midnight", "黑夜"))
    for suffix, form in forms:
        if name_id.endswith(suffix):
            name += f"（{form}）"
    return name


def _display_width(text: str) -> int:
    """等宽字体下的显示宽度，中文和全角字符算 2 列。"""
    return sum(2 if unicodedata.east_asian_width(char) in ("W", "F") else 1 for char in text)


def _move_starter_cursor(sw: LairSession) -> None:
    """读界面上的三只候选，选得分最高的，把黑色光标移过去。"""

    rects = sw.config.rects.starter_candidates
    image = wait_until(
        sw,
        lambda screen: menu_selected(screen, rects, label="选宝可梦的光标") != -1,
        "选宝可梦的光标",
    )
    for _ in range(len(rects)):
        current = menu_selected(image, rects, label="选宝可梦的光标")
        if current == sw.game.lock_pokemon_index:
            return
        image = press_until(
            sw,
            lambda: sw.controller.click("DDOWN", 0),
            lambda screen, before=current: (
                menu_selected(screen, rects, label="选宝可梦的光标") not in (before, -1)
            ),
            "选宝可梦的光标移一格",
        )
    raise RuntimeError(
        f"选宝可梦的光标移了 {len(rects)} 次，还是没到第 {cast(int, sw.game.lock_pokemon_index) + 1} 只"
    )


def _find_boss_on_menu(sw: LairSession, image: ImageChecker, target: str) -> tuple[str, int | str]:
    """读不了内存时，在传说菜单的文字里找 target，返回 (要刷的 boss 的 name_id, 交给 move_menu_option 的目标)。

    菜单里有 target：返回 (target, 它的中文名)，按文字找。
    菜单里没有（这台机器的 Lair note 里没记它）：改成选菜单第一项，返回 (第一项是哪只首领, 0)；
    第一项的字对不上任何一只首领时抛 RuntimeError。
    """
    bosses = sw.data.boss_pokemon()

    def matches(text: str, name: str) -> bool:
        # 和 move_menu_option 按文字找时一样的标准
        return levenshtein(text, name) <= len(name) / 3

    name = bosses[target].name()
    texts = [text for text, _ in menu_options(image, sw.config.rects.menu_search)]
    if any(matches(text, name) for text in texts):
        return target, name
    if not texts:
        raise RuntimeError("传说菜单里一项都没读到")
    first = next((boss for boss in bosses if matches(texts[0], bosses[boss].name())), None)
    if first is None:
        raise RuntimeError(f"传说菜单第一项「{texts[0]}」认不出是哪只首领，读到的选项: {texts}")
    return first, 0


def _select_boss(sw: LairSession, target: str | None) -> tuple[str | None, int | str | None]:
    """读四个 Lair note，返回 (要刷的 boss 的 name_id, 它在传说菜单里的下标)。

    菜单按 Lair note 的顺序列出里面的 boss（不是 boss 的 note 不出现），最后一项是「不指定」。
    Lair note 里一只 boss 都没有时没有传说菜单，返回 (None, None)；
    target 是 None 就选「不指定」，返回的 name_id 也是 None，首领等读到 seed 再算；
    目标 target 还在就选它，不在就选菜单第一项。
    读不了内存（没读到 Lair note）不知道菜单里有哪些首领：返回 (target, 菜单文字)，下标换成要找的文字
    （目标的中文名，或者「不指定」），由 move_menu_option 按文字在菜单里找；菜单里没有目标时选第一项，
    在菜单出来以后由 _find_boss_on_menu 定。
    """
    species = readers.try_read_lair_notes(sw)
    if species is None:
        text = "不指定" if target is None else sw.data.boss_pokemon()[target].name()
        return target, text
    logging.debug(f"Lair notes: {species}")
    by_species = sw.data.boss_by_species()
    menu = [by_species[number] for number in species if number in by_species]
    bosses = sw.data.boss_pokemon()
    logging.info(f"传说菜单里的神兽：{'、'.join(bosses[boss].name() for boss in menu)}")
    if not menu:
        return None, None
    if target is None:
        return None, len(menu)
    if target in menu:
        return target, menu.index(target)
    return menu[0], 0
