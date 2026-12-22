"""LogWindow：主程序跑在 tmux 里，给每台机器分一格，实时显示它的日志文件。"""

import logging
import os
import shlex
import shutil
import subprocess
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from types import TracebackType
from typing import Self


class LogWindow:
    """先在 __main__ 里调 LogWindow.run_inside 把主程序转进 tmux；
    再 with LogWindow(name) as window 在主线程开，每台机器在自己的线程里 with window.pane(title, path)，
    在主程序所在的窗口里分出一格跑 tail -F path，格子里先打出 title，机器跑完关掉这一格。

    不在 run_inside 开的会话里时 pane 什么都不做，日志照样写进文件，没装 tmux 时记一条警告。
    排法：主程序一格在最上面，高 MAIN_HEIGHT 行，机器的格子在下面横着排开（tmux 的 main-horizontal）。
    怎么退出查看写在状态栏左边。tmux 操作失败只记一条警告，不影响脚本运行。
    """

    # 日志窗口用的 tmux 服务的名字（tmux -L），和自己开的 tmux 分开
    SOCKET = "control-switch"
    # 转进 tmux 时设上，会话里的主程序看到它就知道自己已经在会话里了
    INSIDE_ENV = "CONTROL_SWITCH_LOG_WINDOW"
    # 主程序那一格的行数
    MAIN_HEIGHT = "10"

    def __init__(self, name: str) -> None:
        self._name = name
        # 主程序那一格的 id；不在 run_inside 开的会话里时是 None
        self._main = os.environ.get("TMUX_PANE") if self._inside() else None

    @classmethod
    def run_inside(cls, name: str, argv: list[str]) -> None:
        """把这次运行转进 SOCKET 上一个叫 name 的 tmux 会话里跑 argv，终端连上去看。

        没装 tmux、或者已经在会话里时直接返回，照常在当前终端里跑。
        name 会话已经在跑时直接连上去，不再开第二个。否则新开会话，在当前目录下跑 argv，
        跑完（包括按 Ctrl+C 停下）那一格停着等按回车，免得最后的报错一闪就没了；去掉 TMUX，在自己开的 tmux 里启动也能进去。
        不是从终端启动的（标准输入不是终端）时会话开在后台，打出连上去的命令后退出。
        除了直接返回，都用 tmux 换掉当前进程或者退出，不会返回。
        """
        if shutil.which("tmux") is None or cls._inside():
            return
        environment = {key: value for key, value in os.environ.items() if key != "TMUX"}
        attach = cls._command("attach", "-t", f"={name}")
        if cls._tmux("has-session", "-t", f"={name}", warn=False) is not None:
            # 换掉进程前要 flush，不然这行还在缓冲里就没了
            print(f"「{name}」已经在跑，连上去看", flush=True)
            os.execvpe(attach[0], attach, environment)
        # 外面这层 shell 收到 Ctrl+C 不退出（trap 一个空的处理，不是忽略：忽略会传给 argv，主程序就停不下来了），
        # 主程序停了之后才能停在「按回车关掉」
        command = f"trap : INT; {shlex.join(argv)}; printf '\\n脚本结束了，按回车关掉'; read _"
        detached = not sys.stdin.isatty()
        new_session = [
            "new-session", *(["-d"] if detached else []),
            "-s", name, "-c", os.getcwd(), "-e", f"{cls.INSIDE_ENV}=1", command,
        ]  # fmt: skip
        if not detached:
            full = cls._command(*new_session)
            os.execvpe(full[0], full, environment)
        if cls._tmux(*new_session, environment=environment) is None:
            raise SystemExit(1)
        print(f"在后台跑，连上去看：{shlex.join(attach)}")
        raise SystemExit(0)

    def __enter__(self) -> Self:
        if shutil.which("tmux") is None:
            logging.warning(
                "没装 tmux，每台机器的日志只写进文件；要分窗口看日志，先跑 brew install tmux 装上"
            )
        if self._main is None:
            return self
        hint = f" {self._name}：按 Ctrl+B 再按 D 退出查看，脚本在后台接着跑 "
        self._tmux("set-option", "-t", self._main, "status-left-length", "100")
        self._tmux("set-option", "-t", self._main, "status-left", hint)
        self._tmux("set-window-option", "-t", self._main, "main-pane-height", self.MAIN_HEIGHT)
        return self

    def __exit__(
        self,
        exc_type: type[BaseException] | None,
        exc: BaseException | None,
        traceback: TracebackType | None,
    ) -> None:
        """机器的格子由 pane 自己关，主程序那一格等它结束后按回车关，这里不用做什么。"""

    @contextmanager
    def pane(self, title: str, path: Path) -> Iterator[None]:
        """分出一格显示 path，退出时关掉这一格。不在会话里时什么都不做。"""
        if self._main is None:
            yield
            return
        command = (
            f"printf '== %s ==\\n' {shlex.quote(title)}; exec tail -F {shlex.quote(str(path))}"
        )
        # -d：分出来之后光标不移过去，留在主程序那一格；-P -F：打出新格子的 id
        pane = self._tmux("split-window", "-d", "-t", self._main, "-P", "-F", "#{pane_id}", command)
        self._arrange()
        try:
            yield
        finally:
            # 用户已经自己关了这一格时 tmux 报错，只记一条警告
            if pane is not None:
                self._tmux("kill-pane", "-t", pane)
                self._arrange()

    def _arrange(self) -> None:
        """主程序一格在最上面，机器的格子在下面横着排开。"""
        if self._main is not None:
            self._tmux("select-layout", "-t", self._main, "main-horizontal")

    @classmethod
    def _inside(cls) -> bool:
        """主程序是不是在 run_inside 开的会话里。"""
        return os.environ.get(cls.INSIDE_ENV) == "1"

    @classmethod
    def _command(cls, *args: str) -> list[str]:
        """在 SOCKET 这个 tmux 服务上跑的一条 tmux 命令。"""
        return ["tmux", "-L", cls.SOCKET, *args]

    @classmethod
    def _tmux(
        cls, *args: str, warn: bool = True, environment: dict[str, str] | None = None
    ) -> str | None:
        """跑一条 tmux 命令（_command），返回输出；失败返回 None，warn 时记一条警告。"""
        try:
            result = subprocess.run(
                cls._command(*args), capture_output=True, text=True, check=True, env=environment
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
