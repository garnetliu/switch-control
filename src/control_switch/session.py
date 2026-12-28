"""一次运行的状态：配置、main.toml、叫停的信号。"""

import logging
import threading
import time
from abc import ABC, abstractmethod
from datetime import datetime
from pathlib import Path

from control_switch.clients import (
    CancelledError,
    Discord,
    Log,
    RunFile,
    Screenshot,
)
from control_switch.config import BaseConfig


class Session[ConfigT: BaseConfig, RunFileT: RunFile](ABC):
    """一次运行的状态：配置、这次运行的目录、它的 main.toml、发通知的 Discord、叫停的信号。

    等画面在 Flow 里，每台机器的流程用自己的设备等。
    怎么运行（开线程、开关设备、出错叫停）由 games 里的 Script 管，这里不管。
    每个脚本有自己的 Session：继承 Session[自己的配置类, 自己的 RunFile]，写上 _create_config()、run_file_class()。
    """

    def __init__(self, *, directory: Path):
        """self.config 由 _create_config 建。directory 是这次运行的目录 runs/<脚本>/<名字>/，读它的 main.toml。"""
        self._config = self._create_config()
        self.directory = directory
        self._run_file = self.run_file_class()(directory)
        # 发通知的 Discord 频道，.env 里没写 DISCORD_WEBHOOK_URL 就不发
        self.discord = Discord(self._config.discord_webhook_url)
        # 叫停所有机器的信号：设备的每次调用、等画面时的每次停顿都看它
        self.cancelled = threading.Event()
        self._cancel_lock = threading.Lock()
        self.log = Log(directory)

    @property
    def config(self) -> ConfigT:
        """这个脚本的配置。只读，所以子类的 Session 可以当成父类用（比如交给只认 Session[BaseConfig, RunFile] 的流程）。"""
        return self._config

    @property
    def run_file(self) -> RunFileT:
        """这次运行的 main.toml。只读，原因和 config 一样。"""
        return self._run_file

    @classmethod
    @abstractmethod
    def run_file_class(cls) -> type[RunFileT]:
        """这个脚本的 RunFile，main.toml 里只有 script 和 team 的就是 RunFile。"""

    @abstractmethod
    def _create_config(self) -> ConfigT:
        """建这个脚本的配置。"""

    def cancel(self, reason: str) -> None:
        """叫停所有机器：每台在下一次调用设备、或者等画面的停顿里抛 CancelledError。几条线程同时调只记第一个原因。"""
        with self._cancel_lock:
            if self.cancelled.is_set():
                return
            self.cancelled.set()
        logging.warning(f"叫停所有机器：{reason}")

    def pause(self, seconds: float) -> None:
        """停 seconds 秒（等画面时两次截图之间、流程里要等一段固定时间时）；停的时候被叫停就马上抛 CancelledError。"""
        if self.cancelled.wait(seconds):
            raise CancelledError

    def save_screenshots(
        self, switch: str, kind: str, label: str, screenshots: list[Screenshot]
    ) -> Path:
        """把一组截图按顺序存进这次运行的目录下的 <机器名>/<kind>/<时间>-<label>/，返回这个文件夹。

        最后一张画上检查过的区域，其余存原图：框和说明会盖住检查的地方，存原图才能拿来重新算。
        label 里的 / 换成全角的 ／，不然会被当成多一层目录。
        """
        label = label.replace("/", "／")
        folder = self.directory / switch / kind / f"{time.strftime('%Y%m%d-%H%M%S')}-{label}"
        for index, screenshot in enumerate(screenshots, start=1):
            taken = datetime.fromtimestamp(screenshot.time)
            path = folder / f"{index:03d}-{taken:%H%M%S-%f}.jpg"
            if index == len(screenshots):
                screenshot.save_with_marks(path)
            else:
                screenshot.save(path)
        return folder
