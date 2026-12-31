"""SelectPokemon：一局结束，查抓到的宝可梦有没有闪光。"""

import logging
import time
from functools import partial

from control_switch.clients import Screenshot
from control_switch.flows import Flow, MenuMoveCursor, RestartGame
from control_switch.screens import BlackScreen

from ..clients import MaxLairSwitch, RoundReport
from ..screens import (
    LeaveNoneMenu,
    PokemonOptions,
    RecordBossMenu,
    Researcher,
    SelectPokemonMenu,
    SelectPokemonMenuDrawn,
    Summary,
    SummaryChanged,
    SummaryDrawn,
)
from ..session import MaxLairSession
from ..types import CaughtPokemon, RoundMessages
from .connect_internet import ConnectInternet
from .decide_keep_path import DecideKeepPath


class SelectPokemon(Flow[MaxLairSession, MaxLairSwitch, str | None]):
    """每台机器都查自己抓到的，有闪光就带走，没有就不带。战报和闪光由负责读的那台发，写的是所有机器的，
    先发再带走或者重启游戏，不等发完。

    下一局用 keep path 的，房主不选，重启游戏，别的机器照常选。
    不重启的，带走、不带走之后把研究员的话按完，停在可以走动的时候：首领的位置都记下来，记录满了的不记。
    每台都带走、不带走或者重启完了，才一起结束。接着打下一局返回 join。
    不打了返回 None：选的是「不指定」，或者有一台出了不止一只闪光，那一台停在列表上等人选。
    """

    def run(self) -> str | None:
        run_file, machine = self._sw.run_file, self._switch.name
        logging.info(f"select_pokemon => 抓到 {len(run_file.round.caught)} 只")
        run_file.save_step(machine, "select_pokemon")
        next_step = self._select() if run_file.round.caught else self._no_catch()
        # 每台都走完了再一起开始下一局。开始下一局会清掉这一局的数据，这时候每台都用完了
        run_file.all_ready.wait()
        return next_step

    def _no_catch(self) -> str | None:
        """一只都没抓到：没有列表，打完直接回到研究员面前。"""
        messages, stop = self._finish_round()
        self._send(messages)
        if self._should_restart():
            self._restart()
        else:
            self._finish_dialogs()
        return None if stop else "join"

    def _select(self) -> str | None:
        """抓到了：在列表上查闪光，带走或者不带走。"""
        self._sw.run_file.shiny_checks[self._switch.name] = self._check_caught()
        messages, stop = self._finish_round()
        self._send(messages)
        if self._should_restart():
            self._restart()
        else:
            self._leave()
        return None if stop else "join"

    # 查闪光

    def _check_caught(self) -> tuple[CaughtPokemon, ...]:
        """从第一只开始看资料页，看完回到列表，截列表的图。"""
        click = self._switch.controller.click
        menu = SelectPokemonMenu()
        MenuMoveCursor(self._sw, self._switch, menu, 0).run()
        options = self.press_until(lambda: click("A", 0), PokemonOptions())
        MenuMoveCursor(self._sw, self._switch, options, options.VIEW).run()
        names = self._sw.pokemon.card_names
        summary = self.press_until(lambda: click("A", 0), Summary(names))
        count = len(self._sw.run_file.round.caught)
        caught: list[CaughtPokemon] = []
        for index in range(count):
            caught.append(self._check_summary(summary, index))
            # 最后一只不用再翻
            if index < count - 1:
                summary = self.press_until(self._push_down, SummaryChanged(names, summary.name()))
        self.press_until(lambda: click("B", 0), menu)
        self._save_list(caught)
        return tuple(caught)

    def _push_down(self) -> None:
        """资料页上往下推一下摇杆，换到下一只。"""
        controller = self._switch.controller
        controller.stick("LEFT", 0, -controller.STICK_MAX, self._sw.config.stick_hold)

    def _check_summary(self, summary: Summary, index: int) -> CaughtPokemon:
        """第 index 只（从 0 开始）是不是闪光。是的话存图，Switch 自己也截一张。"""
        caught = CaughtPokemon(summary.name(), summary.is_shiny(), summary.star_ratio())
        text = f"第 {index + 1} 只{caught.name}{'是' if caught.is_shiny else '不是'}闪光"
        logging.info(f"{text}（{caught.star_ratio:.1%}）")
        if caught.is_shiny:
            drawn = SummaryDrawn(self._sw.pokemon.card_names, caught.name)
            self.wait_for(drawn)
            self._save_image(drawn.screenshot, caught.name, is_shiny=True)
            self._sw.run_file.shiny_images.setdefault(self._switch.name, {})[index] = (
                drawn.screenshot
            )
        return caught

    def _save_list(self, caught: list[CaughtPokemon]) -> None:
        """列表上每只闪光和最后一只各截一张。"""
        for index, pokemon in enumerate(caught):
            if not pokemon.is_shiny and index != len(caught) - 1:
                continue
            MenuMoveCursor(self._sw, self._switch, SelectPokemonMenu(), index).run()
            drawn = SelectPokemonMenuDrawn(index)
            self.wait_for(drawn)
            self._save_image(drawn.screenshot, f"{pokemon.name}-列表", is_shiny=pokemon.is_shiny)
            self._sw.run_file.list_images.setdefault(self._switch.name, {})[index] = (
                drawn.screenshot
            )

    def _save_image(self, image: Screenshot, name: str, *, is_shiny: bool) -> None:
        """存图。闪光的 Switch 自己也截一张。"""
        now = time.strftime("%Y%m%d-%H%M%S")
        directory = self._sw.directory / self._switch.name / ("shiny" if is_shiny else "results")
        image.save(directory / f"{now}-{name}.jpg")
        if is_shiny:
            self._switch.controller.click("CAPTURE", 0)

    # 记下这一局

    def _finish_round(self) -> tuple[RoundMessages | None, bool]:
        """等每台都查完，记下这一局，返回（要发到 Discord 的，不是负责读的那台是 None；打完停不停）。"""
        run_file, machine = self._sw.run_file, self._switch.name
        # 每台都查完了，才知道有没有出闪光
        run_file.all_ready.wait()
        if run_file.is_reader(machine):
            keep, reason = DecideKeepPath(self._sw, self._switch).run()
            run_file.finish_round(machine, keep, reason)
        # 战报要写战绩和 keep path，等记好了再写
        run_file.all_ready.wait()
        messages = self._messages() if run_file.is_reader(machine) else None
        return messages, self._should_stop()

    def _messages(self) -> RoundMessages:
        """要发到 Discord 的两条：战报带每台机器最后一只在列表上的图；每只闪光一段，带它在列表上的图和资料页。"""
        run_file = self._sw.run_file
        report = RoundReport(run_file, self._sw.pokemon).text()
        logging.info(f"\n{report}")
        last_lists: list[bytes] = []
        shinies: list[tuple[str, list[bytes]]] = []
        for name in run_file.team:
            checks = run_file.shiny_checks.get(name, ())
            lists = run_file.list_images.get(name, {})
            if lists:
                last_lists.append(lists[max(lists)].jpeg())
            indexes = [index for index, pokemon in enumerate(checks) if pokemon.is_shiny]
            waiting = "，不止一只，停在列表上等你选" if len(indexes) > 1 else ""
            for index in indexes:
                text = f"{name} 第 {index + 1} 只{checks[index].name}是闪光{waiting}"
                pictures = (lists.get(index), run_file.shiny_images.get(name, {}).get(index))
                shinies.append((text, [image.jpeg() for image in pictures if image is not None]))
        return RoundMessages(report, last_lists, shinies)

    def _should_stop(self) -> bool:
        """打完这一局停不停。"""
        run_file = self._sw.run_file
        if not run_file.chosen_boss:
            logging.info("选的是「不指定」，只打这一局")
            return True
        return any(
            sum(pokemon.is_shiny for pokemon in checks) > 1
            for checks in run_file.shiny_checks.values()
        )

    def _shinies(self) -> list[int]:
        """这台机器抓到的第几只是闪光，从 0 开始。"""
        checks = self._sw.run_file.shiny_checks[self._switch.name]
        return [index for index, pokemon in enumerate(checks) if pokemon.is_shiny]

    # 结束这一局

    def _should_restart(self) -> bool:
        """下一局用 keep path 的，只有房主重启。"""
        run_file = self._sw.run_file
        return run_file.record.keep_path and run_file.is_host(self._switch.name)

    def _leave(self) -> None:
        """带走闪光，没有就不带走。"""
        shinies = self._shinies()
        if len(shinies) > 1:
            logging.warning(f"有 {len(shinies)} 只闪光，停在列表上等人选")
            return
        if shinies:
            self._take(shinies[0])
        else:
            self._take_none()
        self._finish_dialogs()

    def _restart(self) -> None:
        """重启游戏，回到研究员面前。重启之后互联网断开了，要重新连接。"""
        logging.info("用 keep path，重启游戏")
        RestartGame(self._sw, self._switch).run()
        # 研究员还会说话，一直按 B 到可以走动
        self.press_until(partial(self._switch.controller.click, "B", 0), Researcher())
        ConnectInternet(self._sw, self._switch).run()

    def _take(self, index: int) -> None:
        """带走第 index 只，从 0 开始，一直按 A 到黑屏。"""
        MenuMoveCursor(self._sw, self._switch, SelectPokemonMenu(), index).run()
        logging.info(f"带走第 {index + 1} 只")
        self.press_until(partial(self._switch.controller.click, "A", 0), BlackScreen())

    def _take_none(self) -> None:
        """一只都不带走，一直按 A 到黑屏。"""
        logging.info("没有闪光，不带走")
        self.press_until(partial(self._switch.controller.click, "B", 0), LeaveNoneMenu())
        self.press_until(partial(self._switch.controller.click, "A", 0), BlackScreen())

    def _finish_dialogs(self) -> None:
        """一直按 A 把研究员的话按完，到可以走动为止。首领的记录满了、问要删掉哪一条时选「还是先算了」。"""
        press_a = partial(self._switch.controller.click, "A", 0)
        if isinstance(self.press_until(press_a, Researcher(), RecordBossMenu()), RecordBossMenu):
            logging.info("首领的记录满了，不删旧的，这一局的首领不记")
            MenuMoveCursor(self._sw, self._switch, RecordBossMenu(), RecordBossMenu.CANCEL).run()
        self.press_until(press_a, Researcher())

    # 发到 Discord

    def _send(self, messages: RoundMessages | None) -> None:
        """负责读的那台发：先发战报，有闪光再发一条闪光，@所有人只加在闪光那条的开头。战报放在代码块里才对得齐。"""
        if messages is None:
            return
        self._sw.discord.send(f"```\n{messages.report}\n```", images=messages.last_lists)
        if messages.shinies:
            self._sw.discord.send_sections(messages.shinies, everyone=True)
