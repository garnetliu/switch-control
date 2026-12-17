"""Initialize：开始刷之前，确认大量出现的击败数够了、三明治没过期，不够的先改好。"""

import logging
import time

from control_switch.clients import Device, SaveBlockNotFoundError
from control_switch.flows import Flow, RestartToTitle, ReturnToGame
from control_switch.games.sv.flows import SaveGame
from control_switch.games.sv.screens import Overworld
from control_switch.screens import BlackScreen

from ..clients import OUTBREAK_ACTIVE, OUTBREAK_KNOCKOUTS, PLAY_TIME, SaveBlocks, UInt32Block
from ..session import OutbreakSession


class Initialize(Flow[OutbreakSession, str]):
    """确认每个大量出现的击败数都够了，再看三明治过没过期，返回下一步。

    要刷的大量出现由人在开始之前走过去站好，这里不管种类和位置。
    1. 前台是朱紫。
    2. 回到野外，存档：存档块只在存档时和游戏里的状态同步。
    3. 读每张地图正在发生的大量出现的击败数，不够 knockout_enough 的：重启游戏停在开场，存档读进内存后
       把它们的击败数写成 knockout_count（剩下的就是总数减它），进游戏存档，再读一次；还不够抛 RuntimeError。
       进了游戏再改不管用：游戏用的是它开游戏时读进去的那一份，存档时还会把那一份写回来。
       重启之后三明治的效果没了，删掉记录，返回 sandwich。
    4. 都够了：这台机器没有吃三明治的记录、或者吃了超过 sandwich_seconds 秒（游戏时间）返回 sandwich，
       否则返回 check。
    """

    def __init__(self, sw: OutbreakSession, device: Device) -> None:
        super().__init__(sw, device)
        # OutbreakScript 要读内存，没有内存的机器开设备之后就停了
        assert device.memory is not None
        self._memory = device.memory

    def run(self) -> str:
        self._check_game()
        ReturnToGame(self._sw, self._device).run()
        # 可能停在菜单、对话里，退回野外才能存档
        self._sw.press_until(
            self._device, lambda: self._device.controller.click("B", 0), Overworld()
        )
        SaveGame(self._sw, self._device).run()
        low = self._low_knockouts(self._blocks())
        if low:
            logging.info(
                f"击败数不够 {self._sw.config.knockout_enough} 的有 {len(low)} 个，重启改存档"
            )
            self._fill_knockouts()
            low = self._low_knockouts(self._blocks())
            if low:
                raise RuntimeError(f"改完存档还有 {len(low)} 个大量出现的击败数不够")
            self._sw.clear_sandwich(self._device.switch)
            logging.info("击败数改好了")
            return "sandwich"
        logging.info("击败数都够了")
        return "sandwich" if self._sandwich_expired(self._blocks()) else "check"

    def _check_game(self) -> None:
        """前台不是朱紫抛 RuntimeError。"""
        title_id = self._memory.title_id().strip().upper()
        if title_id not in self._sw.config.title_ids:
            raise RuntimeError(f"前台不是朱紫（Title ID {title_id or '没有游戏在运行'}）")

    def _blocks(self) -> SaveBlocks:
        return SaveBlocks.locate(self._memory, self._sw.pkhex, self._sw.config.block_pointer)

    def _low_knockouts(self, blocks: SaveBlocks) -> list[UInt32Block]:
        """每张地图正在发生的大量出现里，击败数不够 knockout_enough 的，返回它们的击败数块。"""
        enough = self._sw.config.knockout_enough
        low: list[UInt32Block] = []
        for region, active_block in OUTBREAK_ACTIVE.items():
            active = blocks.read(active_block)
            for index, block in enumerate(OUTBREAK_KNOCKOUTS[region][:active]):
                knockouts = blocks.read(block)
                if knockouts < enough:
                    logging.info(f"{region.label}第 {index} 个大量出现：击败数 {knockouts}")
                    low.append(block)
        return low

    def _fill_knockouts(self) -> None:
        """重启游戏停在开场，等存档读进内存，把击败数不够的写成 knockout_count，进游戏回到野外，存档。

        存档只在开游戏时读一次，读进来之后再写就不会被盖掉，写完读回来对得上就是改成功了。
        """
        RestartToTitle(self._sw, self._device).run()
        blocks = self._wait_save_loaded()
        for block in self._low_knockouts(blocks):
            blocks.write(block, self._sw.config.knockout_count)
        # 一直按 A，画面变黑就是在进游戏了
        self._sw.press_until(
            self._device, lambda: self._device.controller.click("A", 0), BlackScreen()
        )
        self._sw.wait_for(self._device, Overworld())
        SaveGame(self._sw, self._device).run()

    def _wait_save_loaded(self) -> SaveBlocks:
        """重启后反复找存档块、读游戏时间，读到了就是存档读进内存了，返回这时的 SaveBlocks。

        读不到算还没读进来：块表的指针链是 0、块表里没有这个 key（SaveBlockNotFoundError），
        或者读到没映射的地址超时（ConnectionError）。读不到马上再读，每次读内存本身要花时间。
        等了 save_load_timeout 秒还读不到抛 TimeoutError。
        """
        timeout = self._sw.config.save_load_timeout
        deadline = time.monotonic() + timeout
        while True:
            try:
                blocks = self._blocks()
                blocks.read(PLAY_TIME)
                return blocks
            except (SaveBlockNotFoundError, ConnectionError) as error:
                if time.monotonic() >= deadline:
                    raise TimeoutError(
                        f"重启后等了 {timeout} 秒，存档还没读进内存：{error}"
                    ) from error

    def _sandwich_expired(self, blocks: SaveBlocks) -> bool:
        """这台机器没有吃三明治的记录，或者吃了超过 sandwich_seconds 秒（游戏时间）。"""
        now = blocks.read(PLAY_TIME)
        eaten = self._sw.sandwich_eaten_at(self._device.switch)
        if eaten is None:
            logging.info("没有吃三明治的记录")
            return True
        passed = now - eaten
        logging.info(f"三明治吃了 {passed} 秒（游戏时间）")
        return not 0 <= passed < self._sw.config.sandwich_seconds
