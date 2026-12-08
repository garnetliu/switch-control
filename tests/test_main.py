"""control_switch.__main__：命令行入口 run、restart。

不连 Switch：
- BaseConfig.logs_root 换成 tmp_path 下的目录，日志都写在里面；signal.signal 换成只记下参数的函数，
  不在测试进程里装真的信号处理。
- load_script 换成返回假脚本的函数，check_buttons 换成只记下调用的函数。
- create_devices 换成不连接、直接返回一个假 Devices 的函数（假 Screen 给的是真机截图，假 Memory 的 title_id
  和假脚本的 TITLE_IDS 对得上）。要测机器配置的用例换回真的 create_devices，机器配置用 tests/conftest.py 的
  use_machine 写成临时的 switches.toml，连 botbase、打开采集卡的函数照样换成假的。
- 假脚本的 SESSION 接收 (机器名, devices, log)：用传进来的这个已经开始写的 log 建 Session，
  Session 的 notifier 换成记下 send 调用的假对象；设备有没有被关，看假设备各自的 close_calls。
- 启动阶段的报错（退出码 1）和没处理的错误（traceback）都写在日志里，用例读 main.log 的内容来断言。
"""

import logging
import runpy
import signal
import sys
import warnings
from collections.abc import Callable
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pytest

from control_switch.__main__ import _exit_on_signal, main
from control_switch.actions import capture
from control_switch.actions.save_frames import FAILED_DIR
from control_switch.config import BaseConfig
from control_switch.device import DeviceCheckError, Devices
from control_switch.device import create_devices as real_create_devices
from control_switch.session import Session

IMAGE = Path(__file__).resolve().parent / "images" / "路线上的界面-要走哪条路.jpg"

TITLE_ID = "0100ABF008968000"
OTHER_TITLE_ID = "0100000000000000"
REQUIRES = frozenset({"screen", "controller", "memory"})

MemoryFactory = Callable[..., Any]
UseMachine = Callable[..., str]


class RecordingNotifier:
    """记下每次 send、send_everyone 的文字和附件，send_everyone 的文字前面加 @everyone。"""

    def __init__(self) -> None:
        self.sent: list[tuple[str, list[Path]]] = []

    def send(self, text: str, files: list[Path] | None = None) -> None:
        """记下调用，不发消息。"""
        self.sent.append((text, list(files or [])))

    def send_everyone(self, text: str, files: list[Path] | None = None) -> None:
        """和真的 send_everyone 一样在正文前面加 @everyone，记下调用，不发消息。"""
        self.send(f"@everyone {text}", files)


class Calls:
    """一次测试里各个被换掉的函数收到的调用。"""

    def __init__(self) -> None:
        self.load_script: list[str] = []
        # create_devices 收到的机器名
        self.create_devices: list[str] = []
        # check_buttons 收到的 Session
        self.check_buttons: list[Any] = []
        # restart 收到的 Session
        self.restart: list[Any] = []
        # 假脚本的 SESSION 建出来的 Session
        self.sessions: list[Any] = []
        # signal.signal 收到的 (信号, 处理函数)
        self.signals: list[tuple[int, Any]] = []


@pytest.fixture
def calls() -> Calls:
    """记录各个假函数收到的调用。"""
    return Calls()


@pytest.fixture(autouse=True)
def isolated(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    calls: Calls,
    clean_root_logger: logging.Logger,
) -> None:
    """日志根目录换成 tmp_path 下的 logs，根 logger 开始前清空、结束后清掉测试里加上的 handler，
    signal.signal 换成只记下参数的函数。
    """
    monkeypatch.setattr(BaseConfig, "logs_root", tmp_path / "logs")

    def fake_signal(signum: int, handler: Any) -> None:
        calls.signals.append((signum, handler))

    monkeypatch.setattr(signal, "signal", fake_signal)


@pytest.fixture(autouse=True)
def fake_devices(
    monkeypatch: pytest.MonkeyPatch,
    calls: Calls,
    make_screen: Callable[..., Any],
    controller: Any,
    make_memory: MemoryFactory,
) -> Devices:
    """create_devices 换成不连接、直接返回一个假 Devices 的函数，并记下收到的机器名。

    这个假 Devices 要过 check_devices：假 Screen 的图是真机截图，假 Memory 的 title_id 是剑的。
    """
    devices = Devices(make_screen([IMAGE.read_bytes()]), controller, make_memory(TITLE_ID))

    def create_devices(switch: str) -> Devices:
        calls.create_devices.append(switch)
        return devices

    monkeypatch.setattr("control_switch.__main__.create_devices", create_devices)
    return devices


@pytest.fixture
def install(monkeypatch: pytest.MonkeyPatch, calls: Calls) -> Callable[..., SimpleNamespace]:
    """返回一个函数：传入 STEPS，把 load_script 换成返回这个假脚本的函数，
    check_buttons 换成只记下调用；返回这个假脚本。

    假脚本有 REQUIRES（三样都要）和 TITLE_IDS（和假 Memory 的 title_id 对得上），
    SESSION 接收 (机器名, devices, log)，用传进来的 log 建 Session（notifier 是假的）。
    """

    def session(switch: str, devices: Devices, log: Any) -> Any:
        sw = Session(BaseConfig(), switch, devices, log)
        sw.notifier = RecordingNotifier()  # type: ignore[assignment]
        calls.sessions.append(sw)
        return sw

    def setup(steps: dict[str, Callable[[Any], str]]) -> SimpleNamespace:
        script = SimpleNamespace(
            STEPS=steps, SESSION=session, REQUIRES=REQUIRES, TITLE_IDS=(TITLE_ID,)
        )

        def fake_load_script(name: str) -> SimpleNamespace:
            calls.load_script.append(name)
            return script

        monkeypatch.setattr("control_switch.__main__.load_script", fake_load_script)
        monkeypatch.setattr("control_switch.__main__.check_buttons", calls.check_buttons.append)
        return script

    return setup


@pytest.fixture
def forbid_connect(monkeypatch: pytest.MonkeyPatch) -> None:
    """load_script 换成一调用就失败的函数：用来确认这条命令根本不会去找脚本、连接 Switch。"""

    def fail(name: str) -> None:
        raise AssertionError(f"不该去加载脚本：{name}")

    monkeypatch.setattr("control_switch.__main__.load_script", fail)


def log_files(tmp_path: Path, pattern: str = "*.log") -> list[Path]:
    """日志根目录下所有的日志文件。"""
    return sorted((tmp_path / "logs").rglob(pattern))


def logged_text(tmp_path: Path) -> str:
    """日志根目录下所有日志文件的内容。"""
    return "".join(path.read_text(encoding="utf-8") for path in log_files(tmp_path))


def assert_devices_closed_once(devices: Devices) -> None:
    """create_devices 返回的三个假设备：每个各被关了一次。"""
    fakes: list[Any] = [devices.screen, devices.controller, devices.memory]
    assert [fake.close_calls for fake in fakes] == [1, 1, 1]


def failed_files(tmp_path: Path, script: str = "swsh/lair", switch: str = "test") -> list[Path]:
    """出错时 sw.log.directory/failed 下写出的所有截图。"""
    return sorted((tmp_path / "logs" / script / switch / FAILED_DIR).rglob("*.jpg"))


# ---------- 命令行参数 ----------


def test_run_with_unknown_script_exits_listing_scripts_without_creating_log(
    tmp_path: Path, calls: Calls
) -> None:
    """main(["run", "没有/这个", "test"])：抛 SystemExit，报错里有可以用的名字；这时还没有日志，
    不建日志目录，不创建设备。
    """
    with pytest.raises(SystemExit) as error:
        main(["run", "没有/这个", "test"])
    assert "swsh/lair" in str(error.value)
    assert calls.create_devices == []
    assert not (tmp_path / "logs").exists()


def test_unknown_command_exits(forbid_connect: None) -> None:
    """main(["不认识的命令"])：抛 SystemExit，不去加载脚本。"""
    with pytest.raises(SystemExit):
        main(["不认识的命令"])


def test_find_command_is_gone(forbid_connect: None, capsys: pytest.CaptureFixture[str]) -> None:
    """find 命令删掉了（找 ip 改成独立的 scripts/find_switch.py）：main(["find", "test"]) 当作不认识的命令，
    打印用法，退出码不是 0。
    """
    with pytest.raises(SystemExit) as error:
        main(["find", "test"])
    assert error.value.code not in (0, None)
    assert "用法" in capsys.readouterr().out


def test_no_command_prints_usage_and_exits_nonzero(
    forbid_connect: None, capsys: pytest.CaptureFixture[str]
) -> None:
    """main([])：打印用法，抛 SystemExit，退出码不是 0，不去加载脚本。"""
    with pytest.raises(SystemExit) as error:
        main([])
    assert error.value.code not in (0, None)
    assert capsys.readouterr().out != ""


@pytest.mark.parametrize(
    "args", [["run"], ["run", "swsh/lair"], ["restart"], ["run", "swsh/lair", "test", "多的"]]
)
def test_command_with_wrong_argument_count_prints_usage_and_exits_nonzero(
    args: list[str], calls: Calls, capsys: pytest.CaptureFixture[str]
) -> None:
    """run 没写脚本名或机器名、restart 没写机器名、参数多了：打印用法，退出码不是 0，不加载脚本。"""
    with pytest.raises(SystemExit) as error:
        main(args)
    assert error.value.code not in (0, None)
    assert capsys.readouterr().out != ""
    assert calls.load_script == []


def test_main_installs_exit_handlers_for_sigterm_and_sighup(
    install: Callable[..., SimpleNamespace], calls: Calls
) -> None:
    """main 为 SIGTERM、SIGHUP 装上处理函数（收到终止信号时走正常退出流程，让 finally 关设备）。"""
    install({})
    with pytest.raises(SystemExit):
        main(["run", "swsh/lair", "test"])
    assert {signum for signum, _ in calls.signals} == {signal.SIGTERM, signal.SIGHUP}
    assert all(handler is _exit_on_signal for _, handler in calls.signals)


@pytest.mark.parametrize("sig", [signal.SIGTERM, signal.SIGHUP])
def test_exit_on_signal_raises_system_exit_with_128_plus_signal(sig: signal.Signals) -> None:
    """终止信号的处理函数抛 SystemExit，退出码是 128 加信号值。"""
    with pytest.raises(SystemExit) as error:
        _exit_on_signal(sig, None)
    assert error.value.code == 128 + sig


def test_python_m_control_switch_runs_main(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    """python -m control_switch 走的是 main()：不带命令时打印用法、以非 0 退出。

    防止 __main__.py 末尾的 `if __name__ == "__main__": main()` 被删掉或写错，
    python -m control_switch 什么都不做就正常退出。runpy 重新执行模块。
    """
    monkeypatch.setattr(sys, "argv", ["python -m control_switch"])
    with warnings.catch_warnings():
        # control_switch.__main__ 已经被这个文件引用过，runpy 再执行一次时会提醒
        warnings.simplefilter("ignore", RuntimeWarning)
        with pytest.raises(SystemExit) as error:
            runpy.run_module("control_switch", run_name="__main__")
    assert error.value.code not in (0, None)
    assert "用法" in capsys.readouterr().out


# ---------- run：跑步骤 ----------


def test_run_passes_script_name_and_switch_to_load_script_and_create_devices(
    install: Callable[..., SimpleNamespace], calls: Calls
) -> None:
    """main(["run", "sv/outbreak", "test"])：load_script 收到的名字、create_devices 收到的机器名就是命令行里写的。"""
    install({})
    with pytest.raises(SystemExit):
        main(["run", "sv/outbreak", "test"])
    assert calls.load_script == ["sv/outbreak"]
    assert calls.create_devices == ["test"]


def test_run_uses_command_line_arguments_when_argv_is_none(
    install: Callable[..., SimpleNamespace], calls: Calls, monkeypatch: pytest.MonkeyPatch
) -> None:
    """main() 不传 argv：用 sys.argv[1:]，这里是 run sv/outbreak test。"""
    install({})
    monkeypatch.setattr(sys, "argv", ["control-switch", "run", "sv/outbreak", "test"])
    with pytest.raises(SystemExit):
        main()
    assert calls.load_script == ["sv/outbreak"]


def test_run_writes_log_to_main_log_under_script_and_switch_directory(
    install: Callable[..., SimpleNamespace], tmp_path: Path
) -> None:
    """run：日志在 logs_root/脚本名/机器名/start/启动时间/main.log，这次运行的日志都写进它。"""

    def initialize(sw: Any) -> str:
        logging.info("步骤里的一条日志")
        return ""

    install({"initialize": initialize})
    main(["run", "swsh/lair", "test"])
    files = log_files(tmp_path, "main.log")
    assert len(files) == 1
    assert files[0].parent.parent == tmp_path / "logs" / "swsh" / "lair" / "test" / "start"
    assert "步骤里的一条日志" in files[0].read_text(encoding="utf-8")


def test_run_session_gets_switch_name_devices_and_started_log(
    install: Callable[..., SimpleNamespace], calls: Calls, fake_devices: Devices, tmp_path: Path
) -> None:
    """run：SESSION 收到的机器名是命令行里写的，设备是 create_devices 返回的，log 的目录是
    logs_root/脚本名/机器名；check_buttons 收到的就是这个 Session。
    """
    install({"initialize": lambda sw: ""})
    main(["run", "swsh/lair", "test"])
    (sw,) = calls.sessions
    assert sw.switch == "test"
    assert sw.screen is fake_devices.screen
    assert sw.controller is fake_devices.controller
    assert sw.log.directory == tmp_path / "logs" / "swsh" / "lair" / "test"
    assert calls.check_buttons == [sw]


def test_run_runs_steps_in_order_until_name_not_in_steps(
    install: Callable[..., SimpleNamespace],
) -> None:
    """假脚本两步：从 initialize 开始，它返回第二步的名字，第二步返回不在 STEPS 里的名字，
    各被调一次，main 正常返回。
    """
    order: list[tuple[str, str]] = []

    def first(sw: Any) -> str:
        order.append(("initialize", sw.step))
        return "second"

    def second(sw: Any) -> str:
        order.append(("second", sw.step))
        return "finished"

    install({"initialize": first, "second": second})
    assert main(["run", "swsh/lair", "test"]) is None
    assert order == [("initialize", "initialize"), ("second", "second")]


def test_run_sets_sw_step_before_each_step_is_called(
    install: Callable[..., SimpleNamespace], calls: Calls
) -> None:
    """run：每一步被调时 sw.step 已经是这一步的名字（截图时会带上）。"""
    seen: list[str] = []

    def first(sw: Any) -> str:
        seen.append(sw.step)
        return "second"

    def second(sw: Any) -> str:
        seen.append(sw.step)
        return ""

    install({"initialize": first, "second": second})
    main(["run", "swsh/lair", "test"])
    assert seen == ["initialize", "second"]
    assert calls.sessions[0].step == "second"


def test_run_starts_from_initialize_not_from_first_listed_step(
    install: Callable[..., SimpleNamespace],
) -> None:
    """run：永远从 Session.FIRST_STEP（initialize）开始，不管它在 STEPS 里排第几。"""
    order: list[str] = []

    def a(sw: Any) -> str:
        order.append("a")
        return ""

    def initialize(sw: Any) -> str:
        order.append("initialize")
        return ""

    install({"a": a, "initialize": initialize})
    main(["run", "swsh/lair", "test"])
    assert order == ["initialize"]


def test_run_exits_when_steps_have_no_initialize(
    install: Callable[..., SimpleNamespace], fake_devices: Devices
) -> None:
    """STEPS 里没有 initialize：抛 SystemExit，报错里写明起点「initialize」，一步都没跑，设备照样关了。"""
    ran: list[str] = []

    def a(sw: Any) -> str:
        ran.append("a")
        return ""

    install({"a": a})
    with pytest.raises(SystemExit) as error:
        main(["run", "swsh/lair", "test"])
    assert "initialize" in str(error.value)
    assert ran == []
    assert_devices_closed_once(fake_devices)


def test_run_closes_each_device_once_after_normal_finish(
    install: Callable[..., SimpleNamespace], fake_devices: Devices
) -> None:
    """步骤正常跑完：create_devices 返回的三个设备各被关了一次。"""
    install({"initialize": lambda sw: ""})
    main(["run", "swsh/lair", "test"])
    assert_devices_closed_once(fake_devices)


def test_run_error_reraises_saves_screenshot_and_notifies(
    install: Callable[..., SimpleNamespace], calls: Calls, tmp_path: Path, fake_devices: Devices
) -> None:
    """某一步先 capture 两张图再抛 RuntimeError：main 抛出同一个异常；日志目录的 failed 下写出两张截图；
    发了一条 @everyone 的通知，文字里有出错的步骤名和错误，files 只有最后一张截图；设备各被关了一次。
    """
    error = RuntimeError("出错了")

    def first(sw: Any) -> str:
        capture(sw, "第一张")
        capture(sw, "第二张")
        raise error

    install({"initialize": first})
    with pytest.raises(RuntimeError) as raised:
        main(["run", "swsh/lair", "test"])
    assert raised.value is error

    files = failed_files(tmp_path)
    assert len(files) == 2
    assert files[-1].name.endswith("-initialize-第二张.jpg")
    sent = calls.sessions[0].notifier.sent
    assert len(sent) == 1
    text, attached = sent[0]
    assert text.startswith("@everyone ")
    assert "initialize" in text
    assert "RuntimeError" in text
    assert "出错了" in text
    assert attached == [files[-1]]
    assert_devices_closed_once(fake_devices)


def test_run_error_writes_step_and_traceback_to_main_log(
    install: Callable[..., SimpleNamespace], tmp_path: Path
) -> None:
    """某一步抛 RuntimeError：main.log 里有「步骤 initialize 出错」、「程序出错」和 traceback（带错误文字）。
    这一步用的是每一轮换的日志文件，出错之后日志写回 main.log。
    """

    def first(sw: Any) -> str:
        sw.log.new_round()
        logging.info("这一轮里的日志")
        raise RuntimeError("出错了")

    install({"initialize": first})
    with pytest.raises(RuntimeError):
        main(["run", "swsh/lair", "test"])
    (main_log,) = log_files(tmp_path, "main.log")
    text = main_log.read_text(encoding="utf-8")
    assert "步骤 initialize 出错" in text
    assert "程序出错" in text
    assert "Traceback" in text
    assert "RuntimeError: 出错了" in text
    assert "这一轮里的日志" not in text


def test_run_error_in_later_step_reports_that_step(
    install: Callable[..., SimpleNamespace], calls: Calls
) -> None:
    """第一步正常、第二步抛错：通知里写的是第二步的名字。"""

    def first(sw: Any) -> str:
        return "second"

    def second(sw: Any) -> str:
        capture(sw, "看图")
        raise RuntimeError("坏了")

    install({"initialize": first, "second": second})
    with pytest.raises(RuntimeError):
        main(["run", "swsh/lair", "test"])
    text = calls.sessions[0].notifier.sent[0][0]
    assert "步骤：second" in text


def test_run_system_exit_passes_through_without_screenshot_or_notification_and_closes_devices(
    install: Callable[..., SimpleNamespace], calls: Calls, tmp_path: Path, fake_devices: Devices
) -> None:
    """某一步抛 SystemExit(3)（收到终止信号时 _exit_on_signal 就是这样退出的）：原样抛出
    （退出码 3，说明退出的是这一步不是启动检查），failed 下没有截图，没发通知，设备各被关了一次。
    """
    exit_request = SystemExit(3)
    called: list[str] = []

    def first(sw: Any) -> str:
        called.append("first")
        capture(sw, "有一张图")
        raise exit_request

    install({"initialize": first})
    with pytest.raises(SystemExit) as raised:
        main(["run", "swsh/lair", "test"])
    assert called == ["first"]
    assert raised.value.code == 3
    assert raised.value is exit_request
    assert failed_files(tmp_path) == []
    assert calls.sessions[0].notifier.sent == []
    assert_devices_closed_once(fake_devices)


# ---------- run：启动阶段的退出 ----------


def test_run_starts_log_before_create_devices_and_logs_the_error_to_main_log(
    monkeypatch: pytest.MonkeyPatch,
    install: Callable[..., SimpleNamespace],
    tmp_path: Path,
    clean_root_logger: logging.Logger,
) -> None:
    """create_devices 抛 DeviceCheckError：main 以 1 退出，不打印 traceback；调 create_devices 时日志已经开始写
    （根 logger 上已经有文件 handler），报错文字写进了 main.log。
    """
    install({"initialize": lambda sw: ""})
    started: list[bool] = []

    def create_devices(switch: str) -> Devices:
        started.append(any(isinstance(h, logging.FileHandler) for h in clean_root_logger.handlers))
        raise DeviceCheckError("取图：不行")

    monkeypatch.setattr("control_switch.__main__.create_devices", create_devices)
    with pytest.raises(SystemExit) as error:
        main(["run", "swsh/lair", "test"])
    assert error.value.code == 1
    assert started == [True]
    text = logged_text(tmp_path)
    assert "取图：不行" in text
    assert "Traceback" not in text


def test_run_exits_with_1_and_logs_message_when_game_is_wrong(
    install: Callable[..., SimpleNamespace],
    calls: Calls,
    fake_devices: Devices,
    tmp_path: Path,
) -> None:
    """假 Memory 的 title_id 是别的游戏：main 以 1 退出，报错（含 Title ID）写进 main.log，没有创建 Session，
    设备各被关了一次。
    """
    install({"initialize": lambda sw: ""})
    memory: Any = fake_devices.memory
    memory.title = OTHER_TITLE_ID
    with pytest.raises(SystemExit) as error:
        main(["run", "swsh/lair", "test"])
    assert error.value.code == 1
    assert OTHER_TITLE_ID in logged_text(tmp_path)
    assert calls.sessions == []
    assert calls.check_buttons == []
    assert_devices_closed_once(fake_devices)


def test_run_with_memory_none_exits_for_script_needing_memory(
    monkeypatch: pytest.MonkeyPatch,
    calls: Calls,
    make_screen: Callable[..., Any],
    controller: Any,
    tmp_path: Path,
) -> None:
    """run sv/outbreak（要读内存），create_devices 返回的 memory 是 None：main 以 1 退出，
    main.log 里有 memory，没有创建 Session，其余设备各被关了一次。
    """
    screen = make_screen([IMAGE.read_bytes()])
    devices = Devices(screen, controller, None)
    monkeypatch.setattr("control_switch.__main__.create_devices", lambda switch: devices)
    with pytest.raises(SystemExit) as error:
        main(["run", "sv/outbreak", "test"])
    assert error.value.code == 1
    assert "memory" in logged_text(tmp_path)
    assert calls.sessions == []
    assert (screen.close_calls, controller.close_calls) == (1, 1)


def test_run_exits_with_1_when_check_buttons_raises_device_check_error(
    install: Callable[..., SimpleNamespace],
    monkeypatch: pytest.MonkeyPatch,
    fake_devices: Devices,
    tmp_path: Path,
) -> None:
    """check_buttons 抛 DeviceCheckError：main 以 1 退出，报错写进 main.log，一步都没跑，设备各被关了一次。"""
    ran: list[str] = []
    install({"initialize": lambda sw: ran.append("initialize") or ""})

    def broken(sw: Any) -> None:
        raise DeviceCheckError("按键：按 HOME，画面没有变化")

    monkeypatch.setattr("control_switch.__main__.check_buttons", broken)
    with pytest.raises(SystemExit) as error:
        main(["run", "swsh/lair", "test"])
    assert error.value.code == 1
    assert "按键：按 HOME" in logged_text(tmp_path)
    assert ran == []
    assert_devices_closed_once(fake_devices)


@pytest.mark.parametrize("raised", [ValueError("缺 ip"), NotImplementedError("还没实现")])
def test_run_reraises_other_errors_from_create_devices_and_logs_traceback(
    install: Callable[..., SimpleNamespace],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
    raised: Exception,
) -> None:
    """create_devices 抛的不是 DeviceCheckError、SwitchesError（比如 ValueError、NotImplementedError）：
    不当作启动报错退出，原样抛出，main.log 里有「程序出错」和 traceback。
    """
    install({"initialize": lambda sw: ""})

    def create_devices(switch: str) -> Devices:
        raise raised

    monkeypatch.setattr("control_switch.__main__.create_devices", create_devices)
    with pytest.raises(type(raised)) as error:
        main(["run", "swsh/lair", "test"])
    assert error.value is raised
    text = logged_text(tmp_path)
    assert "程序出错" in text
    assert "Traceback" in text
    assert str(raised) in text


def test_run_exits_with_1_and_logs_message_when_setting_is_unknown(
    install: Callable[..., SimpleNamespace],
    monkeypatch: pytest.MonkeyPatch,
    use_machine: UseMachine,
    tmp_path: Path,
) -> None:
    """机器的 screen 写了 hdmi（不认识的值），用真的 create_devices：main 抛 SystemExit（不是 SwitchesError），
    退出码是 1，报错（含 hdmi）写进 main.log。
    """
    install({"initialize": lambda sw: ""})
    monkeypatch.setattr("control_switch.__main__.create_devices", real_create_devices)
    use_machine({"screen": "hdmi"})
    with pytest.raises(SystemExit) as error:
        main(["run", "swsh/lair", "test"])
    assert error.value.code == 1
    assert "hdmi" in logged_text(tmp_path)


def test_run_with_controller_serial_and_no_serial_port_exits_without_connecting_botbase(
    install: Callable[..., SimpleNamespace],
    monkeypatch: pytest.MonkeyPatch,
    use_machine: UseMachine,
    tmp_path: Path,
) -> None:
    """机器的 controller 是 serial、serial_port 没写，用真的 create_devices：
    main 以 1 退出，main.log 里有 serial_port，没有连 botbase。
    """
    install({"initialize": lambda sw: ""})
    botbase_connects: list[object] = []

    def connect_botbase(machine: object) -> None:
        botbase_connects.append(machine)
        raise AssertionError("不该连 botbase")

    monkeypatch.setattr("control_switch.__main__.create_devices", real_create_devices)
    monkeypatch.setattr("control_switch.device.factory.connect_botbase", connect_botbase)
    use_machine({"controller": "serial", "serial_port": None})
    with pytest.raises(SystemExit) as error:
        main(["run", "swsh/lair", "test"])
    assert error.value.code == 1
    assert "serial_port" in logged_text(tmp_path)
    assert botbase_connects == []


def test_run_with_screen_capture_exits_with_message_when_card_cannot_open_without_connecting_botbase(
    install: Callable[..., SimpleNamespace],
    monkeypatch: pytest.MonkeyPatch,
    use_machine: UseMachine,
    tmp_path: Path,
) -> None:
    """机器的 screen 是 capture，用真的 create_devices，open_capture_card 抛 DeviceCheckError：
    main 以 1 退出，main.log 里有「取图」，没有连 botbase。
    """
    install({"initialize": lambda sw: ""})
    botbase_connects: list[object] = []

    def connect_botbase(machine: object) -> None:
        botbase_connects.append(machine)
        raise AssertionError("不该连 botbase")

    def open_capture_card(machine: object) -> None:
        raise DeviceCheckError(
            "取图：采集卡打不开（capture_device = 0），检查采集卡有没有插好、序号对不对"
        )

    monkeypatch.setattr("control_switch.__main__.create_devices", real_create_devices)
    monkeypatch.setattr("control_switch.device.factory.connect_botbase", connect_botbase)
    monkeypatch.setattr("control_switch.device.factory.open_capture_card", open_capture_card)
    use_machine({"screen": "capture"})
    with pytest.raises(SystemExit) as error:
        main(["run", "swsh/lair", "test"])
    assert error.value.code == 1
    assert "取图" in logged_text(tmp_path)
    assert botbase_connects == []


# ---------- restart ----------


def test_restart_by_machine_calls_restart_with_base_config_and_closes(
    install: Callable[..., SimpleNamespace],
    monkeypatch: pytest.MonkeyPatch,
    calls: Calls,
    fake_devices: Devices,
    tmp_path: Path,
) -> None:
    """main(["restart", "test"])：不加载脚本，restart 收到用 BaseConfig 和这台机器的设备建的 Session，
    日志目录是 logs_root/restart/机器名；结束后三个设备各被关了一次。
    """
    install({})
    monkeypatch.setattr("control_switch.__main__.restart", calls.restart.append)
    main(["restart", "test"])
    assert calls.load_script == []
    assert calls.create_devices == ["test"]
    assert len(calls.restart) == 1
    sw = calls.restart[0]
    assert type(sw.config) is BaseConfig
    assert sw.switch == "test"
    assert sw.screen is fake_devices.screen
    assert sw.log.directory == tmp_path / "logs" / "restart" / "test"
    assert_devices_closed_once(fake_devices)


def test_restart_writes_a_single_log_file_in_restart_directory(
    install: Callable[..., SimpleNamespace],
    monkeypatch: pytest.MonkeyPatch,
    tmp_path: Path,
) -> None:
    """restart 没有步骤：日志只写一个文件 logs_root/restart/机器名/启动时间.log，没有 start 文件夹。"""
    install({})

    def restart(sw: Any) -> None:
        logging.info("重启中的一条日志")

    monkeypatch.setattr("control_switch.__main__.restart", restart)
    main(["restart", "test"])
    files = log_files(tmp_path)
    assert len(files) == 1
    assert files[0].parent == tmp_path / "logs" / "restart" / "test"
    assert "重启中的一条日志" in files[0].read_text(encoding="utf-8")


def test_restart_with_unknown_machine_exits_with_1_and_logs_name(
    monkeypatch: pytest.MonkeyPatch, use_machine: UseMachine, tmp_path: Path, calls: Calls
) -> None:
    """main(["restart", "bedroom"])，用真的 create_devices：switches.toml 里没有这台，以 1 退出，
    报错里的机器名写进日志，没有调 restart。
    """
    monkeypatch.setattr("control_switch.__main__.create_devices", real_create_devices)
    monkeypatch.setattr("control_switch.__main__.restart", calls.restart.append)
    use_machine({})
    with pytest.raises(SystemExit) as error:
        main(["restart", "bedroom"])
    assert error.value.code == 1
    assert "bedroom" in logged_text(tmp_path)
    assert calls.restart == []


def test_restart_error_propagates_and_still_closes(
    install: Callable[..., SimpleNamespace],
    monkeypatch: pytest.MonkeyPatch,
    fake_devices: Devices,
    tmp_path: Path,
) -> None:
    """restart 抛 RuntimeError：异常抛出来，日志里有「程序出错」和 traceback，三个设备也各被关了一次。"""
    install({})
    error = RuntimeError("重启失败")

    def failing(sw: Any) -> None:
        raise error

    monkeypatch.setattr("control_switch.__main__.restart", failing)
    with pytest.raises(RuntimeError) as raised:
        main(["restart", "test"])
    assert raised.value is error
    text = logged_text(tmp_path)
    assert "程序出错" in text
    assert "RuntimeError: 重启失败" in text
    assert_devices_closed_once(fake_devices)


def test_restart_does_not_exit_when_game_is_wrong(
    install: Callable[..., SimpleNamespace],
    monkeypatch: pytest.MonkeyPatch,
    calls: Calls,
    fake_devices: Devices,
) -> None:
    """restart：假 Memory 的 title_id 是别的游戏：不因为游戏不对而退出，restart 被调了一次，main 没有抛 SystemExit。"""
    install({})
    monkeypatch.setattr("control_switch.__main__.restart", calls.restart.append)
    memory: Any = fake_devices.memory
    memory.title = OTHER_TITLE_ID
    main(["restart", "test"])
    assert len(calls.restart) == 1


def test_restart_does_not_require_memory(
    monkeypatch: pytest.MonkeyPatch,
    calls: Calls,
    make_screen: Callable[..., Any],
    controller: Any,
) -> None:
    """restart 只用取图和按键，机器没有读内存的设备（memory 是 None）也能重启，restart 被调了一次。"""
    devices = Devices(make_screen([IMAGE.read_bytes()]), controller, None)
    monkeypatch.setattr("control_switch.__main__.create_devices", lambda switch: devices)
    monkeypatch.setattr("control_switch.__main__.restart", calls.restart.append)
    main(["restart", "test"])
    assert len(calls.restart) == 1
