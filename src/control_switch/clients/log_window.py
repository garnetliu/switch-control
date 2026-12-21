"""LogWindow：用 tmux 给每台机器分一格，实时显示它的日志文件。"""

import logging
import shlex
import shutil
import subprocess
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from types import TracebackType
from typing import Self


class LogWindow:
    """with LogWindow(name) as window 在主线程开；每台机器在自己的线程里 with window.pane(title, path)，
    分出一格跑 tail -F path，格子里先打出 title，机器跑完关掉这一格。
    格子每多一格、少一格都重新排（_arrange）：一台占满，两台左右各一半，三台起用平铺，每排最多两台。

    格子在单独的 tmux 服务（-L SOCKET）里一个叫 name 的后台会话里，终端里打出连上去看的命令；
    怎么退出查看写在会话底部的状态栏左边。tmux 建会话时一定要有一格，先放一个空格占位，
    第一台机器的格子分出来后关掉它。机器都跑完、格子都关了 tmux 会自己结束会话，脚本结束时会话还在才关。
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
        # 占位的空格的 id，关掉之后是 None；几台机器的线程同时分格子，用锁保证只关一次
        self._placeholder: str | None = None
        self._placeholder_lock = threading.Lock()

    def __enter__(self) -> Self:
        if shutil.which("tmux") is None:
            logging.warning("没装 tmux，每台机器的日志只写进文件；要分窗口看日志，先跑 brew install tmux 装上")
            return self
        # -P -F：打出占位格的 id
        self._placeholder = self._tmux(
            "new-session", "-d", "-s", self._name, "-P", "-F", "#{pane_id}",
            "-x", self.DETACHED_SIZE[0], "-y", self.DETACHED_SIZE[1],
            "exec tail -f /dev/null",
        )  # fmt: skip
        self._created = self._placeholder is not None
        if not self._created:
            return self
        hint = f" {self._name}：按 Ctrl+B 再按 D 退出查看 "
        self._tmux("set-option", "-t", self._name, "status-left-length", "100")
        self._tmux("set-option", "-t", self._name, "status-left", hint)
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
            if self._tmux("has-session", "-t", self._name, warn=False) is not None:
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
        with self._placeholder_lock:
            if pane is not None and self._placeholder is not None:
                self._tmux("kill-pane", "-t", self._placeholder)
                self._placeholder = None
        self._arrange()
        try:
            yield
        finally:
            # 用户已经自己关了这一格时 tmux 报错，只记一条警告
            if pane is not None:
                self._tmux("kill-pane", "-t", pane)
                self._arrange()

    def _arrange(self) -> None:
        """按现在的格子数重新排：两格左右并排；别的用平铺（tmux 的平铺每排最多两格，只是两格时排成上下）。
        最后一格关掉之后会话已经没了，什么都不做。"""
        panes = self._tmux("list-panes", "-t", f"{self._name}:", warn=False)
        if panes is None:
            return
        layout = "even-horizontal" if len(panes.splitlines()) == 2 else "tiled"
        self._tmux("select-layout", "-t", f"{self._name}:", layout)

    def _tmux(self, *args: str, warn: bool = True) -> str | None:
        """在 SOCKET 这个 tmux 服务上跑一条 tmux 命令，返回输出；失败返回 None，warn 时记一条警告。"""
        try:
            result = subprocess.run(
                ["tmux", "-L", self.SOCKET, *args], capture_output=True, text=True, check=True
            )
        except (OSError, subprocess.CalledProcessError) as error:
            if not warn:
                return None
            detail = (
                error.stderr.strip() if isinstance(error, subprocess.CalledProcessError) else error
            )
            logging.warning(f"tmux {args[0]} 失败：{detail}")
            return None
        return result.stdout.strip()
