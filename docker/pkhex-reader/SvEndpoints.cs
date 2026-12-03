using PKHeX.Core;

public static class SvEndpoints
{
    public static void MapSvEndpoints(this IEndpointRouteBuilder app)
    {
        app.MapPost("/api/v1/sv/species", (HttpRequest request) =>
            ApiEndpoint.HandleAsync<SpeciesRequest>(request, Species));
    }

    private static SpeciesResponse Species(SpeciesRequest request)
    {
        if ((request.Name is null) == (request.Internal is null))
            throw new ApiException("invalid_query", "name 和 internal 要正好写一个");
        return new SpeciesResponse(request.Name is not null
            ? FromName(request.Name)
            : FromInternal(request.Internal!.Value));
    }

    private static SpeciesInfo? FromName(string name)
    {
        var national = Array.IndexOf(Names.Strings.specieslist, name);
        if (national <= 0)
            return null;
        return new SpeciesInfo(name, national, SpeciesConverter.GetInternal9((ushort)national));
    }

    private static SpeciesInfo? FromInternal(int internalId)
    {
        if (internalId <= 0 || internalId > ushort.MaxValue)
            return null;
        var national = SpeciesConverter.GetNational9((ushort)internalId);
        if (national <= 0 || national >= Names.Strings.specieslist.Length)
            return null;
        return new SpeciesInfo(Names.Strings.specieslist[national], national, internalId);
    }
}
