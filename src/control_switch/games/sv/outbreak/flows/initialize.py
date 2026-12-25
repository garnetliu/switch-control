"""Initialize：开始刷之前，确认大量出现的击败数够了、三明治没过期，不够的先改好。"""

import logging
import time

from control_switch.clients import FlowError, SaveBlockNotFoundError, Switch
from control_switch.flows import Flow, RestartToTitle, ReturnToGame
from control_switch.games.sv.flows import BackToMainMenu, OpenMainMenu, SaveGame
from control_switch.games.sv.screens import Overworld
from control_switch.screens import BlackScreen

from ..clients import OUTBREAK_ACTIVE, OUTBREAK_KNOCKOUTS, PLAY_TIME, SaveBlocks, UInt32Block
from ..session import OutbreakSession


class Initialize(Flow[OutbreakSession, Switch, str]):
    """确认每个大量出现的击败数都够了，再看三明治过没过期，返回下一步。

    要刷的大量出现由人在开始之前走过去站好，这里不管种类和位置。
    1. 前台是朱紫。
    2. 回到野外，开主菜单存档：存档块只在存档时和游戏里的状态同步。
    3. 读 main.toml 里写的那张地图正在发生的大量出现的击败数，不够 knockout_enough 的：重启游戏停在开场，存档读进内存后
       把它们的击败数写成 knockout_count（剩下的就是总数减它），进游戏开主菜单存档，再读一次；还不够抛 RuntimeError。
       进了游戏再改不管用：游戏用的是它开游戏时读进去的那一份，存档时还会把那一份写回来。
       重启之后三明治的效果没了，删掉记录，返回 sandwich。
    4. 都够了：这台机器没有吃三明治的记录、或者吃了超过 sandwich_seconds 秒（游戏时间）返回 sandwich，
       否则返回 check。结束时主菜单开着。
    """

    def __init__(self, sw: OutbreakSession, switch: Switch) -> None:
        super().__init__(sw, switch)
        # OutbreakScript 要读内存，没有内存的机器开设备之后就停了
        assert switch.memory is not None
        self._memory = switch.memory

    def run(self) -> str:
        self._check_game()
        ReturnToGame(self._sw, self._switch).run()
        # 可能停在菜单、对话、野餐里，退到主菜单才能存档
        BackToMainMenu(self._sw, self._switch).run()
        SaveGame(self._sw, self._switch).run()
        low = self._low_knockouts(self._blocks())
        if low:
            logging.info(
                f"击败数不够 {self._sw.config.knockout_enough} 的有 {len(low)} 个，重启改存档"
            )
            self._fill_knockouts()
            low = self._low_knockouts(self._blocks())
            if low:
                raise RuntimeError(f"改完存档还有 {len(low)} 个大量出现的击败数不够")
            self._sw.run_file.clear_sandwich(self._switch.name)
            logging.info("击败数改好了")
            return "sandwich"
        logging.info("击败数都够了")
        play_time = self._blocks().read(PLAY_TIME)
        logging.info(f"游戏时间 {play_time} 秒")
        expired = self._sw.run_file.sandwich_expired(
            self._switch.name, play_time, self._sw.config.sandwich_seconds
        )
        return "sandwich" if expired else "check"

    def _check_game(self) -> None:
        """前台不是朱紫抛 FlowError。"""
        title_id = self._memory.title_id().strip().upper()
        if title_id not in self._sw.config.title_ids:
            raise FlowError(
                f"前台不是朱紫（Title ID {title_id or '没有游戏在运行'}）", self._grab()
            )

    def _blocks(self) -> SaveBlocks:
        return SaveBlocks.locate(self._memory, self._sw.pkhex, self._sw.config.block_pointer)

    def _low_knockouts(self, blocks: SaveBlocks) -> list[UInt32Block]:
        """main.toml 里写的那张地图正在发生的大量出现里，击败数不够 knockout_enough 的，返回它们的击败数块。

        只读这一张地图：每读一个块都要在块表里找一次，很慢。
        """
        enough = self._sw.config.knockout_enough
        region = self._sw.run_file.region
        active = blocks.read(OUTBREAK_ACTIVE[region])
        logging.info(f"{region.label}正在发生 {active} 个大量出现")
        low: list[UInt32Block] = []
        for index, block in enumerate(OUTBREAK_KNOCKOUTS[region][:active]):
            knockouts = blocks.read(block)
            logging.info(f"{region.label}第 {index} 个大量出现：击败数 {knockouts}")
            if knockouts < enough:
                low.append(block)
        return low

    def _fill_knockouts(self) -> None:
        """重启游戏停在开场，等存档读进内存，把击败数不够的写成 knockout_count，进游戏回到野外，开主菜单存档。

        存档只在开游戏时读一次，读进来之后再写就不会被盖掉，写完读回来对得上就是改成功了。
        """
        RestartToTitle(self._sw, self._switch).run()
        blocks = self._wait_save_loaded()
        region = self._sw.run_file.region
        for block in self._low_knockouts(blocks):
            blocks.write(block, self._sw.config.knockout_count)
            # write 写完读回来核对过，到这里就是改成了
            index = OUTBREAK_KNOCKOUTS[region].index(block)
            logging.info(
                f"{region.label}第 {index} 个大量出现：击败数改成 {self._sw.config.knockout_count}"
            )
        # 一直按 A，画面变黑就是在进游戏了
        self.press_until(lambda: self._switch.controller.click("A", 0), BlackScreen())
        self.wait_for(Overworld())
        OpenMainMenu(self._sw, self._switch).run()
        SaveGame(self._sw, self._switch).run()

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
