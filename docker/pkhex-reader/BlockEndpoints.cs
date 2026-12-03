using PKHeX.Core;

public static class BlockEndpoints
{
    public static void MapBlockEndpoints(this IEndpointRouteBuilder app)
    {
        app.MapPost("/api/v1/block/crypt", (HttpRequest request) =>
            ApiEndpoint.HandleAsync<CryptRequest>(request, Crypt));
    }

    // 加密和解密是同一个操作：和 SCXorShift32（种子是 key）产生的字节逐个异或
    private static DataResponse Crypt(CryptRequest request)
    {
        var key = request.Key ?? throw new ApiException("missing_field", "缺少字段 key");
        var data = Require.Hex(request.Data, "data");
        var rng = new SCXorShift32(key);
        for (var i = 0; i < data.Length; i++)
            data[i] = (byte)(data[i] ^ rng.Next());
        return new DataResponse(Convert.ToHexString(data));
    }
}
