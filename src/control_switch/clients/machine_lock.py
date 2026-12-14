"""机器的锁：同一台机器同一时间只能被一次运行用。

靠系统的文件锁（fcntl.flock），不是文件在不在：程序崩了系统自己放开，不会误以为还占着。
只在同一台电脑上有效。
"""

import fcntl
from pathlib import Path
from typing import TextIO

from .errors import MachineBusyError


class MachineLock:
    """一台机器的锁。建的时候就拿锁，之后一直开着锁文件，release 或者进程退出时放开。"""

    def __init__(self, directory: Path, switch: str, owner: str):
        """directory 是放锁文件的目录，锁文件是 directory/<机器名>.lock。

        owner 写进锁文件，说明是谁占着（脚本名、运行的名字、进程号）。
        """
        self._switch = switch
        self._path = directory / f"{switch}.lock"
        self._file: TextIO = self._acquire(owner)

    def _acquire(self, owner: str) -> TextIO:
        """独占这台机器，返回开着的锁文件；拿不到马上抛 MachineBusyError，报错里写着占着它的是谁。"""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        # 追加模式打开：拿不到锁时不能把占着的人写的内容清掉
        file = self._path.open("a+", encoding="utf-8")
        try:
            fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            file.seek(0)
            holder = file.read().strip() or "没有写是谁"
            file.close()
            raise MachineBusyError(f"机器 {self._switch} 已经被别的运行占着：{holder}") from None
        except BaseException:
            file.close()
            raise
        file.seek(0)
        file.truncate()
        file.write(owner)
        file.flush()
        return file

    def release(self) -> None:
        """放开锁；已经放开了就什么都不做。"""
        self._file.close()
