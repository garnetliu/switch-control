"""日志：配置输出到终端和文件。"""

import logging
import time
from pathlib import Path


class Log:
    """一台机器这一次运行的日志，步骤里用 sw.log。

    跑脚本：启动时建一个以启动时间命名的文件夹 log_dir/start/机器名/启动时间/，
    启动和初始化写进 main.log，之后每一轮调 new_round 换一个以这一轮开始时间命名的文件。
    重启这类没有步骤的命令：只写一个文件 log_dir/名字/机器名/启动时间.log。
    只记直接调用 logging 的记录，挡掉第三方库的日志。
    """

    _FORMATTER = logging.Formatter("%(asctime)s | %(levelname)s: %(message)s", "%H:%M:%S")

    class _RootOnly(logging.Filter):
        """只保留直接调用 logging.debug/info/warning 的记录，挡掉第三方库的日志。"""

        def filter(self, record: logging.LogRecord) -> bool:
            return record.name == "root"

    def __init__(self, log_dir: Path, switch: str) -> None:
        """只记下目录，不建文件：start 或 start_single 时才建文件、开终端输出。"""
        self._log_dir = log_dir
        self._switch = switch
        # 这次跑脚本的文件夹，start 之后才有
        self._folder: Path | None = None

    @classmethod
    def _console(cls) -> logging.Logger:
        """取根 logger，第一次调用时加上终端输出。"""
        logger = logging.getLogger()
        logger.setLevel(logging.DEBUG)
        if not any(
            isinstance(handler, logging.StreamHandler)
            and not isinstance(handler, logging.FileHandler)
            for handler in logger.handlers
        ):
            stream = logging.StreamHandler()
            stream.setFormatter(cls._FORMATTER)
            stream.addFilter(cls._RootOnly())
            logger.addHandler(stream)
        return logger

    @property
    def folder(self) -> Path:
        """这次跑脚本的文件夹：log_dir/start/机器名/启动时间/。还没 start 时抛 RuntimeError。"""
        if self._folder is None:
            raise RuntimeError("日志还没有 start，没有这次运行的文件夹")
        return self._folder

    def start(self) -> None:
        """跑脚本时调用：建以启动时间命名的文件夹，之后的日志写进里面的 main.log。"""
        self._folder = self._log_dir / "start" / self._switch / self._now()
        self._write_to(self._folder / "main.log")

    def new_round(self) -> None:
        """新的一轮开始时调用：之后的日志写进这次运行的文件夹里、以现在的时间命名的文件。"""
        self._write_to(self.folder / f"{self._now()}.log")

    def start_single(self, name: str) -> None:
        """没有步骤的命令（比如重启）调用：只写一个文件 log_dir/name/机器名/启动时间.log。"""
        self._write_to(self._log_dir / name / self._switch / f"{self._now()}.log")

    @staticmethod
    def _now() -> str:
        return time.strftime("%Y%m%d-%H%M%S")

    @classmethod
    def _write_to(cls, path: Path) -> None:
        """换掉现在的日志文件，之后的日志写进 path；终端输出不变。"""
        logger = cls._console()
        for handler in list(logger.handlers):
            if isinstance(handler, logging.FileHandler):
                logger.removeHandler(handler)
                handler.close()
        path.parent.mkdir(parents=True, exist_ok=True)
        handler = logging.FileHandler(path, encoding="utf-8")
        handler.setFormatter(cls._FORMATTER)
        handler.addFilter(cls._RootOnly())
        logger.addHandler(handler)
