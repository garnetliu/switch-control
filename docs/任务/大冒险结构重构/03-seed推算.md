# 任务 03：从 seed 推算（Xoroshiro、Lair）和路线怎么连（Routes）

## 目标

新建三个 class：

- `clients/xoroshiro.py` 的 `Xoroshiro`：随机数生成器。
- `clients/lair.py` 的 `Lair`：从 seed 算租借候选、每层对手、地图类型、布局、首领、队友拿到谁。多三个公开方法，任务 04 的 `Walker` 用它们接着往下推，不用再碰 `Lair` 的私有成员。
- `clients/routes.py` 的 `Routes`：一种地图上节点怎么连、有哪些路线、一条路线依次经过哪些位置、路上按先后会遇到什么。

## 开始前的状态

- 任务 00、01、02 已完成。用得到的：
  - `control_switch.games.swsh.max_lair.types.Path`：`tuple[tuple[int, int], ...]`，路线上的三个节点 `[(1, 列), (2, 列), (3, 列)]`。
  - `control_switch.games.swsh.max_lair.clients.GameData`（任务 02）：
    - `lair_rows() -> list[list]`：遭遇表，每行 `[species, form, 是不是首领, ..., 属性1(下标 4), 属性2(下标 5)]`。
    - `name_id(species: int, form: int) -> str`
    - `boss_pokemon() -> dict[str, Boss]`（`Boss.id_num` 是图鉴编号）
    - `first_draw_top(legends: Sequence[str]) -> int`
    - `lair_legends(other_version, caught, ultra_beasts_unlocked) -> list[str]`
- 旧代码：
  - `src/control_switch/games/swsh/lair/xoroshiro.py`（24 行）：`Xoroshiro(seed)`，`next_u32()`、`draw(top)`，状态是 `s0`、`s1`。
  - `src/control_switch/games/swsh/lair/lair.py`（215 行）：
    - 9 行 `MAP_TYPES`；12–27 行 `_mt19937`；30–45 行 `_first(rows, seed, used)`（拿 seed 洗一遍遭遇表，取第一行不是首领、也不在 `used` 里的）。
    - `Lair(data, seed, extra=0)`：`candidates`（69 行）、`encounters`（73 行）、`map_type`（78 行）、`layout`（83 行）、`boss`（92 行，读 `data.lair_legends()`）、`fate`（97–157 行）、`teammates`（159 行）、`_picks`（176–215 行）。
    - `_picks` 里 `partners = 3` 是写死的局部变量（181 行）；第一次抽数的上限读 `data.first_draw_top()`（193 行）；抽完 10 个对手后把随机数状态记在 `self._after`（214 行）。
  - `src/control_switch/games/swsh/lair/next_columns.py`（34 行）：`next_columns(map_type, row, col)`。
  - `src/control_switch/games/swsh/lair/plan.py`：108–114 行 `positions(path)`、117–124 行 `paths(map_type)`。这个文件别的部分（`Plan`、`Fate`、`fate`、`rotate`、`fight`、`decide`、`Planner` 等）不搬。
  - `src/control_switch/games/swsh/lair/upstream.py`：
    - 167–174 行 `schedule_of(path, events)`。
    - `Walker.__init__` 197–203 行直接读 `lair._after`、调 `lair._picks()`，并且自己判断首领是不是双属性；`offer`（251 行）、`scientist`（258、264 行）引用 `lair.py` 的 `_first`。这是任务 04 要去掉的，这个任务先把要用的公开方法准备好。
- 旧测试可以参考：`tests/games/swsh/lair/test_lair.py`、`tests/games/swsh/lair/test_plan.py`（只有测 `positions`、`paths` 的）、`tests/games/swsh/lair/test_upstream.py`（测 `schedule_of` 的）。基准 seed 是 `3076008315599927110`（`tests/games/swsh/lair/conftest.py` 的 `SEED`），配的名单是 `FixedConfig`（同一个文件 34–69 行）。

## 约定

### 每个任务都要照做的

- `AGENTS.md`「代码要求」逐条照做，reviewer 逐条查。
- `verify/`（swsh 层和 `max_lair` 里的都一样）的文件只能引用 `ImageChecker`、`control_switch.types`、`control_switch.verify.text` 和同一层的判断；`max_lair/verify/` 可以引用 `swsh/verify/`，反过来不行。要图标库、名字表的由调用方传进来。
- `steps/` 里不出现坐标、颜色、`has_memory` 判断、算分。
- 只被一个函数用的常数写成那个函数的局部变量；`config.py` 里不放坐标、阈值、内存地址；运行时不往 config 里写。
- 行为和旧脚本一样：每个新函数照下面写明的旧代码哪个函数哪几行搬。
- 不改 `games/swsh/lair/` 和 `tests/games/swsh/lair/`。
- 新代码不引用 `games/swsh/lair/` 和旧的 `swsh/field.py`、`pokemon.py`、`scoring.py`、`pk8.py`（宝可梦类型用 `control_switch.games.swsh.types`，`Field`、`DamageCalculator`、`Pk8Reader` 用 `control_switch.games.swsh.clients`）。
- 不能有循环引用：`max_lair/clients/` 不引用 `session.py`、`actions/`、`steps/`，要用的东西由构造函数或方法的参数传进来。`clients/` 一个文件一个 class。

### 这个任务的

三个新文件，`clients/__init__.py` 导出 `Xoroshiro`、`Lair`、`Routes`。

#### `clients/xoroshiro.py`

```python
class Xoroshiro:
    def __init__(self, seed: int) -> None: ...
    def next_u32(self) -> int: ...
    def draw(self, top: int) -> int: ...
    def copy(self) -> "Xoroshiro": ...
```

前三个照旧 `xoroshiro.py` 搬。`copy()` 是新加的：返回状态一样的另一个生成器，两个各走各的。旧代码复制状态都是 `Xoroshiro(0)` 再改 `s0`、`s1`（`upstream.py` 201–202、210–211 行），新代码一律用 `copy()`，`s0`、`s1` 不在 class 外面读写。

#### `clients/lair.py`

```python
class Lair:
    def __init__(self, data: GameData, seed: int, legends: Sequence[str],
                 extra: int = 0, partners: int = 3) -> None: ...
    def candidates(self) -> list[str]: ...
    def encounters(self) -> dict[str, list[str]]: ...
    def map_type(self) -> str: ...
    def layout(self) -> int: ...
    def boss(self) -> str: ...
    def teammates(self, starter: int) -> list[str]: ...
    def rng_after_encounters(self, boss: str) -> Xoroshiro: ...
    def picked(self) -> set[tuple[int, int]]: ...
    def pick_unused(self, shuffle_seed: int, used: Collection[tuple[int, int]]) -> tuple[tuple[int, int], str]: ...
```

- `legends`：这个存档现在大冒险里还能遇到的神兽，按游戏里的顺序，就是 `data.lair_legends(...)` 的结果，由调用方传（任务 05 的 `Planner` 从记下来的状态算）。第一次抽数的上限用 `data.first_draw_top(legends)`；`boss()` 返回 `legends[第一次抽到的数]`。
- `partners`：电脑队友有几个，默认 3。旧代码是 `_picks` 里写死的局部变量，改成构造函数的参数，算法（旧 193、199–204 行按 `partners` 分的那几处）不变。流程里都用默认值。
- `candidates`、`encounters`、`map_type`、`layout`、`teammates`：照旧代码同名方法。`MAP_TYPES` 只有 `map_type` 用，写成它的局部变量。
- `rng_after_encounters(boss)`（新）：抽完 10 个对手之后接着往下用的随机数生成器。`boss` 是首领的 name_id；首领是双属性的（遭遇表里是首领、图鉴编号一样、两个属性不同的行存在）先用掉 1 个随机数。就是旧 `Walker.__init__` 197–203 行做的事。每次调返回一个新的，调用方怎么用都不影响 `Lair` 和别的调用方。
- `picked()`（新）：这一局已经抽出来的 16 只（6 只候选加 10 个对手）的 `(species, form)`。每次返回新的集合。
- `pick_unused(shuffle_seed, used)`（新）：拿 `shuffle_seed` 洗一遍遭遇表，取第一只不是首领、也不在 `used` 里的，返回 `((species, form), name_id)`。就是旧 `_first` 加 `data.name_id`。不改 `used`，记不记进去由调用方定。
- `_mt19937` 和洗牌是 `Lair` 的私有方法，不是模块里的函数（一个文件一个 class，别的文件不再引用 `_first`）。
- 不搬：`fate`。

#### `clients/routes.py`

```python
class Routes:
    def __init__(self, map_type: str) -> None: ...
    def next_columns(self, row: int, col: int) -> tuple[int, ...]: ...
    def paths(self) -> list[Path]: ...
    @staticmethod
    def positions(path: Path) -> list[str]: ...
    @staticmethod
    def schedule(path: Path, events: dict[str, list[str]]) -> list[str]: ...
```

- `map_type` 是 `"2x3"`、`"2x2"`、`"3x2"`。
- `next_columns(row, col)`：照旧 `next_columns.py`。
- `paths()`：照旧 `plan.paths`（117–124 行），顺序不变（打分一样高时取靠前的，顺序变了选的路线会变）。
- `positions(path)`：照旧 `plan.positions`（108–114 行）。
- `schedule(path, events)`：照旧 `upstream.schedule_of`（167–174 行）。

## 写测试

一个 class 一个测试文件，放 `tests/games/swsh/max_lair/clients/`：`test_xoroshiro.py`、`test_lair.py`、`test_routes.py`。用任务 02 在 `tests/games/swsh/max_lair/conftest.py` 里的 `data` 夹具。期望值凡是说「照旧代码」的，自己用旧的 `control_switch.games.swsh.lair`、基准 seed `3076008315599927110`、`FixedConfig` 的名单跑出来写进测试，不要推算；测试文件本身不引用旧的 `lair`。

`legends` 夹具（加进 `conftest.py`）：`data.lair_legends(...)` 传 `FixedConfig` 那组名单的结果（21 只）。

1. `Xoroshiro`：
   - 固定 seed 连着 `next_u32()` 几次、`draw(2)`、`draw(9)`、`draw(20)` 的值照旧代码。
   - `copy()`：复制出来的接着抽和原来的接着抽一样；一个抽了不影响另一个。
2. `Lair`（基准 seed，`legends` 夹具）：
   - `candidates()`、`encounters()`、`map_type()`、`layout()`、`boss()`、`teammates(0)`、`teammates(1)`、`teammates(2)` 照旧代码。旧用例在 `tests/games/swsh/lair/test_lair.py`，里面别的 seed 的用例也照搬。
   - `extra=1` 时结果和 `extra=0` 不一样，值照旧代码。
   - `legends` 少一只（上限变小）时 `boss()` 取的是传进来的名单里的；改 config 不影响。
   - `partners`：默认 3 和显式传 3 一样；传 2、1 时 `teammates` 的个数分别是 2、1（旧代码没法直接跑这两种，只核对个数和不报错）。
   - `rng_after_encounters(boss)`：首领是单属性的和双属性的各一只，返回的生成器接着 `next_u32()` 的前几个值照旧代码（旧代码怎么得到：建旧 `Walker`，读它的 `rng`）；连调两次得到的两个互不影响。
   - `picked()`：16 个，就是 `candidates()` 和 `encounters()` 那 16 只的 `(species, form)`；改返回的集合不影响下一次调。
   - `pick_unused(shuffle_seed, used)`：固定的 `shuffle_seed`、`used = lair.picked()`，结果照旧 `_first` 加 `name_id`；返回的那只不在 `used` 里、不是首领；调完 `used` 没变。
   - `Lair` 没有 `fate`。
3. `Routes`：
   - `next_columns`：三种地图每个节点都核对（照旧 `next_columns.py` 的表），第 0 层是 `(0, 1)`。
   - `paths()`：三种地图各自的条数和完整列表照旧 `plan.paths`，顺序一样。
   - `positions(path)`：照旧 `plan.positions`，比如 `((1, 0), (2, 1), (3, 2))` 是 `["0-0", "0-0>1-0", "1-0", "1-0>2-1", "2-1", "2-1>3-2", "3-2", "3-2>4-0"]`。
   - `schedule(path, events)`：没有事件时是三个 `catch`；路上有研究员、背包客时排在对的位置；树果不算。旧用例在 `tests/games/swsh/lair/test_upstream.py`。

## 实现

不能改 `tests/`。

1. 建 `clients/xoroshiro.py`、`clients/lair.py`、`clients/routes.py`，`clients/__init__.py` 导出。

## 测试

1. `make test` 全过。
2. `make typecheck` 0 报错。
3. `make lint` 没有新增。

## 要在真机上确认的

不用。
