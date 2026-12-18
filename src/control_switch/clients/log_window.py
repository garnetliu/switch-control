"""LogWindow：在 macOS 的「终端」里开一个窗口，实时显示一个日志文件。"""

import logging
import shlex
import subprocess
import time
from pathlib import Path
from types import TracebackType
from typing import Self


class LogWindow:
    """with LogWindow(title, path)：进入时开一个「终端」窗口跑 tail -F path，退出时停掉 tail、关掉窗口。

    窗口按新开的 tab 的 tty 找（每个 tab 的 tty 都不一样），不按「最前面的窗口」：
    新开的窗口不一定在最前面，按最前面的找会关掉别的窗口。
    窗口里有 tail 在跑时直接关，「终端」会弹框问要不要终止，所以先停 tail 再关。
    开不了窗口（比如没有图形界面）只记一条警告，不影响脚本运行。
    """

    # 停 tail 之后最多等它退出多久，超过了照样关窗口
    STOP_TIMEOUT = 5.0

    def __init__(self, title: str, path: Path) -> None:
        self._title = title
        self._path = path
        # 新开的 tab 的 tty，比如 /dev/ttys007；没开成是 None
        self._tty: str | None = None

    def __enter__(self) -> Self:
        # 标题用转义序列在命令里设：zsh 跑命令前会把标题改成命令本身，AppleScript 设的会被盖掉
        command = (
            f"printf '\\033]0;%s\\007' {shlex.quote(self._title)}; "
            f"tail -F {shlex.quote(str(self._path))}"
        )
        self._tty = self._osascript(
            f'tell application "Terminal" to return tty of (do script "{self._escape(command)}")'
        )
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if not self._tty:
            return
        tty = self._tty.removeprefix("/dev/")
        subprocess.run(["pkill", "-x", "-t", tty, "tail"], check=False)
        deadline = time.monotonic() + self.STOP_TIMEOUT
        # pgrep 找不到时返回 1，就是 tail 已经退出了
        while time.monotonic() < deadline:
            running = subprocess.run(
                ["pgrep", "-x", "-t", tty, "tail"], check=False, capture_output=True
            )
            if running.returncode != 0:
                break
            time.sleep(0.1)
        # 只关第一个 tab 是这个 tty 的窗口；用户已经自己关了就找不到，什么都不做
        self._osascript(f"""
            tell application "Terminal"
                repeat with w in windows
                    if tty of tab 1 of w is "{self._escape(self._tty)}" then
                        close w
                        -- 关掉之后窗口的序号变了，接着往下数会取到不存在的窗口
                        exit repeat
                    end if
                end repeat
            end tell
        """)
        self._tty = None

    @staticmethod
    def _escape(text: str) -> str:
        """放进 AppleScript 的双引号字符串里。"""
        return text.replace("\\", "\\\\").replace('"', '\\"')

    @staticmethod
    def _osascript(script: str) -> str | None:
        """跑一段 AppleScript，返回输出；失败记一条警告，返回 None。"""
        try:
            result = subprocess.run(
                ["osascript", "-e", script], capture_output=True, text=True, check=True
            )
        except (OSError, subprocess.CalledProcessError) as error:
            detail = (
                error.stderr.strip() if isinstance(error, subprocess.CalledProcessError) else error
            )
            logging.warning(f"「终端」窗口操作失败：{detail}")
            return None
        return result.stdout.strip()
