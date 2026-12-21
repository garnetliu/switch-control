"""LogWindow：用 tmux 给每台机器分一格，实时显示它的日志文件。"""

import logging
import shlex
import shutil
import subprocess
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from types import TracebackType
from typing import Self


class LogWindow:
    """with LogWindow(name) as window 在主线程开；每台机器在自己的线程里 with window.pane(title, path)，
    分出一格跑 tail -F path，格子里先打出 title，机器跑完关掉这一格。格子排成平铺。

    格子在单独的 tmux 服务（-L SOCKET）里一个叫 name 的后台会话里，终端里打出连上去看的命令；
    脚本结束时关掉这个会话。
    没装 tmux 时只记一条警告，日志照样写进文件。tmux 操作失败只记一条警告，不影响脚本运行。
    """

    # 后台会话所在的 tmux 服务的名字（tmux -L），和自己开的 tmux 分开
    SOCKET = "control-switch"
    # 后台会话的窗口大小（列、行）：默认的 80×24 分不了几格；连上去之后会跟着终端变
    DETACHED_SIZE = ("240", "60")

    def __init__(self, name: str) -> None:
        self._name = name
        # 后台会话建好了没有；没建好时 pane 什么都不做
        self._created = False

    def __enter__(self) -> Self:
        if shutil.which("tmux") is None:
            logging.warning("没装 tmux，每台机器的日志只写进文件")
            return self
        # 会话的第一格只放一句说明，一直留着，机器的格子都从它分出来
        hint = f"{self._name}：每台机器的日志在旁边的格子里，按 Ctrl+B 再按 D 退出查看"
        self._created = self._tmux(
            "new-session", "-d", "-s", self._name,
            "-x", self.DETACHED_SIZE[0], "-y", self.DETACHED_SIZE[1],
            f"printf '%s\\n' {shlex.quote(hint)}; exec tail -f /dev/null",
        ) is not None  # fmt: skip
        if not self._created:
            return self
        logging.info(
            f"每台机器的日志在另一个终端里运行这条命令看：tmux -L {self.SOCKET} attach -t {self._name}"
        )
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        if self._created:
            self._tmux("kill-session", "-t", self._name)
            self._created = False

    @contextmanager
    def pane(self, title: str, path: Path) -> Iterator[None]:
        """分出一格显示 path，退出时关掉这一格。没地方分时什么都不做。"""
        if not self._created:
            yield
            return
        command = (
            f"printf '== %s ==\\n' {shlex.quote(title)}; exec tail -F {shlex.quote(str(path))}"
        )
        # -d：分出来之后光标不移过去；-P -F：打出新格子的 id
        pane = self._tmux(
            "split-window", "-d", "-t", f"{self._name}:", "-P", "-F", "#{pane_id}", command
        )
        self._tmux("select-layout", "-t", f"{self._name}:", "tiled")
        try:
            yield
        finally:
            # 用户已经自己关了这一格时 tmux 报错，只记一条警告
            if pane is not None:
                self._tmux("kill-pane", "-t", pane)

    def _tmux(self, *args: str) -> str | None:
        """在 SOCKET 这个 tmux 服务上跑一条 tmux 命令，返回输出；失败记一条警告，返回 None。"""
        try:
            result = subprocess.run(
                ["tmux", "-L", self.SOCKET, *args], capture_output=True, text=True, check=True
            )
        except (OSError, subprocess.CalledProcessError) as error:
            detail = (
                error.stderr.strip() if isinstance(error, subprocess.CalledProcessError) else error
            )
            logging.warning(f"tmux {args[0]} 失败：{detail}")
            return None
        return result.stdout.strip()
