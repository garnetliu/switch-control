"""OreCount：交罚款时右上角显示的极矿石数量。"""

import re

from control_switch.clients import Memory, Screenshot
from control_switch.screens import Screen
from control_switch.types import Rect

from ..clients import Reader


class OreCount(Reader[int], Screen):
    """右上角有「极矿石」的牌子。read() 是极矿石的数量：能读内存的读内存，不能的读牌子上的数字。"""

    ONE_READER = False

    description = "极矿石数量"
    # 和 BossMenu、SaveMenu 一起等，三个要一样
    interval = 0.3
    # 牌子的下边，从左下角到画面最右边
    BOTTOM_LINE: Rect = ((868 / 1280, 45 / 720), (1.0, 51 / 720))
    # 有牌子的都是 1.0，没有的最高 0.4
    MIN_LINE = 0.9
    TITLE: Rect = ((900 / 1280, 6 / 720), (1010 / 1280, 44 / 720))
    TITLE_TEXT = "极矿石"
    COUNT: Rect = ((1210 / 1280, 7 / 720), (1277 / 1280, 43 / 720))

    # 剑盾 1.3.2 里普通道具口袋的内存地址和格数
    POUCH = 0x45067D90
    SLOTS = 550
    # 每格 4 字节：低 11 位是道具编号，第 15 位起 10 位是数量
    SLOT_SIZE = 4
    ORE_ITEM = 1604

    def _read_screen(self) -> int | None:
        """读牌子上的数字，没见过牌子、读不出是 None。"""
        if self._screenshot is None:
            return None
        text = self._screenshot.read_text(self.COUNT, label=self.description)
        digits = re.sub(r"\D", "", text)
        return int(digits) if digits else None

    def _read_memory(self, memory: Memory) -> int:
        """在普通道具口袋里找极矿石有几个，没有是 0。"""
        pouch = memory.peek(self.POUCH, self.SLOTS * self.SLOT_SIZE)
        for start in range(0, len(pouch), self.SLOT_SIZE):
            slot = int.from_bytes(pouch[start : start + self.SLOT_SIZE], "little")
            if slot & 0x7FF == self.ORE_ITEM:
                return slot >> 15 & 0x3FF
        return 0

    def _check(self, screenshot: Screenshot) -> bool:
        line = screenshot.line_ratio(self.BOTTOM_LINE, "horizontal", label="极矿石牌子的下边")
        if line < self.MIN_LINE:
            return False
        title = screenshot.read_text(self.TITLE, label="极矿石牌子的字")
        return self._match_text(title, (self.TITLE_TEXT,)) is not None
