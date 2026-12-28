"""MaxLairSession：极巨大冒险这次运行的状态。"""

import logging
from collections.abc import Sequence
from pathlib import Path

from control_switch.session import Session

from .clients import MaxLairRunFile, PokemonData
from .config import MaxLairConfig


class MaxLairSession(Session[MaxLairConfig, MaxLairRunFile]):
    """极巨大冒险这次运行的状态，多了一份宝可梦的数据。所有机器共用的数据在 run_file 里。"""

    def __init__(self, *, directory: Path):
        super().__init__(directory=directory)
        self.pokemon = PokemonData()

    def cancel(self, reason: str) -> None:
        """叫停所有机器，在等别的机器的也打断。"""
        super().cancel(reason)
        self.run_file.all_ready.abort()

    def notify(self, text: str, *, everyone: bool = False, images: Sequence[bytes] = ()) -> None:
        """发到 Discord，参数和 Discord.send 一样。发不出去只写日志，照常往下打。"""
        try:
            self.discord.send(text, everyone=everyone, images=images)
        except RuntimeError:
            logging.exception("Discord 发不出去")

    def notify_sections(
        self, sections: Sequence[tuple[str, Sequence[bytes]]], *, everyone: bool = False
    ) -> None:
        """发一条分成几段的消息到 Discord，参数和 Discord.send_sections 一样。发不出去只写日志，照常往下打。"""
        try:
            self.discord.send_sections(sections, everyone=everyone)
        except RuntimeError:
            logging.exception("Discord 发不出去")

    def _create_config(self) -> MaxLairConfig:
        return MaxLairConfig()

    @classmethod
    def run_file_class(cls) -> type[MaxLairRunFile]:
        return MaxLairRunFile
