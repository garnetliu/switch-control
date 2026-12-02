"""交给 PKHeX 服务执行的 C# 脚本。脚本里的 Input 是调用时传的字典。"""

# 加密和解密是同一个操作：和 SCXorShift32（种子是 key）产生的字节逐个异或
CRYPT = """
byte[] Crypt(uint key, byte[] data)
{
    var rng = new SCXorShift32(key);
    for (var i = 0; i < data.Length; i++)
        data[i] = (byte)(data[i] ^ rng.Next());
    return data;
}
"""
CRYPT_SCRIPT = (
    CRYPT
    + """
return Convert.ToHexString(Crypt(
    Input.GetProperty("key").GetUInt32(),
    Convert.FromHexString(Input.GetProperty("data").GetString()!)));
"""
)

# 解密身边宝可梦的块：块开头 header 字节之后，每格 slot 字节，开头 pk_size 字节是 PK9，后面是 3 个 float 的坐标
OVERWORLD_SCRIPT = (
    CRYPT
    + """
var block = Crypt(
    Input.GetProperty("key").GetUInt32(),
    Convert.FromHexString(Input.GetProperty("data").GetString()!));
var header = Input.GetProperty("header").GetInt32();
var slot = Input.GetProperty("slot").GetInt32();
var pkSize = Input.GetProperty("pk_size").GetInt32();
var strings = GameInfo.GetStrings("zh-Hans");
var pokemon = Enumerable.Range(0, (block.Length - header) / slot)
    .Select(i => new { pk = new PK9(block[(header + i * slot)..(header + i * slot + pkSize)]), at = header + i * slot + pkSize })
    .Where(e => e.pk.Species != 0)
    .Select(e => new { e.pk, x = BitConverter.ToSingle(block, e.at), y = BitConverter.ToSingle(block, e.at + 4), z = BitConverter.ToSingle(block, e.at + 8) })
    .Select(e => new
    {
        species = e.pk.Species,
        name = strings.specieslist[e.pk.Species],
        form = e.pk.Form,
        shiny = e.pk.IsShiny,
        nature = strings.natures[(int)e.pk.Nature],
        ec = e.pk.EncryptionConstant,
        marks = string.Join("、", e.pk.GetType().GetProperties()
            .Where(p => p.PropertyType == typeof(bool) && p.Name.StartsWith("RibbonMark") && (bool)p.GetValue(e.pk)!)
            .Select(p => strings.Ribbons.GetName(p.Name))),
        scale = e.pk.Scale,
        position = new[] { e.x, e.y, e.z },
        ivs = new[] { e.pk.IV_HP, e.pk.IV_ATK, e.pk.IV_DEF, e.pk.IV_SPA, e.pk.IV_SPD, e.pk.IV_SPE },
    })
    .ToArray();
return new { size = BitConverter.ToInt32(block, 1), pokemon };
"""
)

SPECIES_ID_SCRIPT = """
var id = Array.IndexOf(GameInfo.GetStrings("zh-Hans").specieslist, Input.GetProperty("name").GetString());
return id <= 0 ? null : (int?)SpeciesConverter.GetInternal9((ushort)id);
"""
SPECIES_NAME_SCRIPT = """
var national = SpeciesConverter.GetNational9((ushort)Input.GetProperty("id").GetInt32());
return GameInfo.GetStrings("zh-Hans").specieslist[national];
"""

# 在连着放的几只宝可梦里找加密常数是 ec 的那只，把球改成 ball；ball 是空字符串就只找、不改（data 是空的）
CHANGE_BALL_SCRIPT = """
var data = Convert.FromHexString(Input.GetProperty("data").GetString()!);
var size = Input.GetProperty("size").GetInt32();
var ec = Input.GetProperty("ec").GetUInt32();
var strings = GameInfo.GetStrings("zh-Hans");
var wanted = Input.GetProperty("ball").GetString();
var ball = string.IsNullOrEmpty(wanted) ? 0 : Array.IndexOf(strings.balllist, wanted);
for (var i = 0; i < data.Length / size; i++)
{
    var pk = new PK9(data[(i * size)..((i + 1) * size)]);
    if (pk.Species == 0 || !pk.ChecksumValid || pk.EncryptionConstant != ec) continue;
    var before = strings.balllist[pk.Ball];
    var name = strings.specieslist[pk.Species];
    if (ball <= 0) return new { index = i, name, ball = before, data = "" };
    pk.Ball = (byte)ball;
    pk.RefreshChecksum();
    var buffer = new byte[size];
    pk.WriteEncryptedDataParty(buffer);
    return new { index = i, name, ball = before, data = Convert.ToHexString(buffer) };
}
return null;
"""
