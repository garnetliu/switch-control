@AGENTS.md

## 电脑和连接

三台电脑在同一个 Tailscale 网络里，互相连一律用 IP（MagicDNS 不生效）。这份说明三台上都会用，先用 `hostname` 看当前是哪一台。

| 叫法 | 电脑名 | Tailscale IP | 用户 | 项目目录 |
|---|---|---|---|---|
| intel | EVANGELION-01（Intel i9 MacBook） | 100.93.61.7 | garnetliu | `~/projects/switch-control` |
| M1 | 57-PC-NB-0075（Apple M1） | 100.94.189.3 | garnet | `~/projects/control-switch`（目录名和另外两台不一样） |
| mini | 57block的Mac mini M2（M2 Pro） | 100.100.56.35 | garnet | `~/projects/switch-control` |

连接：

- 连 M1：`ssh garnet@100.94.189.3`，用户名 garnetliu 登不上
- 连 mini：`ssh garnet@100.100.56.35`；intel 上可以直接 `ssh mac-mini-m2`（`~/.ssh/config` 里写好了用户和密钥 `~/.ssh/garnetliu-57b`）
- 连 intel：`ssh garnetliu@100.93.61.7`

用途：

- M1 接着 Switch（lite 用采集卡 + 串口单片机，living 用 botbase），脚本都在它上面跑（`make start script=... switch=lite|living`）。M1 上没有 tmux
- mini 上是一份旧代码，没有在跑脚本

同步代码到 M1：M1 连不上 GitHub，从 intel `git push --no-verify` 到 M1 仓库的一个临时分支，再在 M1 上 `git merge --ff-only`。M1 上 `uv sync` 之后 cv2 坏了就跑 `uv sync --reinstall-package opencv-python`。

## 改代码的流程

- 检查代码或者调整结构时，先从整体看：对照「代码要求」、下面的目录分层和各层之间的引用关系，把要改成什么样、怎么改一次规划好，确认之后再动手。不要只列出一条条问题，查一遍改一遍地循环
- 规划里写明：每一层的规则和现在不符合的地方、由规则得出的改动、每项改动的代价、不改的东西和原因、什么算改完
- 每一项改法先和别的改动、现有代码放在一起核对，确认不会带进新的重复或者放错层，再写进规划
- 每次改完，按「代码要求」把这次改动检查一遍，再对照规划核对一次；不重新做全量检查，不追加新一轮问题
- 改完跑 `make lint`（ruff 和引用方向检查）和 `uv run pyright src/control_switch`，都通过才算完；不主动跑测试

## 目录分层

`src/control_switch` 下的目录只能从上往下引用，同一层的互相不引用：

```
__main__ → games → actions → session → verify / device / clients / config → types
```

这条规则写在 `pyproject.toml` 的 `[tool.importlinter]` 里，`make lint` 会检查，引用错了层提交时直接报错。

| 层 | 只管什么 | 可以引用 |
|---|---|---|
| `types` | 全包共用的类型：区域、颜色、画面、按键名、摇杆名。名字只在这里写一次 | 无 |
| `config` | 配置的值。只放几处都用、或者每个脚本可能要改的；只有一处用的固定值写在用它的那个文件里 | 无 |
| `clients` | 外部服务（Discord、PKHeX）和日志。不知道游戏的流程 | 无 |
| `device` | 硬件和机器配置（`switches.toml`）。不知道脚本要什么；`base.py` 里的接口只有方法签名，不放实现 | `types` |
| `verify` | 看图得结论，包括两张图的比较。不按键、不等待 | `types` |
| `session` | 一次运行的状态（配置、设备、日志、通知、截图）。不含流程，不负责关设备 | 上面四层 |
| `actions` | 拿 `sw` 做的操作流程：截图、等画面、按键、重启、启动检查。图像判断调 `verify`，不自己算 | `session`、`verify`、`device` 的接口 |
| `games` | 每个游戏自己的配置、判断、流程和步骤，里面按同样的分法再分一遍 | 以上全部 |
| `__main__` | 把各层组装起来：开日志、创建设备、启动检查、跑步骤、关设备；启动报错只在一处转成退出 | 以上全部 |
