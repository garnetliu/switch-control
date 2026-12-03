using System.Text.Encodings.Web;
using System.Text.Json;

// 4 个固定接口的请求和响应。JSON 字段名用下划线小写（max_hp），只对这些接口生效，execute 的格式不变。

public static class ApiJson
{
    public static readonly JsonSerializerOptions Options = new()
    {
        PropertyNamingPolicy = JsonNamingPolicy.SnakeCaseLower,
        Encoder = JavaScriptEncoder.UnsafeRelaxedJsonEscaping,
    };
}

public sealed record ErrorBody(string Error, string Detail);

public sealed record ParseRequest(string? Format, List<string>? Records);

public sealed record ParseResponse(List<PokemonInfo> Pokemon);

public sealed record PokemonInfo(
    int Species,
    int Form,
    string Name,
    bool Shiny,
    uint Ec,
    int Level,
    int Gender,
    string Nature,
    int NatureId,
    int AbilityNumber,
    string AbilityName,
    int Item,
    string ItemName,
    string Ball,
    int[] Moves,
    int[] Pp,
    int Hp,
    int MaxHp,
    int[] Ivs,
    int[] Evs,
    string Ribbons,
    string AffixedRibbon,
    int? Scale,
    bool ChecksumValid);

public sealed record SetBallRequest(string? Format, string? Data, string? Ball);

public sealed record DataResponse(string Data);

public sealed record CryptRequest(uint? Key, string? Data);

public sealed record SpeciesRequest(string? Name, int? Internal);

public sealed record SpeciesResponse(SpeciesInfo? Species);

public sealed record SpeciesInfo(string Name, int National, int Internal);
