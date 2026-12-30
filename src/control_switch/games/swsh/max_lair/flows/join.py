"""Join：开新的一局，一直到选好首发、知道走哪条路线。"""

import logging
import random
import string
from collections.abc import Sequence
from functools import partial

from control_switch.clients import WaitTimeoutError
from control_switch.flows import Flow, MenuMoveCursor
from control_switch.screens import BlackScreen
from control_switch.types import Button

from ..clients import MaxLairSwitch, Planner
from ..screens import (
    BossMenu,
    CodeKeypad,
    CodeKeypadSelected,
    CodeKeypadTyped,
    LobbyCodeMenu,
    LobbyCodeSet,
    LobbyConnecting,
    LobbyGone,
    LobbyJoined,
    LobbyJoinedGone,
    LobbyReady,
    LobbyStart,
    OreCount,
    SaveMenu,
    StarterMenu,
    StarterSeed,
)
from ..session import MaxLairSession
from .read_map import ReadMap


class Join(Flow[MaxLairSession, MaxLairSwitch, str]):
    """从研究员面前开始，依次：选神兽进大厅、组队开始、按 seed 算好这一局、选首发、读路线图，返回 path。"""

    # 组队密码有几位
    CODE_LENGTH = 8

    def run(self) -> str:
        logging.info("join => 开始新的一局")
        self._enter_lobby()
        self._form_team()
        self._plan_round()
        self._choose_starter()
        self._read_map()
        return "path"

    # 1. 进大厅

    def _enter_lobby(self) -> None:
        """换一个新的日志文件，清掉上一局的数据，和研究员说话，读极矿石，选好神兽，进大厅。"""
        self._sw.log.new_file(self._switch.name)
        self._sw.run_file.clear_round(self._switch.name)
        self._open_boss_menu()
        self._log_items()
        self._choose_boss()

    def _open_boss_menu(self) -> None:
        """从研究员面前一直按 A，到选神兽的菜单；一只神兽都没记下的没有菜单，到问要不要保存。

        要交罚款的，按 A 就交了。看到极矿石的牌子就读数量，没看到的到了菜单再读，记进 main.toml。
        """
        ore = OreCount(self._switch, self._sw.run_file)
        controller = self._switch.controller
        if self.press_until(lambda: controller.click("A", 0), BossMenu(), SaveMenu(), ore) is ore:
            ore.read()
            self.press_until(lambda: controller.click("A", 0), BossMenu(), SaveMenu())
        self._sw.run_file.update_machine(self._switch.name, ore=ore.read())

    def _log_items(self) -> None:
        """把极矿石、抓 boss 和抓普通的宝可梦用的球还有多少写进日志；少了的再写一条警告，并且发到 Discord。"""
        data = self._sw.run_file.machine(self._switch.name)
        logging.info(
            "，".join(
                (f"极矿石 {data.ore} 个", *(f"{ball} {count} 个" for ball, count in data.balls))
            )
        )
        config = self._sw.config
        low = [f"极矿石只剩 {data.ore} 个"] if data.ore < config.min_ore else []
        low += [f"{ball}只剩 {count} 个" for ball, count in data.balls if count < config.min_balls]
        if low:
            self._warn(f"{self._switch.name} 的{'，'.join(low)}")

    def _warn(self, text: str) -> None:
        """写警告，发到 Discord。"""
        logging.warning(text)
        self._sw.discord.send(text, everyone=True)

    def _choose_boss(self) -> None:
        """选好神兽，保存，进大厅。房主选了哪只记进 main.toml。

        房主选 main.toml 里写的，菜单里没有就选第一只。
        别的机器固定选「不指定」：和房主选了不一样的神兽进不了同一个房间，选「不指定」都能进。
        没有菜单、直接问要不要保存的，就是不指定。
        """
        is_host = self._sw.run_file.is_host(self._switch.name)
        # 想选的神兽，空的是「不指定」
        wanted = self._sw.run_file.boss if is_host else ""
        menu = BossMenu()
        boss = self.wait_for(
            (menu, lambda: self._select_boss(menu, wanted)),
            (SaveMenu(), lambda: self._no_boss_menu(wanted)),
        )
        self._sw.run_file.save_chosen_boss(self._switch.name, boss)
        # 选定、保存，按到黑屏就停：多按的 A 会在大厅里选中「大家一起挑战！」
        self.press_until(lambda: self._switch.controller.click("A", 0), BlackScreen())
        self.wait_for(LobbyStart())

    def _select_boss(self, menu: BossMenu, wanted: str) -> str:
        """把光标移到要选的那一项，返回选的神兽，空的是「不指定」。"""
        boss = wanted
        # 「不指定」是最后一项
        item = menu.items() - 1
        if wanted:
            bosses = menu.bosses(self._sw.pokemon.boss_card_names)
            logging.info(f"能选的神兽：{'、'.join(bosses)}")
            if wanted not in bosses:
                # 菜单里没有 main.toml 里写的：选第一只
                boss = bosses[0]
                logging.warning(f"能选的神兽里没有{wanted}，这一局改成打{boss}")
            item = bosses.index(boss)
        MenuMoveCursor(self._sw, self._switch, menu, item).run()
        logging.info(f"选了{boss or '不指定'}")
        return boss

    @staticmethod
    def _no_boss_menu(wanted: str) -> str:
        """研究员没有给选神兽，就是「不指定」，返回空的。"""
        if wanted:
            logging.warning(f"研究员没有给选神兽，这一局不打{wanted}，改成不指定")
        return ""

    # 2. 组队

    def _form_team(self) -> None:
        """在大厅里：房主开房间，队友等开好了进去，都准备好就开始。一台机器、不等真人的直接开始。"""
        if not self._sw.run_file.is_host(self._switch.name):
            self._join_room()
        elif len(self._sw.run_file.team) == 1 and self._sw.run_file.humans == 0:
            self._start_alone()
        else:
            self._open_room()
        logging.info("离开了大厅，这一局开始了")

    def _start_alone(self) -> None:
        """一个人打：选「发起单人挑战！」，另外三个是电脑队友。"""
        MenuMoveCursor(self._sw, self._switch, LobbyStart(), LobbyStart.ALONE).run()
        self.press_until(lambda: self._switch.controller.click("A", 0), LobbyGone())

    def _open_room(self) -> None:
        """房主：随机一个数字，密码每一位都是它（光标只用移一次，输得快），开房间，看到「正在等待连接」再叫队友进来，等队友都准备好了，数好有几个玩家，再准备、开始。

        等自己的机器和 main.toml 里写的几个真人，要等真人的把密码发到 Discord。等到 LobbyReady 的 timeout 还没都准备好，也直接开始。空的位置补上电脑队友。
        """
        run_file = self._sw.run_file
        run_file.link_code = random.choice(string.digits) * self.CODE_LENGTH
        self._enter_link_code()
        self.press_until(lambda: self._switch.controller.click("A", 0), LobbyConnecting())
        logging.info("房间开好了")
        if run_file.humans > 0:
            self._sw.link_code_discord.send(f"组队密码：{run_file.link_code}")
        # 队友在 _join_room 里等着，都到了就一起往下走，队友这时才去取密码
        run_file.all_ready.wait()
        # 房主自己还没准备，不算
        try:
            self.wait_for(LobbyReady(run_file.round.player_count - 1))
        except WaitTimeoutError:
            logging.warning("队友没有都准备好，不等了，直接开始")
        self._count_players()
        # 「准备就绪！」「开始探险」都是按 A；人不够时会问要不要补上电脑队友，选着「是」，也是按 A
        self.press_until(lambda: self._switch.controller.click("A", 0), LobbyGone())

    def _count_players(self) -> None:
        """房主准备之前，数有几个队友准备好了，加上自己，记成这一局的玩家数。"""
        lobby = LobbyReady(0)
        self.wait_for(lobby)
        self._sw.run_file.save_player_count(self._switch.name, lobby.ready() + 1)

    def _join_room(self) -> None:
        """队友：等房主开好房间，再输入房主的密码进去，准备好，等房主开始。"""
        # 等 _open_room 开好房间，密码这时候才有
        self._sw.run_file.all_ready.wait()
        self._enter_link_code()
        self.press_until(lambda: self._switch.controller.click("A", 0), LobbyConnecting())
        self._get_ready()
        self.wait_for(LobbyGone())

    def _get_ready(self) -> None:
        """从「正在等待连接」开始，等到和别的机器进了同一个房间，按「准备就绪！」。"""
        self.wait_for(LobbyJoined())
        self.press_until(lambda: self._switch.controller.click("A", 0), LobbyJoinedGone())
        logging.info("准备好了")

    def _enter_link_code(self) -> None:
        """按 + 打开数字键盘，输入这一局的密码，确认，回到大厅。每一下都看画面确认。"""
        code = self._sw.run_file.link_code
        click = self._switch.controller.click
        self.press_until(lambda: click("PLUS", 0), CodeKeypad())
        # 每一位都是同一个数字，光标只移一次，一直按 A 到输满
        self._select_digit(code[0])
        self.press_until(lambda: click("A", 0), CodeKeypadTyped(len(code)))
        self.press_until(lambda: click("PLUS", 0), LobbyCodeMenu(code))
        self.press_until(lambda: click("A", 0), LobbyCodeSet(code))
        logging.info(f"组队密码是 {code}")

    def _select_digit(self, digit: str) -> None:
        """把光标移到 digit 上，每按一下都等光标离开原来的数字。"""
        selected = CodeKeypadSelected(None)
        self.wait_for(selected)
        while (current := selected.digit()) != digit:
            selected = self.press_until(
                partial(self._switch.controller.click, self._digit_button(current, digit), 0),
                CodeKeypadSelected(current),
            )

    @staticmethod
    def _digit_button(current: str, digit: str) -> Button:
        """光标从 current 往 digit 走的下一下。「0」只在中间一列的最下面，去的时候先换列，离开时先往上。"""
        (row, column), (to_row, to_column) = CodeKeypad.KEYS[current], CodeKeypad.KEYS[digit]
        if current == "0":
            return "DUP"
        if column != to_column:
            return "DRIGHT" if to_column > column else "DLEFT"
        return "DDOWN" if to_row > row else "DUP"

    # 3. 按 seed 算好这一局

    def _plan_round(self) -> None:
        """到了选首发的画面，由一台机器读 seed，记下打的首领、路线图、六只首发的分，所有机器等它写完。"""
        run_file = self._sw.run_file
        seed = StarterSeed(self._switch, run_file, self._sw.pokemon)
        self.wait_for(seed)
        run_file.save_plan(self._switch.name, seed.read())
        run_file.all_ready.wait()

    # 4. 选首发

    def _choose_starter(self) -> None:
        """等轮到这台机器，选画面上打首领分最高的那只，记进这台机器的数据。"""
        menu = StarterMenu()
        self.wait_for(menu)
        starters = self._score_starters(menu.starters(self._sw.pokemon))
        texts = [f"{name} {score:.2f}" for name, score in starters]
        logging.info(f"能选的首发和打首领的分：{'、'.join(texts)}")
        item = max(range(len(starters)), key=lambda index: starters[index][1])
        name = starters[item][0]
        MenuMoveCursor(self._sw, self._switch, menu, item).run()
        self.press_until(
            lambda: self._switch.controller.click("A", 0),
            StarterMenu(item, menu.name(item)),
        )
        self._sw.run_file.add_used_pokemon(self._switch.name, name)
        self._sw.run_file.own_pokemon[self._switch.name] = name
        logging.info(f"选了第 {item + 1} 只{name}")

    def _score_starters(self, shown: Sequence[str]) -> list[tuple[str, float]]:
        """画面上三只的中文名和打首领的分，顺序不变。

        main.toml 里已经有分的直接用，没有的现在算，记进去。
        """
        run_file, data = self._sw.run_file, self._sw.pokemon
        names = [data.pokemon(name_id).name for name_id in shown]
        new = [
            name_id
            for name_id, name in zip(shown, names, strict=True)
            if name not in run_file.starters
        ]
        if new:
            boss = data.find_boss(run_file.round_boss)
            run_file.save_starters(Planner(data).score_starters(boss, new))
        return [(name, run_file.starters[name]) for name in names]

    # 5. 读路线图

    def _read_map(self) -> None:
        """由一台机器看画面读路线图，选好路线，把选的首发写进队伍，所有机器等它写完。"""
        run_file = self._sw.run_file
        ReadMap(self._sw, self._switch).run()
        # 到齐了，每台的首发都选好了
        run_file.all_ready.wait()
        run_file.save_starter_team(self._switch.name)
        run_file.all_ready.wait()
