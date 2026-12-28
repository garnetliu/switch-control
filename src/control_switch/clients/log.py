"""Log：一次运行的日志。"""

import logging
import time
from contextvars import ContextVar
from pathlib import Path


class Log(logging.Handler):
    """一次运行的日志，挂在 sw.log 上。写日志照常用 logging.info 这些，由它决定写到哪里。

    调过 new_file 的线程写进那台机器的文件，别的线程（主线程）打印到终端。
    logging.debug 写的是每次按键、等画面用了多久，另外写一个文件，精确到毫秒，不和别的日志混在一起，也不打印到终端。
    """

    _FORMATTER = logging.Formatter("%(asctime)s | %(levelname)s: %(message)s", "%H:%M:%S")
    _TIMING_FORMATTER = logging.Formatter("%(asctime)s.%(msecs)03d | %(message)s", "%H:%M:%S")

    def __init__(self, directory: Path) -> None:
        super().__init__()
        self._directory = directory
        self._console = logging.StreamHandler()
        self._console.setFormatter(self._FORMATTER)
        # 机器名 → 正在写的文件
        self._files: dict[str, logging.FileHandler] = {}
        # 机器名 → 正在写的记用时的文件
        self._timing_files: dict[str, logging.FileHandler] = {}
        # 当前线程是哪台机器的，每条线程各有各的值
        self._machine: ContextVar[str | None] = ContextVar("machine", default=None)

    def setup(self) -> None:
        """开始接收日志。"""
        logging.basicConfig(level=logging.DEBUG, handlers=[self], force=True)

    def new_file(self, machine: str) -> Path:
        """当前线程之后的日志写进新文件 <机器名>/logs/<现在的时间>.log，原来的文件关掉。
        按键、等画面的用时写进 <机器名>/timing/ 下同名的文件。

        返回同一个文件夹里的 latest.log，它一直指向正在写的那个文件，tmux 的格子显示它。
        """
        folder = self._directory / machine / "logs"
        path = folder / f"{time.strftime('%Y%m%d-%H%M%S')}.log"
        timing_path = self._directory / machine / "timing" / path.name
        self._open(self._files, machine, path, self._FORMATTER)
        self._open(self._timing_files, machine, timing_path, self._TIMING_FORMATTER)
        self._machine.set(machine)
        latest = folder / "latest.log"
        latest.unlink(missing_ok=True)
        latest.symlink_to(path.name)
        return latest

    @staticmethod
    def _open(
        files: dict[str, logging.FileHandler],
        machine: str,
        path: Path,
        formatter: logging.Formatter,
    ) -> None:
        """machine 在 files 里的文件换成 path，原来的关掉。"""
        path.parent.mkdir(parents=True, exist_ok=True)
        old = files.get(machine)
        files[machine] = logging.FileHandler(path, encoding="utf-8")
        files[machine].setFormatter(formatter)
        if old is not None:
            old.close()

    def emit(self, record: logging.LogRecord) -> None:
        # 第三方库的日志不要
        if record.name != "root":
            return
        machine = self._machine.get()
        if record.levelno == logging.DEBUG:
            if machine is not None:
                self._timing_files[machine].handle(record)
            return
        handler = self._console if machine is None else self._files[machine]
        handler.handle(record)
