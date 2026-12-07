# PKHeX.Core HTTP API

容器里跑着 `PKHeX.Core`，对外有 4 个固定接口，另有一个能执行任意 C# 脚本的 `execute`。项目只用固定接口，`execute` 只给人临时测试用，`src/` 里不允许调（`tests/test_package.py` 会检查）。

## 启动

在仓库根目录运行：

```sh
docker compose -f docker/pkhex-reader/compose.yaml up -d --build
```

服务只监听本机 `127.0.0.1:8787`。检查状态：

```sh
curl http://127.0.0.1:8787/health
```

容器管理：

```sh
docker compose -f docker/pkhex-reader/compose.yaml ps
docker compose -f docker/pkhex-reader/compose.yaml logs -f
docker compose -f docker/pkhex-reader/compose.yaml down
```

## 通用约定

- 固定接口都是 `POST`，路径前缀 `/api/v1`，请求和响应都是 JSON，字段名用下划线小写（`max_hp`）。
- 字节用十六进制字符串，大小写都收，返回大写。
- 名字都是简体中文。
- 请求不对（缺字段、十六进制写错、`format` 不认识、长度不对）回 400：`{"error": "<原因的代号>", "detail": "<一句话>"}`。
  代号有：`invalid_json`、`missing_field`、`invalid_hex`、`unknown_format`、`invalid_length`、`unknown_ball`、`invalid_query`。

## `POST /api/v1/pokemon/parse`

解析一批加密的宝可梦（队伍格式，`0x158` 字节）。

请求：`{"format": "pk8" | "pk9", "records": ["<hex>", ...]}`

响应：`{"pokemon": [...]}`，条数和顺序和 `records` 一样；`records` 是空的回空数组。每只的字段：

| 字段 | 含义 |
|---|---|
| `species`、`form`、`name` | 种类编号、形态、名字 |
| `shiny`、`ec`、`level`、`gender` | 是否闪光、加密常数（整数）、等级、性别 |
| `nature`、`nature_id` | 性格名、性格编号 |
| `ability_number`、`ability_name` | 特性栏位（1、2、4）、特性名 |
| `item`、`item_name` | 携带道具编号、名字 |
| `ball` | 球名 |
| `moves`、`pp` | 四个招式编号、四个 PP |
| `hp`、`max_hp` | 当前、最大 HP |
| `ivs`、`evs` | 个体值、努力值，顺序 HP、攻击、防御、特攻、特防、速度 |
| `ribbons` | 有的全部证章和奖章，和游戏里回忆页按 A 看到的一样不分开，按编号从小到大，「、」隔开；没有是 `""` |
| `affixed_ribbon` | 戴着的那个（回忆页「戴着的奖章」）；没戴是 `""` |
| `scale` | PK9 的体型；PK8 是 `null` |
| `checksum_valid` | 校验和是否正确 |

编号超出名字表范围的，名字给 `""`，不报错（内存正在改的时候会读到乱的编号）。空的格子（种类是 0）照样返回一条。

## `POST /api/v1/pokemon/set_ball`

请求：`{"format": "pk8" | "pk9", "data": "<hex>", "ball": "<球名>"}`

改球、重算校验和、重新加密。响应：`{"data": "<hex>"}`，和传进来的 `data` 一样长。
球名不在球的名字表里（或是第 0 项）回 400，`error` 是 `unknown_ball`。

## `POST /api/v1/block/crypt`

请求：`{"key": <无符号 32 位整数>, "data": "<hex>"}`

`data` 的每个字节和 `SCXorShift32(key)` 依次产生的字节异或。加密和解密是同一个操作，同一个 key 做两次变回原样。
响应：`{"data": "<hex>"}`；`data` 是空的回空字符串。

## `POST /api/v1/sv/species`

朱紫的内部编号和全国图鉴编号互相换算。请求正好写一个：`{"name": "<种类名>"}` 或 `{"internal": <内部编号>}`，都写或都没写回 400（`invalid_query`）。

响应：`{"species": {"name": ..., "national": ..., "internal": ...}}`。
名字不存在、编号换算不出种类时回 `{"species": null}`。

## 核对

接口测试在 `tests/integration/pkhex_reader/`：`test_api.py` 读同目录的 `samples.json`，逐条请求正在运行的服务，和标准答案比。平时的 `make test` 不跑它，要单独跑（会先起容器，代码改了会重建）：

```sh
make test-integration
```

服务不在默认的 `http://127.0.0.1:8787` 时，用环境变量 `PKHEX_API_URL` 换地址；连不上服务时这些测试全部跳过。

标准答案：

- `pokemon/parse` 用游戏里真的宝可梦：`tests/integration/pkhex_reader/captures/` 里的 `pk8-captures.json`、`pk9-captures.json` 是从 living 的盾、朱紫盒子里读出的加密数据，同目录的截图是对应的概要页、评判页、奖章列表等截图。画面上看得到的字段按画面填，其余的用 `execute` 跑旧脚本原文得到（PK9 的体型用 `OVERWORLD_SCRIPT`）。空格子画面上什么都没有，名字、闪光、性格名、球不比，PK9 的体型也不比；这类没有独立标准答案的字段在样本里的 `unchecked` 写明。
- `set_ball`、`block/crypt`、`sv/species` 用 `execute` 跑旧脚本原文得到。`sv/species` 的 `national` 没有独立来源，不比。

改了接口或加了新接口，用 `scripts/record_pkhex_samples.py` 重新生成 `samples.json`（要服务在运行）。

## 加新接口怎么做

项目要用 PKHeX 的新功能时，在这个目录里加固定接口，不要在 `src/` 里用 `execute` 传 C# 脚本。

1. 写 C#：在 `*Endpoints.cs` 里加接口。按功能放：宝可梦相关放 `PokemonEndpoints.cs`，字节块放 `BlockEndpoints.cs`，朱紫的数据放 `SvEndpoints.cs`；都不合适就新建一个 `XxxEndpoints.cs`，写一个 `MapXxxEndpoints` 方法，在 `ApiProgram.cs` 末尾和其他 `Map...Endpoints()` 一起调用。请求、响应的类型加在 `Models.cs`，接口用 `ApiEndpoint.HandleAsync<请求类型>` 包起来（参照 `SvEndpoints.cs`）。
2. 加样本：在 `scripts/record_pkhex_samples.py` 里写一个 `xxx_samples(url)` 函数，用 `execute` 跑一段独立写的脚本得到标准答案，返回样本列表，加进 `SAMPLE_BUILDERS`。
3. 重建容器：

   ```sh
   docker compose -f docker/pkhex-reader/compose.yaml up -d --build
   ```

4. 往 `samples.json` 里加样本（要服务在运行）：

   ```sh
   uv run python scripts/record_pkhex_samples.py
   ```

   它会重新生成整个 `samples.json`。
5. 核对：`make test-integration` 全部通过。
6. 在上面的接口列表里补这个接口的说明，再在 `src/control_switch/clients/pkhex.py` 里加对应的方法。

## `POST /api/v1/execute`

**只给人临时测试用，`src/` 里不允许调。** 提交 C# 脚本，在容器里直接引用 `PKHeX.Core` 的公共类和方法执行。

- `GET /api/v1/capabilities`：脚本的引用、导入的命名空间和输入变量。

请求：

```json
{
  "code": "var pk = AsPK8(); return new { pk.Species, pk.ChecksumValid };",
  "dataHex": "可选的十六进制原始字节",
  "dataBase64": "可选的 Base64 原始字节",
  "input": { "可选": "任意 JSON 输入" }
}
```

脚本可直接使用 `PKHeX.Core` 命名空间，读取 `Input`、`Data`，或调用 `AsPK8()`。响应里的对象递归转换为 JSON（字段名是驼峰）。请求最大 64 MiB，脚本执行时间限制 60 秒。容器没有挂载宿主目录或 Docker socket。
