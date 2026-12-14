"""一次运行：配置、日志、每台现在跑到哪一步；每台机器一条线程跑脚本，叫停所有机器；等画面：把截图喂给画面对象。"""

import logging
import os
import signal
import threading
import time
import tomllib
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterator, Sequence
from contextlib import contextmanager
from datetime import datetime
from pathlib import Path
from typing import Any, ClassVar, TypeVar

from control_switch.clients import (
    CancelledError,
    Device,
    DeviceOpenError,
    Log,
    MachineBusyError,
    MachineLock,
    RunFileError,
    ScreenError,
    ScreenMismatchError,
    Screenshot,
    SwitchesError,
    WaitTimeoutError,
)
from control_switch.config import LOCKS_ROOT, LOGS_ROOT, RUN_FILE, BaseConfig
from control_switch.screens import Screen

# 等的画面：detect 传进来什么画面类，返回的就是什么画面类
ScreenT = TypeVar("ScreenT", bound=Screen)
# 等到画面之后的处理函数的返回值
T = TypeVar("T")


class Session(ABC):
    """一次运行：流程里用 sw 取：sw.config、sw.wait_for(device, (画面, 处理函数))。

    每个脚本有自己的 Session：写上 NAME、run_machine()，默认配置换成自己的配置类。
    run() 给 team 里每台机器开一条线程，线程里从拿锁、开设备到关设备是一条线：
    拿锁 → 开设备 → 等所有机器都打开 → run_machine → 关设备、放锁。
    一台出错叫停所有机器；收到 Ctrl+C 或终止信号也叫停所有机器。被叫停的线程在下一次调用设备时停下，关掉自己的设备。
    """

    # 脚本名：main.toml 里的 script，也是 runs/ 下这个脚本的目录名
    NAME: ClassVar[str]

    # 收到之后叫停所有机器的信号：Ctrl+C 和两个终止信号（SIGKILL 拦不住）
    _STOP_SIGNALS: ClassVar[tuple[signal.Signals, ...]] = (
        signal.SIGINT,
        signal.SIGTERM,
        signal.SIGHUP,
    )

    # 每个脚本都从这一步开始跑，脚本的 STEPS 里必须有它
    FIRST_STEP = "initialize"

    # 这次 run() 里失败了的机器，每次 run() 开始时清空；只声明类型，不给共用的默认值
    _failed: list[str]

    def __init__(self, config: type[BaseConfig] = BaseConfig, *, directory: Path):
        """config 是配置类，在这里建出 self.config；各脚本的 Session 把默认值换成自己的配置类（继承 BaseConfig）。
        directory 是这次运行的目录 runs/<脚本>/<名字>/，读它的 main.toml 拿到 script 和 team。

        这里不建日志、不打开设备：都在 run() 里每台机器自己的线程里开、关。
        """
        self.config = config()
        self.directory = directory
        self._load_settings()
        # 机器名 → 这台现在是哪一步：从 FIRST_STEP 开始，入口的循环每一步之前写进来
        self.steps = {switch: self.FIRST_STEP for switch in self.team}
        # 叫停所有机器的信号：设备的每次调用、等画面时的每次停顿都看它
        self._cancelled = threading.Event()
        self._cancel_lock = threading.Lock()
        # 所有机器都打开设备之后才一起开始；叫停时打断，还在等的线程抛 BrokenBarrierError
        self._all_opened = threading.Barrier(len(self.team))

    @classmethod
    def take(cls, directory: Path) -> None:
        """建一次运行：建 directory，写 main.toml，script 是这个脚本，team 留空，用的人自己填。

        脚本在 main.toml 里有自己多出来的设置时覆盖它。
        """
        directory.mkdir(parents=True)
        (directory / RUN_FILE).write_text(
            f'script = "{cls.NAME}"\n'
            '# 用哪几台机器，写 switches.toml 里 [switch.名字] 的名字，例如 ["lite", "living"]\n'
            "team = []\n",
            encoding="utf-8",
        )

    @abstractmethod
    def run_machine(self, device: Device) -> None:
        """在一台机器上跑这个脚本，在这台机器自己的线程里调。设备由 run() 打开和关掉。"""

    def run(self) -> None:
        """每台机器开一条线程，等所有线程结束（设备都关掉了）。终端只打印主线程写的日志，每台机器的日志只写进它自己的文件。

        收到 Ctrl+C 或终止信号：叫停所有机器，照样等线程结束，最后以 130（Ctrl+C）或 128 + 信号号退出。
        有一台出错以 1 退出。
        """
        self._failed = []
        with Log() as log:
            # 写进锁文件，说明是谁占着
            owner = f"{self.script} {self.directory.name} {os.getpid()}"
            threads = [
                threading.Thread(target=self._run_thread, args=(switch, owner, log), name=switch)
                for switch in self.team
            ]
            received: list[int] = []

            def stop(signum: int, _frame: object) -> None:
                # 不抛错：主线程只是等线程结束，设备由各自的线程关
                received.append(signum)
                if len(received) == 1:
                    self.cancel("收到终止信号")

            previous = {sig: signal.signal(sig, stop) for sig in self._STOP_SIGNALS}
            try:
                for thread in threads:
                    thread.start()
                for thread in threads:
                    thread.join()
            finally:
                for sig, handler in previous.items():
                    signal.signal(sig, handler)
        if received:
            raise SystemExit(130 if received[0] == signal.SIGINT else 128 + received[0])
        if self._failed:
            raise SystemExit(1)

    def _run_thread(self, switch: str, owner: str, log: Log) -> None:
        """一台机器的线程：开日志、拿锁、开设备、等所有机器都打开、run_machine，最后关设备、放锁、关日志。

        日志和失败时的截图都在 runs/logs/<脚本名>/<机器名>/ 下。
        """
        directory = LOGS_ROOT / self.script / switch
        with log.machine(directory), self._handle_errors(switch, directory):
            # 打开失败时 Device 自己关掉打开了的、放开锁
            device = Device(switch, MachineLock(LOCKS_ROOT, switch, owner), self._cancelled)
            try:
                self._all_opened.wait()
                self.run_machine(device)
            finally:
                self._close_device(switch, device)

    @contextmanager
    def _handle_errors(self, switch: str, directory: Path) -> Iterator[None]:
        """里面出错就记下这台失败了、叫停所有机器，错误不再往外抛；被叫停记一行 info。"""
        try:
            yield
        except (CancelledError, threading.BrokenBarrierError):
            logging.info("已停下")
        except ScreenError as error:
            # 画面不对：记一行原因、存图，不打印 traceback
            logging.error(f"画面不对：{error}")
            self._fail(switch, f"画面不对：{error}")
            self._save_failed_screenshots(directory, error)
        except (SwitchesError, MachineBusyError, DeviceOpenError) as error:
            # 报错里已经写了是哪台
            logging.error(str(error))
            self._fail(switch, "打不开")
        except Exception as error:
            logging.exception("出错")
            self._fail(switch, f"出错：{error}")

    def _fail(self, switch: str, reason: str) -> None:
        """记下这台失败了，叫停所有机器。"""
        self._failed.append(switch)
        self.cancel(f"{switch} {reason}")

    def _close_device(self, switch: str, device: Device) -> None:
        """关掉这台的设备（同时放开锁）。关设备只会抛 OSError（串口、socket），记下来算这台失败。"""
        try:
            device.close()
        except OSError:
            logging.exception("关设备出错")
            self._failed.append(switch)

    @staticmethod
    def _save_failed_screenshots(directory: Path, error: ScreenError) -> None:
        """把那次等待或检查里收到的图按顺序画上检查过的区域，存进这台机器的目录 directory 下的 failed/<时间>/。"""
        screenshots = error.screenshots
        if not screenshots:
            return
        failed = directory / "failed" / time.strftime("%Y%m%d-%H%M%S")
        for index, screenshot in enumerate(screenshots, start=1):
            taken = datetime.fromtimestamp(screenshot.time)
            screenshot.save_with_marks(failed / f"{index:03d}-{taken:%H%M%S-%f}.jpg")
        logging.error(f"画面不对，收到的 {len(screenshots)} 张图存在 {failed}")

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
        """叫停所有机器：每台在下一次调用设备、或者等画面的停顿里抛 CancelledError，
        还在等别的机器打开的抛 BrokenBarrierError。几条线程同时调只记第一个原因。"""
        with self._cancel_lock:
            if self._cancelled.is_set():
                return
            self._cancelled.set()
        self._all_opened.abort()
        logging.warning(f"叫停所有机器：{reason}")

    def _pause(self, seconds: float) -> None:
        """等画面时两次截图之间停 seconds 秒；停的时候被叫停就马上抛 CancelledError。"""
        if self._cancelled.wait(seconds):
            raise CancelledError
