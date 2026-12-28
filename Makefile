.PHONY: start take view inject format lint test test-integration typecheck coverage

# 机器的名字是 src/control_switch/switches.toml 里 [switch.名字] 的名字。

# 建一次运行：在 runs/<脚本>/<名字>/ 下建 main.toml，填好之后用 make start name=<名字> 启动。
# 脚本有：restart_game 重启游戏，回到游戏里可以操作为止（极巨大冒险途中重启下次要付极矿石罚款）。
# 例如 make take script=restart_game name=test
take:
	uv run control-switch take $(script) $(name)

# 启动 make take 建好的一次运行，用哪些机器看它的 main.toml。例如 make start name=test
start:
	uv run control-switch run $(name)

# 开一个窗口实时显示这台机器的采集卡的画面，在窗口里按 q 关掉。例如 make view switch=lite
view:
	uv run python scripts/view_capture.py $(switch)

# 给进了 RCM 的 Switch 注入 hekate，Switch 关机后再开机要跑一次。先让 Switch 进 RCM、用 USB 线连到 Mac
inject:
	scripts/inject.sh

format:
	uv run ruff format .

# ruff 查写法，lint-imports 查目录之间的引用方向（规则在 pyproject.toml 的 [tool.importlinter]）
lint:
	uv run ruff check .
	uv run lint-imports

test:
	uv run pytest

# 接口测试：起 docker/pkhex-reader 的服务（代码改了会重建），再拿 tests/integration 里的样本逐条请求
test-integration:
	docker compose -f docker/pkhex-reader/compose.yaml up -d --build
	uv run pytest -m integration tests/integration

typecheck:
	uv run pyright

coverage:
	uv run pytest --cov=control_switch --cov-report=term-missing
