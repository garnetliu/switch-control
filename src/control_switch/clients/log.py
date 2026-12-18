"""Log：一次运行的日志，终端加上每台机器各自的文件。"""

import logging
import threading
import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from types import TracebackType
from typing import Self


class _ThreadOnly(logging.Filter):
    """只保留 thread 这条线程写的记录。线程结束后不再放过任何记录：线程 id 会被后来的线程复用，只比 id 会串。"""

    def __init__(self, thread: threading.Thread) -> None:
        super().__init__()
        self._thread = thread

    def filter(self, record: logging.LogRecord) -> bool:
        return self._thread.is_alive() and record.thread == self._thread.ident


class _RootOnly(logging.Filter):
    """只保留直接调用 logging.debug/info/warning 的记录，挡掉第三方库的日志。"""

    def filter(self, record: logging.LogRecord) -> bool:
        return record.name == "root"


class Log:
    """一次运行的日志。Python 的日志只有一个根 logger，这里管往它上面挂、摘 handler。

    with Log() as log：挂上终端输出，只打印主线程写的日志；退出时摘掉。
    每台机器的线程里 with log.machine(directory, switch)：这条线程写的日志写进 directory/<机器名>-启动时间.log，退出时摘掉、关文件。
    只记直接调用 logging 的记录，挡掉第三方库的日志。
    """

    _FORMATTER = logging.Formatter("%(asctime)s | %(levelname)s: %(message)s", "%H:%M:%S")

    def __init__(self) -> None:
        self._console: logging.Handler | None = None

    def __enter__(self) -> Self:
        """挂上终端输出，只打印主线程写的日志。"""
        console = logging.StreamHandler()
        console.setFormatter(self._FORMATTER)
        console.addFilter(_RootOnly())
        console.addFilter(_ThreadOnly(threading.main_thread()))
        self._root().addHandler(console)
        self._console = console
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if self._console is not None:
            logging.getLogger().removeHandler(self._console)
            self._console = None

    @contextmanager
    def machine(self, directory: Path, switch: str) -> Iterator[None]:
        """一台机器的日志文件 directory/<机器名>-启动时间.log，只收调它的这条线程写的日志；要在这台机器自己的线程里调。"""
        directory.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(
            directory / f"{switch}-{time.strftime('%Y%m%d-%H%M%S')}.log", encoding="utf-8"
        )
        handler.setFormatter(self._FORMATTER)
        handler.addFilter(_RootOnly())
        handler.addFilter(_ThreadOnly(threading.current_thread()))
        root = self._root()
        root.addHandler(handler)
        try:
            yield
        finally:
            root.removeHandler(handler)
            handler.close()

    @staticmethod
    def _root() -> logging.Logger:
        """根 logger，所有级别都记，由各个 handler 自己挑。"""
        logger = logging.getLogger()
        logger.setLevel(logging.DEBUG)
        return logger
