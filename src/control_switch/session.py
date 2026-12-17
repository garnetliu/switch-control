"""一次运行的状态：配置、main.toml 里的设置、叫停的信号；等画面：把截图喂给画面对象。"""

import logging
import threading
import time
import tomllib
from abc import ABC, abstractmethod
from collections.abc import Callable, Sequence
from pathlib import Path
from typing import Any, Generic, TypeVar

from control_switch.clients import (
    CancelledError,
    Device,
    RunFileError,
    ScreenMismatchError,
    Screenshot,
    WaitTimeoutError,
)
from control_switch.config import RUN_FILE, BaseConfig
from control_switch.screens import Screen

# 等的画面：detect 传进来什么画面类，返回的就是什么画面类
ScreenT = TypeVar("ScreenT", bound=Screen)
# 等到画面之后的处理函数的返回值
T = TypeVar("T")
# 这个脚本的配置类。只读不改，所以子类的 Session 可以当成父类用（比如交给只认 Session[BaseConfig] 的流程）
ConfigT_co = TypeVar("ConfigT_co", bound=BaseConfig, covariant=True)


class Session(ABC, Generic[ConfigT_co]):
    """一次运行的状态和流程里用的工具：sw.config、sw.wait_for(device, (画面, 处理函数))。

    状态：配置、这次运行的目录、main.toml 里的设置（script、team、脚本自己的项）、叫停的信号。
    工具：等画面（detect、wait_for、press_until）。
    怎么运行（开线程、开关设备、出错叫停）由 games 里的 Script 管，这里不管。
    每个脚本有自己的 Session：继承 Session[自己的配置类]，写上 _create_config()；main.toml 有自己的项时覆盖 take、_load_settings。
    """

    def __init__(self, *, directory: Path):
        """self.config 由 _create_config 建。directory 是这次运行的目录 runs/<脚本>/<名字>/，读它的 main.toml。"""
        self.config = self._create_config()
        self.directory = directory
        self._load_settings()
        # 叫停所有机器的信号：设备的每次调用、等画面时的每次停顿都看它
        self.cancelled = threading.Event()
        self._cancel_lock = threading.Lock()

    @classmethod
    def take(cls, directory: Path, script: str) -> None:
        """建一次运行：建 directory，写 main.toml，script 是脚本名，team 留空，用的人自己填。

        脚本在 main.toml 里有自己多出来的设置时覆盖它。
        """
        directory.mkdir(parents=True)
        (directory / RUN_FILE).write_text(
            f'script = "{script}"\n'
            '# 用哪几台机器，写 switches.toml 里 [switch.名字] 的名字，例如 ["lite", "living"]\n'
            "team = []\n",
            encoding="utf-8",
        )

    @abstractmethod
    def _create_config(self) -> ConfigT_co:
        """建这个脚本的配置。"""

    def _read_run_file(self) -> dict[str, Any]:
        """把 directory 里的 main.toml 读成一张表。没有这个文件、格式不对抛 RunFileError。"""
        path = self.directory / RUN_FILE
        if not path.exists():
            raise RunFileError(f"没有 {path}，先建这次运行")
        try:
            return tomllib.loads(path.read_text(encoding="utf-8"))
        except tomllib.TOMLDecodeError as error:
            raise RunFileError(f"{path} 格式不对：{error}") from None

    def _load_settings(self) -> None:
        """从 main.toml 读出来的表里取 script 和 team 并检查，写错了抛 RunFileError（path 用在报错里）。

        每个游戏、每个脚本的 Session 覆盖它：先调父类，再取自己多出来的项。
        """
        settings = self._read_run_file()
        path = self.directory / RUN_FILE
        script = settings.get("script")
        if not isinstance(script, str) or not script:
            raise RunFileError(f'{path} 里要写 script（脚本名），例如 script = "swsh/max-lair"')
        team = settings.get("team")
        example = 'team = ["living"]'
        if not isinstance(team, list) or not all(isinstance(name, str) for name in team):
            raise RunFileError(
                f"{path} 的 team 要写成机器名的数组，例如 {example}，现在是 {team!r}"
            )
        if not team:
            raise RunFileError(f"{path} 的 team 是空的，至少写一台机器，例如 {example}")
        if len(set(team)) != len(team):
            raise RunFileError(f"{path} 的 team 里有重复的机器名：{team}，每台只能写一次")
        self.script = script
        self.team = tuple(team)

    @classmethod
    def detect(cls, device: Device, *screens: ScreenT, required: bool = False) -> ScreenT | None:
        """截一张图交给每个画面，返回第一个满足的画面；都不满足返回 None。

        required：这里必须认出来，都不满足时抛 ScreenMismatchError，报错里写全部画面的说明，带着这张图。
        """
        reached, screenshot = cls._detect_once(device, screens)
        if reached is None and required:
            raise ScreenMismatchError(f"现在的画面不是：{cls._descriptions(screens)}", [screenshot])
        return reached

    @staticmethod
    def _detect_once(
        device: Device, screens: Sequence[ScreenT]
    ) -> tuple[ScreenT | None, Screenshot]:
        """截一张图交给每个画面，返回（第一个满足的画面，没有就是 None；这张图）。

        每个画面都会收到这张图，不是第一个满足就不交给后面的（要连续满足多久的画面要每张都看）。
        """
        screenshot = Screenshot(device.image_source.grab())
        reached = [screen for screen in screens if screen.matches(screenshot)]
        return (reached[0] if reached else None), screenshot

    @staticmethod
    def _descriptions(screens: Sequence[Screen]) -> str:
        return "、".join(screen.description for screen in screens)

    def wait_for(
        self,
        device: Device,
        *cases: Screen | tuple[Screen, Callable[[], T]],
    ) -> T | None:
        """一直截 device 这台机器的图，等 cases 里的画面；先等到哪个，有处理函数就调它，返回处理函数的结果。

        cases：画面，或者 (画面, 等到之后做什么)；只写画面的，等到了就返回 None。最多等第一个画面的 timeout 秒，
        超时抛 WaitTimeoutError，报错里写全部画面的说明，带着这次截到的全部图。
        两次截图之间等 config.capture_interval 秒。
        """
        screens: list[Screen] = []
        # 和 screens 一一对应，只写了画面的是 None
        handlers: list[Callable[[], T] | None] = []
        for case in cases:
            screen, handle = case if isinstance(case, tuple) else (case, None)
            screens.append(screen)
            handlers.append(handle)
        deadline = time.monotonic() + screens[0].timeout
        screenshots: list[Screenshot] = []
        while True:
            reached, screenshot = self._detect_once(device, screens)
            screenshots.append(screenshot)
            if reached is not None:
                handle = handlers[screens.index(reached)]
                return None if handle is None else handle()
            if time.monotonic() >= deadline:
                raise WaitTimeoutError(
                    f"等了 {screens[0].timeout} 秒，没有等到：{self._descriptions(screens)}",
                    screenshots,
                )
            self._pause(self.config.capture_interval)

    def press_until(self, device: Device, action: Callable[[], None], screen: Screen) -> None:
        """一直做 action（按键、推摇杆），直到等到 screen。

        先截一张图看一眼（已经是了就不做），再做一次 action；做完之后 screen.interval 秒里
        每隔 config.capture_interval 秒截一张，等到就返回，没等到就再做一次。
        最多 screen.timeout 秒，超时抛 WaitTimeoutError，报错里写这个画面的说明，带着这次截到的全部图。
        """
        deadline = time.monotonic() + screen.timeout
        reached, screenshot = self._detect_once(device, [screen])
        screenshots = [screenshot]
        while reached is None:
            action()
            # 到了总超时就不再看了，不然会比 timeout 多等一整个 interval
            retry_at = min(time.monotonic() + screen.interval, deadline)
            while True:
                reached, screenshot = self._detect_once(device, [screen])
                screenshots.append(screenshot)
                if reached is not None or time.monotonic() >= retry_at:
                    break
                # 两次看画面之间等一下：采集卡一秒能截几十帧，不等会一帧接一帧地识别，白占 CPU
                self._pause(self.config.capture_interval)
            if reached is None and time.monotonic() >= deadline:
                raise WaitTimeoutError(
                    f"等了 {screen.timeout} 秒，没有等到：{screen.description}", screenshots
                )

    def cancel(self, reason: str) -> None:
        """叫停所有机器：每台在下一次调用设备、或者等画面的停顿里抛 CancelledError。几条线程同时调只记第一个原因。"""
        with self._cancel_lock:
            if self.cancelled.is_set():
                return
            self.cancelled.set()
        logging.warning(f"叫停所有机器：{reason}")

    def _pause(self, seconds: float) -> None:
        """停 seconds 秒（等画面时两次截图之间、流程里要等一段固定时间时）；停的时候被叫停就马上抛 CancelledError。"""
        if self.cancelled.wait(seconds):
            raise CancelledError
