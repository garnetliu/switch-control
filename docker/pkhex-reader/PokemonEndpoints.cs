using PKHeX.Core;

public static class PokemonEndpoints
{
    // PK8 和 PK9 的队伍格式都是 0x158 字节
    private const int PartySize = 0x158;

    public static void MapPokemonEndpoints(this IEndpointRouteBuilder app)
    {
        app.MapPost("/api/v1/pokemon/parse", (HttpRequest request) =>
            ApiEndpoint.HandleAsync<ParseRequest>(request, Parse));
        app.MapPost("/api/v1/pokemon/set_ball", (HttpRequest request) =>
            ApiEndpoint.HandleAsync<SetBallRequest>(request, SetBall));
    }

    private static ParseResponse Parse(ParseRequest request)
    {
        var format = Require.Format(request.Format);
        var records = request.Records ?? throw new ApiException("missing_field", "缺少字段 records");
        var pokemon = records
            .Select((record, index) => Describe(CreatePokemon(format, Require.Hex(record, $"records[{index}]"), $"records[{index}]")))
            .ToList();
        return new ParseResponse(pokemon);
    }

    private static DataResponse SetBall(SetBallRequest request)
    {
        var format = Require.Format(request.Format);
        var data = Require.Hex(request.Data, "data");
        var pk = CreatePokemon(format, data, "data");
        var ballName = Require.Field(request.Ball, "ball");
        var ball = Array.IndexOf(Names.Strings.balllist, ballName);
        if (ball <= 0)
            throw new ApiException("unknown_ball", $"没有叫「{ballName}」的球，要写简体中文球名");
        pk.Ball = (byte)ball;
        pk.RefreshChecksum();
        var buffer = new byte[data.Length];
        pk.WriteEncryptedDataParty(buffer);
        return new DataResponse(Convert.ToHexString(buffer));
    }

    private static PKM CreatePokemon(string format, byte[] data, string field)
    {
        if (data.Length != PartySize)
            throw new ApiException("invalid_length", $"{field} 要 {PartySize} 字节（队伍格式），收到 {data.Length} 字节");
        return format == "pk8" ? new PK8(data) : new PK9(data);
    }

    private static PokemonInfo Describe(PKM pk)
    {
        var strings = Names.Strings;
        var ribbons = OwnedRibbons(pk);
        var affixed = pk is IRibbonSetAffixed { AffixedRibbon: >= 0 } a ? (RibbonIndex)a.AffixedRibbon : (RibbonIndex?)null;
        return new PokemonInfo(
            Species: pk.Species,
            Form: pk.Form,
            Name: Names.At(strings.specieslist, pk.Species),
            Shiny: pk.IsShiny,
            Ec: pk.EncryptionConstant,
            Level: pk.CurrentLevel,
            Gender: pk.Gender,
            Nature: Names.At(strings.natures, (int)pk.Nature),
            NatureId: (int)pk.Nature,
            AbilityNumber: pk.AbilityNumber,
            AbilityName: Names.At(strings.abilitylist, pk.Ability),
            Item: pk.HeldItem,
            ItemName: Names.At(strings.itemlist, pk.HeldItem),
            Ball: Names.At(strings.balllist, pk.Ball),
            Moves: [pk.Move1, pk.Move2, pk.Move3, pk.Move4],
            Pp: [pk.Move1_PP, pk.Move2_PP, pk.Move3_PP, pk.Move4_PP],
            Hp: pk.Stat_HPCurrent,
            MaxHp: pk.Stat_HPMax,
            Ivs: [pk.IV_HP, pk.IV_ATK, pk.IV_DEF, pk.IV_SPA, pk.IV_SPD, pk.IV_SPE],
            Evs: [pk.EV_HP, pk.EV_ATK, pk.EV_DEF, pk.EV_SPA, pk.EV_SPD, pk.EV_SPE],
            Ribbons: string.Join("、", ribbons.Values),
            AffixedRibbon: affixed is { } index && ribbons.TryGetValue(index, out var name) ? name : "",
            Scale: pk is PK9 pk9 ? pk9.Scale : null,
            ChecksumValid: pk.ChecksumValid);
    }

    // 有的全部证章和奖章，按编号从小到大；和游戏里一样不分证章、奖章。
    // 大部分是一个 bool 属性 Ribbon<名字>，回忆奖章是次数 RibbonCount<名字>，大于 0 才算有
    private static SortedDictionary<RibbonIndex, string> OwnedRibbons(PKM pk)
    {
        var owned = new SortedDictionary<RibbonIndex, string>();
        foreach (var index in Enum.GetValues<RibbonIndex>())
        {
            var property = pk.GetType().GetProperty($"Ribbon{index}");
            var has = property?.GetValue(pk) switch
            {
                bool flag => flag,
                byte count => count > 0,
                _ => false,
            };
            if (has)
                owned[index] = Names.Strings.Ribbons.GetName(property!.Name);
        }
        return owned;
    }
}
