## 回答风格

- 用中文回答，简洁直接
- 我没说的事情就不要做，只做我说了的事情
- 不要说没用的废话和联想
- 不要在代码前后加解释性铺垫，代码本身能说明的就别重复
- 用正常的互联网术语来回答问题
- 不确定的地方直接问，不要给两三个方案让我选
- 回答前先在项目文档和代码里查跟问题有关的信息（机器型号、系统版本、已装的软件等），按查到的回答；查不到就说「不确定」，直接问我，不要用「如果你的……」这种写法带过
- 不要使用你发明的任何单词和句子
- 不要使用任何其他行业的黑话或者你发明的黑话和词语
- 不要写任何给 ai 看的内容，写给人看的内容
- 不要用「让我来帮你...」「首先...」这类开场
- commit message 中不要提及 Codex 或 AI
- commit 的规则按照 `https://www.conventionalcommits.org/zh-hans/v1.0.0/` 的要求生成

## 代码要求

- 代码架构清晰
- 单一职责
- 高内聚低耦合
- 分层清晰
- 依赖倒置
- 命名达意
- 显示优于隐晦
- DRY
- 最小惊讶原则
- 易测性
- 可扩展性和低成本修改

## 电脑和连接

三台电脑在同一个 Tailscale 网络里，互相连一律用 IP（MagicDNS 不生效）。这份说明三台上都会用，先用 `hostname` 看当前是哪一台。

| 叫法 | 电脑名 | Tailscale IP | 用户 | 项目目录 |
|---|---|---|---|---|
| intel | EVANGELION-01（Intel i9 MacBook） | 100.93.61.7 | garnetliu | `~/projects/switch-control` |
| M1 | 57-PC-NB-0075（Apple M1） | 100.94.189.3 | garnet | `~/projects/switch-control` |
| mini | 57block的Mac mini M2（M2 Pro） | 100.100.56.35 | garnet | `~/projects/switch-control` |

连接：

- 连 M1：`ssh garnet@100.94.189.3`，用户名 garnetliu 登不上
- 连 mini：`ssh garnet@100.100.56.35`；intel 上可以直接 `ssh mac-mini-m2`（`~/.ssh/config` 里写好了用户和密钥 `~/.ssh/garnetliu-57b`）
- 连 intel：`ssh garnetliu@100.93.61.7`

用途：

- Switch 接在哪台电脑上会变，用之前先问。每台 Switch 用什么设备写在那台电脑的 `src/control_switch/switches.toml` 里
- M1 上没有 tmux
- mini 上是一份旧代码，没有在跑脚本

同步代码到 M1：M1 连不上 GitHub，从 intel `git push --no-verify` 到 M1 仓库的一个临时分支，再在 M1 上 `git merge --ff-only`。M1 上 `uv sync` 之后 cv2 坏了就跑 `uv sync --reinstall-package opencv-python`。

## 改代码的流程

- 检查代码或者调整结构时，先从整体看：对照「代码要求」、下面的目录分层和各层之间的引用关系，把要改成什么样、怎么改一次规划好，确认之后再动手。不要只列出一条条问题，查一遍改一遍地循环
- 规划里写明：每一层的规则和现在不符合的地方、由规则得出的改动、每项改动的代价、不改的东西和原因、什么算改完
- 每一项改法先和别的改动、现有代码放在一起核对，确认不会带进新的重复或者放错层，再写进规划
- 每次改完，按「代码要求」把这次改动检查一遍，再对照规划核对一次；不重新做全量检查，不追加新一轮问题
- 改完跑 `make lint`（ruff 和引用方向检查）和 `uv run pyright src/control_switch`，都通过才算完；不主动跑测试

## 目录分层

`src/control_switch` 下的目录只能从上往下引用，每一层可以引用排在它后面的所有层，不能引用排在它前面的：

```
__main__ → games → flows → session → screens → clients → config → types
```

`games` 里每个脚本的目录也按同样的规则分层，最上面是这个脚本的 `script.py`：

```
script → flows → session → screens → clients → config → types
```

这两条规则写在 `pyproject.toml` 的 `[tool.importlinter]` 里，`make lint` 会检查，引用错了层提交时直接报错。脚本里没有的层可以不建，新加的脚本要加进第二条规则的 `containers`。

每个包的 `__init__.py` 导出对外的类，外面从包引用。

`screens` 里的「画面」指能用一组固定的判定条件认出来的一组截图。同一个画面里选中的项、光标位置不同，还是同一个画面：比如一个菜单不管选中哪一项都是这个菜单。要等这个画面的某种状态（某一项被选中、离开这个画面）时，这个画面放一个文件夹，每种状态一个类，继承这个画面的类，只多写自己那一项。

| 层 | 只管什么 | 可以引用 | 不能做什么 |
|---|---|---|---|
| `__main__` | 读命令，找到脚本，建 Script 调 `run()`；启动报错只在这一处转成退出 | 后面全部 | 不检查设备，不知道脚本里有什么 |
| `games` | 每个游戏、每个脚本自己的东西，里面再按同样的规则分层；基类 `Script`（`games/script.py`）管一个脚本怎么运行：建 Session，每台机器一条线程，线程里拿锁、开设备、检查脚本要的设备（`REQUIRES`）、跑 `run_machine`、关设备，出错或收到终止信号时叫停所有机器，出错时存截到的图；每个脚本的 `script.py` 继承它，写 `run_machine` | `flows` 到 `types` | |
| `flows` | 跨画面的流程，一个文件一个类，构造时收 `(sw, switch)`；基类 `Flow` 用这台机器的设备等画面（`detect`、`wait_for`、`press_until`）：每截一张图交给传进来的画面对象，留下这次等待截到的图，超时时连同等的全部画面的说明一起报错 | `session` 到 `types` | 不出现坐标、颜色；判断画面调画面类 |
| `session` | 一次运行的状态：配置、这次运行的目录、`main.toml`（`run_file`，读写都在 `clients` 的 `RunFile` 里）、PKHeX、叫停的信号、停一段时间（`pause`，停的时候被叫停马上抛错） | `screens` 到 `types` | 不含流程，不管运行（线程、设备），不等画面 |
| `screens` | 一个文件一个画面类，只判断：区域、`_check`、说明（`description`）、要连续满足几张（`stable_count`）、等它最多多久（`timeout`）、按键后多久补按（`interval`）；基类 `Screen` 给出 `matches`（只看一张图，连续满足几张在 Flow 里数）；用轮廓、文字、颜色哪种检查认画面，由画面类自己在 `_check` 里决定 | `clients` 到 `types` | 不按键、不等画面，按键和等画面写在流程里；一张图上的结果从 `Screenshot` 取，不自己裁剪、转颜色 |
| `clients` | 外部服务（Discord、PKHeX）、日志、一次运行的 `main.toml`（`RunFile`：新建、读写、检查每一项，脚本有自己的设置和要记的数据时继承它）、设备、一台机器 `Switch`（继承 `Device`，脚本有自己每台机器的数据时继承它挂上去）、截图 `Screenshot`（一张截图和它上面的检查：文字、颜色、轮廓）、全部的错误类型 `errors.py`（`__main__` 全部接住，脚本只接自己要处理的）；脚本自己的 `clients` 放这个游戏的东西，例如存档块、`RunFile` 的子类、带着这台机器数据的 `Switch` 子类 | `config`、`types` | 不知道流程，`src/control_switch/clients` 也不知道游戏；设备不做检查 |
| `config` | 配置的值，和仓库根目录、`runs/`、锁目录这几个路径 | `types` | 只放几处都用、或者每个脚本可能要改的值；只有一处用的固定值写在用它的文件里 |
| `types` | 全包共用的类型：区域、颜色、画面、按键名、摇杆名、截图上的标记。名字只在这里写一次 | 无 | |
