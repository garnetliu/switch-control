"""control_switch.clients.log：一次运行的日志，输出到终端和文件。

时间是假的：log 模块里的 time 换成每调一次 strftime 返回下一个时间戳，同一秒里建的文件名也不会重。
"""

import logging
from itertools import count
from pathlib import Path
from types import SimpleNamespace

import pytest

from control_switch.clients import Log


@pytest.fixture(autouse=True)
def unique_timestamps(monkeypatch: pytest.MonkeyPatch) -> None:
    """Log 取时间命名文件夹、文件用的 time.strftime，换成每次返回不一样的时间戳。"""
    numbers = count(1)
    monkeypatch.setattr(
        "control_switch.clients.log.time",
        SimpleNamespace(strftime=lambda fmt: f"20260101-{next(numbers):06d}"),
    )


def file_handlers(root: logging.Logger) -> list[logging.FileHandler]:
    return [h for h in root.handlers if isinstance(h, logging.FileHandler)]


def terminal_handlers(root: logging.Logger) -> list[logging.Handler]:
    return [
        h
        for h in root.handlers
        if isinstance(h, logging.StreamHandler) and not isinstance(h, logging.FileHandler)
    ]


def test_directory_is_the_one_given_and_nothing_is_created_before_start(
    tmp_path: Path, clean_root_logger: logging.Logger
) -> None:
    """Log(directory) 只记下目录：directory 属性就是它，没 start 之前不建目录、不加文件 handler。"""
    log = Log(tmp_path / "脚本甲" / "lite")
    assert log.directory == tmp_path / "脚本甲" / "lite"
    assert not (tmp_path / "脚本甲").exists()
    assert file_handlers(clean_root_logger) == []


def test_start_writes_to_main_log_in_a_start_time_folder(
    tmp_path: Path, clean_root_logger: logging.Logger
) -> None:
    """start 在 directory/start/启动时间/ 下建 main.log，之后的 logging.info 写进它。"""
    log = Log(tmp_path)
    log.start()
    logging.info("根日志的一条消息")
    main_logs = list((tmp_path / "start").glob("*/main.log"))
    assert len(main_logs) == 1
    assert main_logs[0].parent.name == "20260101-000001"
    assert "INFO: 根日志的一条消息" in main_logs[0].read_text(encoding="utf-8")


def test_start_twice_keeps_one_file_handler(
    tmp_path: Path, clean_root_logger: logging.Logger
) -> None:
    """start 连着调两次（两次运行）：根 logger 上只有一个 FileHandler，是第二次的 main.log。"""
    Log(tmp_path).start()
    Log(tmp_path).start()
    handlers = file_handlers(clean_root_logger)
    assert len(handlers) == 1
    assert Path(handlers[0].baseFilename) == tmp_path / "start" / "20260101-000002" / "main.log"


def test_to_main_before_start_raises_runtime_error(
    tmp_path: Path, clean_root_logger: logging.Logger
) -> None:
    """还没 start 就调 to_main：抛 RuntimeError，没有加文件 handler。"""
    with pytest.raises(RuntimeError, match="start"):
        Log(tmp_path).to_main()
    assert file_handlers(clean_root_logger) == []


def test_new_round_before_start_raises_runtime_error(
    tmp_path: Path, clean_root_logger: logging.Logger
) -> None:
    """还没 start 就调 new_round：抛 RuntimeError。"""
    with pytest.raises(RuntimeError, match="start"):
        Log(tmp_path).new_round()


def test_new_round_switches_to_a_new_file_and_closes_the_previous_one(
    tmp_path: Path, clean_root_logger: logging.Logger
) -> None:
    """new_round 在这次运行的文件夹里换一个以时间命名的文件：只剩一个 FileHandler，
    main.log 的 handler 已关掉，之后的日志只进新文件。
    """
    log = Log(tmp_path)
    log.start()
    first = file_handlers(clean_root_logger)[0]
    logging.info("第一轮之前")
    log.new_round()
    logging.info("第一轮里")
    remaining = file_handlers(clean_root_logger)
    assert len(remaining) == 1
    assert first not in clean_root_logger.handlers
    assert first.stream is None
    run_folder = next((tmp_path / "start").iterdir())
    round_file = Path(remaining[0].baseFilename)
    assert round_file.parent == run_folder
    assert round_file.name != "main.log"
    assert round_file.suffix == ".log"
    assert "第一轮里" in round_file.read_text(encoding="utf-8")
    main_text = (run_folder / "main.log").read_text(encoding="utf-8")
    assert "第一轮之前" in main_text
    assert "第一轮里" not in main_text


def test_to_main_appends_to_the_existing_main_log(
    tmp_path: Path, clean_root_logger: logging.Logger
) -> None:
    """new_round 之后调 to_main：日志接在 main.log 原来的内容后面，不覆盖，新一轮的文件里没有它。"""
    log = Log(tmp_path)
    log.start()
    logging.info("开头")
    log.new_round()
    logging.info("这一轮")
    log.to_main()
    logging.info("结尾")
    run_folder = next((tmp_path / "start").iterdir())
    main_text = (run_folder / "main.log").read_text(encoding="utf-8")
    assert "开头" in main_text
    assert "结尾" in main_text
    assert main_text.index("开头") < main_text.index("结尾")
    assert "这一轮" not in main_text
    assert len(file_handlers(clean_root_logger)) == 1


def test_start_single_writes_one_file_named_by_time_directly_in_directory(
    tmp_path: Path, clean_root_logger: logging.Logger
) -> None:
    """start_single：只写一个 directory/启动时间.log，没有 start 文件夹。"""
    Log(tmp_path).start_single()
    logging.info("重启的一条消息")
    files = list(tmp_path.rglob("*.log"))
    assert files == [tmp_path / "20260101-000001.log"]
    assert not (tmp_path / "start").exists()
    assert "INFO: 重启的一条消息" in files[0].read_text(encoding="utf-8")


def test_other_logger_records_are_not_written_to_the_file(
    tmp_path: Path, clean_root_logger: logging.Logger
) -> None:
    """logging.getLogger("别的名字").warning 的内容没有写进日志文件（第三方库的日志被挡掉）。"""
    Log(tmp_path).start()
    logging.getLogger("别的名字").warning("第三方库的一条消息")
    logging.info("根日志的一条消息")
    content = next((tmp_path / "start").glob("*/main.log")).read_text(encoding="utf-8")
    assert "第三方库的一条消息" not in content
    assert "根日志的一条消息" in content


def test_start_adds_one_terminal_handler_and_only_root_records_reach_it(
    tmp_path: Path,
    clean_root_logger: logging.Logger,
    capsys: pytest.CaptureFixture[str],
) -> None:
    """根 logger 上没有终端 handler 时，start 加上一个，换文件、再 start 也只有一个；终端只输出根日志。

    pytest 在测试开始后才往根 logger 上加自己的终端 handler，所以这里在测试里清空一次。
    """
    clean_root_logger.handlers.clear()
    log = Log(tmp_path)
    log.start()
    log.new_round()
    Log(tmp_path).start()
    assert len(terminal_handlers(clean_root_logger)) == 1
    logging.info("根日志给终端")
    logging.getLogger("别的名字").warning("第三方库给终端")
    err = capsys.readouterr().err
    assert "INFO: 根日志给终端" in err
    assert "第三方库给终端" not in err
