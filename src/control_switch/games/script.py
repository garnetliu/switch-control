"""Script：一个脚本怎么运行。"""

import logging
import os
import signal
import threading
from abc import ABC, abstractmethod
from collections.abc import Callable, Iterator, Mapping
from contextlib import contextmanager
from pathlib import Path
from typing import ClassVar

from control_switch.clients import (
    CancelledError,
    DeviceOpenError,
    FlowError,
    GameNotRunningError,
    Log,
    LogWindow,
    MachineBusyError,
    MachineLock,
    MissingDeviceError,
    ScreenError,
    Screenshot,
    Switch,
    SwitchesError,
)
from control_switch.config import LOCKS_ROOT, BaseConfig
from control_switch.session import Session


class Script[SessionT: Session[BaseConfig], SwitchT: Switch](ABC):
    """一个脚本怎么运行：建这次运行的 Session，给 team 里每台机器开一条线程跑 run_machine。

    每个脚本继承 Script[自己的 Session, 自己的 Switch]，写上 NAME、REQUIRES、session_class()、switch_class()、run_machine()。
    每台机器的线程里从拿锁、开设备到关设备是一条线：
    拿锁 → 开设备 → 检查脚本要的设备有没有 → 等所有机器都打开 → run_machine → 关设备、放锁。
    一台出错叫停所有机器；收到 Ctrl+C 或终止信号也叫停所有机器。被叫停的线程在下一次调用设备时停下，关掉自己的设备。
    """

    # 脚本名：main.toml 里的 script，也是 runs/ 下这个脚本的目录名
    NAME: ClassVar[str]
    # 这个脚本要哪些设备：(操作, 看图, 内存)。要的设备这台机器没有，这台不跑，报 MissingDeviceError
    REQUIRES: ClassVar[tuple[bool, bool, bool]]
    # 每个脚本都从这一步开始跑
    FIRST_STEP = "initialize"

    # 收到之后叫停所有机器的信号：Ctrl+C 和两个终止信号（SIGKILL 拦不住）
    _STOP_SIGNALS: ClassVar[tuple[signal.Signals, ...]] = (
        signal.SIGINT,
        signal.SIGTERM,
        signal.SIGHUP,
    )

    def __init__(self, *, directory: Path):
        """建这次运行的 Session（读 main.toml）。这里不建日志、不打开设备：都在 run() 里每台机器自己的线程里开、关。"""
        self.sw = self.session_class()(directory=directory)
        # 所有机器都打开设备之后才一起开始；叫停时打断，还在等的线程抛 BrokenBarrierError
        self._all_opened = threading.Barrier(len(self.sw.team))
        # 这次 run() 里失败了的机器
        self._failed: list[str] = []

    @classmethod
    @abstractmethod
    def session_class(cls) -> type[SessionT]:
        """这个脚本的 Session。"""

    @classmethod
    @abstractmethod
    def switch_class(cls) -> type[SwitchT]:
        """这个脚本的 Switch：每台机器建一个，脚本运行时这台机器的数据挂在它上面。"""

    @classmethod
    def take(cls, directory: Path) -> None:
        """建一次运行 directory，写好 main.toml。"""
        cls.session_class().take(directory, cls.NAME)

    @abstractmethod
    def run_machine(self, switch: SwitchT) -> None:
        """在一台机器上跑这个脚本，在这台机器自己的线程里调。设备由 run() 打开和关掉。"""

    def _run_steps(self, steps: Mapping[str, Callable[[], str | None]]) -> None:
        """从 FIRST_STEP 开始一步一步跑。steps 是步骤名 → 跑这一步，返回下一步的名字，返回 None 就是跑完了。

        返回的步骤不在 steps 里抛 LookupError。
        """
        step: str | None = self.FIRST_STEP
        while step is not None:
            if step not in steps:
                raise LookupError(f"没有 {step} 这一步")
            logging.info(f"开始 {step}")
            step = steps[step]()
        logging.info("跑完了")

    def run(self) -> None:
        """每台机器开一条线程，等所有线程结束（设备都关掉了）。终端只打印主线程写的日志，每台机器的日志只写进它自己的文件。

        收到 Ctrl+C 或终止信号：叫停所有机器，照样等线程结束，最后以 130（Ctrl+C）或 128 + 信号号退出。
        有一台出错以 1 退出。
        """
        self._failed = []
        with Log() as log, LogWindow(self.sw.directory.name) as window:
            # 写进锁文件，说明是谁占着
            owner = f"{self.sw.script} {self.sw.directory.name} {os.getpid()}"
            threads = [
                threading.Thread(
                    target=self._run_thread, args=(switch, owner, log, window), name=switch
                )
                for switch in self.sw.team
            ]
            received: list[int] = []

            def stop(signum: int, _frame: object) -> None:
                # 不抛错：主线程只是等线程结束，设备由各自的线程关
                received.append(signum)
                if len(received) == 1:
                    self._cancel("收到终止信号")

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

    def _run_thread(self, name: str, owner: str, log: Log, window: LogWindow) -> None:
        """一台机器的线程：开日志和显示日志的 tmux 格子、拿锁、开设备、等所有机器都打开、run_machine，
        最后关设备、放锁、关格子、关日志。

        日志和失败时的截图都在这次运行的目录 runs/<脚本名>/<名字>/<机器名>/ 下：日志在 logs/，截图在 failed/。
        """
        with (
            log.machine(self.sw.directory / name / "logs") as path,
            window.pane(name, path),
            self._handle_errors(name),
        ):
            # 打开失败时 Switch 自己关掉打开了的、放开锁
            switch = self.switch_class()(
                name, MachineLock(LOCKS_ROOT, name, owner), self.sw.cancelled
            )
            try:
                self._check_devices(switch)
                self._all_opened.wait()
                self.run_machine(switch)
            finally:
                self._close_device(switch)

    def _check_devices(self, switch: Switch) -> None:
        """这个脚本要的设备（REQUIRES）这台机器有没有，缺了抛 MissingDeviceError，写明缺哪几样。"""
        names = ("操作", "看图", "内存")
        present = (switch.controller, switch.image_source, switch.memory)
        missing = [
            name
            for name, needed, item in zip(names, self.REQUIRES, present, strict=True)
            if needed and item is None
        ]
        if missing:
            raise MissingDeviceError(
                f"{self.NAME} 要{'、'.join(missing)}，switches.toml 里 [switch.{switch.name}] 没有"
            )

    @contextmanager
    def _handle_errors(self, switch: str) -> Iterator[None]:
        """里面出错就记下这台失败了、叫停所有机器、往 Discord 发通知，错误不再往外抛；被叫停记一行 info。"""
        try:
            yield
        except (CancelledError, threading.BrokenBarrierError):
            logging.info("已停下")
        except ScreenError as error:
            # 画面不对：记一行原因、存图，不打印 traceback
            logging.error(f"画面不对：{error}")
            self._fail(switch, f"画面不对：{error}")
            last = self._save_failed_screenshots(switch, error.expected, error.screenshots)
            self._notify_failure(switch, error, None if last is None else last.read_bytes())
        except FlowError as error:
            # 画面上的内容不对：记一行原因、存抛错时截的图，不打印 traceback
            logging.error(f"流程出错：{error}")
            self._fail(switch, f"流程出错：{error}")
            last = self._save_failed_screenshots(switch, str(error), [error.screenshot])
            self._notify_failure(switch, error, None if last is None else last.read_bytes())
        except (SwitchesError, MachineBusyError, DeviceOpenError) as error:
            # 报错里已经写了是哪台
            logging.error(str(error))
            self._fail(switch, "打不开")
            self._notify_failure(switch, error)
        except MissingDeviceError as error:
            logging.error(str(error))
            self._fail(switch, "缺设备")
            self._notify_failure(switch, error)
        except GameNotRunningError as error:
            logging.error(str(error))
            self._fail(switch, "没有打开游戏")
            self._notify_failure(switch, error)
        except Exception as error:
            logging.exception("出错")
            self._fail(switch, f"出错：{error}")
            self._notify_failure(switch, error)

    def _fail(self, switch: str, reason: str) -> None:
        """记下这台失败了，叫停所有机器。"""
        self._failed.append(switch)
        self._cancel(f"{switch} {reason}")

    def _cancel(self, reason: str) -> None:
        """叫停所有机器：设上 Session 里叫停的信号，再打断还在等别的机器打开的线程（它们抛 BrokenBarrierError）。"""
        self.sw.cancel(reason)
        self._all_opened.abort()

    def _close_device(self, switch: Switch) -> None:
        """关掉这台的设备（同时放开锁）。关设备只会抛 OSError（串口、socket），记下来算这台失败。"""
        try:
            switch.close()
        except OSError:
            logging.exception("关设备出错")
            self._failed.append(switch.name)

    def _notify_failure(self, switch: str, error: Exception, image: bytes | None = None) -> None:
        """往 Discord 发这台出错了，image 是跟着发的图（JPEG 字节）。发不出去只记日志。"""
        try:
            self.sw.discord.send(
                f"{switch} 出错，已叫停所有机器\n{type(error).__name__}: {error}",
                everyone=True,
                image=image,
            )
        except RuntimeError:
            logging.exception("出错的通知发不出去")

    def _save_failed_screenshots(
        self, switch: str, label: str, screenshots: list[Screenshot]
    ) -> Path | None:
        """把出错时的图存进这次运行的目录下的 <机器名>/failed/<时间>-<label>/。

        返回画着检查过的区域的最后一张，没有图是 None。
        """
        if not screenshots:
            return None
        failed = self.sw.save_screenshots(switch, "failed", label, screenshots)
        logging.error(f"出错时的 {len(screenshots)} 张图存在 {failed}")
        return max(failed.glob("*.jpg"))
