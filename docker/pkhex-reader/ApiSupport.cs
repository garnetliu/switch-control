using System.Text.Json;
using PKHeX.Core;

// 4 个固定接口共用的：读请求、回 400、十六进制、名字表。

/// <summary>请求不对。Code 是原因的代号，Message 是给人看的一句话。</summary>
public sealed class ApiException(string code, string message) : Exception(message)
{
    public string Code { get; } = code;
}

public static class ApiEndpoint
{
    /// <summary>读 JSON 请求体交给 handle；请求不对（ApiException）回 400。</summary>
    public static async Task<IResult> HandleAsync<TRequest>(HttpRequest request, Func<TRequest, object> handle)
        where TRequest : class
    {
        try
        {
            var body = await JsonSerializer.DeserializeAsync<TRequest>(request.Body, ApiJson.Options)
                ?? throw new ApiException("invalid_json", "请求体不能是 null");
            return Results.Json(handle(body), ApiJson.Options);
        }
        catch (JsonException ex)
        {
            return BadRequest(new ApiException("invalid_json", $"请求体不是合法的 JSON，或字段类型、范围不对：{ex.Message}"));
        }
        catch (ApiException ex)
        {
            return BadRequest(ex);
        }
    }

    private static IResult BadRequest(ApiException ex) =>
        Results.Json(new ErrorBody(ex.Code, ex.Message), ApiJson.Options, statusCode: 400);
}

public static class Require
{
    public static string Field(string? value, string name) =>
        value ?? throw new ApiException("missing_field", $"缺少字段 {name}");

    public static string Format(string? value)
    {
        var format = Field(value, "format");
        return format is "pk8" or "pk9"
            ? format
            : throw new ApiException("unknown_format", $"format 只能是 pk8 或 pk9，收到「{format}」");
    }

    public static byte[] Hex(string? value, string name)
    {
        try
        {
            return Convert.FromHexString(Field(value, name));
        }
        catch (FormatException)
        {
            throw new ApiException("invalid_hex", $"字段 {name} 不是合法的十六进制字符串（要偶数个字符，只能有 0-9、A-F）");
        }
    }
}

/// <summary>简体中文的名字表。</summary>
public static class Names
{
    public static readonly GameStrings Strings = GameInfo.GetStrings("zh-Hans");

    /// <summary>编号超出表范围给空字符串：内存正在改的时候会读到乱的编号。</summary>
    public static string At(IReadOnlyList<string> list, int index) =>
        index >= 0 && index < list.Count ? list[index] : "";
}
