.PHONY: find start restart view inject format lint test test-integration typecheck coverage

# 机器的名字是 src/control_switch/switches.toml 里 [switch.名字] 的名字。

# 按这台机器的 mac 找它的 ip，写回 src/control_switch/switches.toml，再 ping 一下检查延迟。例如 make find switch=living
find:
	uv run control-switch find $(switch)

# 跑脚本，写成「游戏/脚本」：swsh/lair 是剑盾的极巨大冒险，sv/outbreak 是朱紫的大量出现，sv/egg 是朱紫孵蛋。
# switch 是在哪台机器上跑，必须写。例如 make start script=sv/egg switch=lite
start:
	uv run control-switch run $(script) $(switch)

# 重启这台机器上的游戏，回到游戏里可以操作为止。极巨大冒险途中重启下次要付极矿石罚款。例如 make restart switch=living
restart:
	uv run control-switch restart $(switch)

# 开一个窗口实时显示这台机器的采集卡的画面，在窗口里按 q 关掉。例如 make view switch=lite
view:
	uv run python scripts/view_capture.py $(switch)

# 给进了 RCM 的 Switch 注入 hekate，Switch 关机后再开机要跑一次。先让 Switch 进 RCM、用 USB 线连到 Mac
inject:
	scripts/inject.sh

format:
	uv run ruff format .

lint:
	uv run ruff check .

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
