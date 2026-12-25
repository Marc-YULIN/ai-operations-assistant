using System.Text.Json;
using System.Text.Json.Nodes;
using ModelContextProtocol;
using Xunit;

public sealed class IncidentScopeTests
{
    private static string Load(string id) =>
        File.ReadAllText(Path.Combine(AppContext.BaseDirectory, "fixtures", id + ".json"));

    [Theory]
    [InlineData("4071")]
    [InlineData("8192")]
    [InlineData("1628")]
    [InlineData("5936")]
    public void OnlySelectedRecordIsReturned(string id)
    {
        var input = Load(id);
        var scope = new IncidentScope(input);
        var fixture = JsonNode.Parse(input)!;
        Assert.True(JsonNode.DeepEquals(fixture["event"], JsonNode.Parse(scope.ReadEvent(id))));
        Assert.True(JsonNode.DeepEquals(fixture["policy"], JsonNode.Parse(scope.ReadPolicy(id))));
        Assert.True(JsonNode.DeepEquals(fixture["snapshot"], JsonNode.Parse(scope.ReadSnapshot(id))));
    }

    [Theory]
    [InlineData("8192")]
    [InlineData("4071 ")]
    [InlineData("")]
    [InlineData("../assessment/labels.json")]
    public void UnrelatedIdsAreDenied(string id)
    {
        var scope = new IncidentScope(Load("4071"));
        Assert.Throws<McpException>(() => scope.ReadEvent(id));
        Assert.Throws<McpException>(() => scope.ReadPolicy(id));
        Assert.Throws<McpException>(() => scope.ReadSnapshot(id));
    }

    [Fact]
    public void UnexpectedAnswerInInputStopsStartup()
    {
        var input = JsonNode.Parse(Load("4071"))!;
        input["event"]!["expected"] = "close";
        Assert.Throws<JsonException>(() => new IncidentScope(input.ToJsonString()));
    }

    [Fact]
    public void AmbiguousEvidenceIsRejected()
    {
        var input = JsonNode.Parse(Load("4071"))!;
        input["event"]!["ref"] = input["policy"]!["ref"]!.GetValue<string>();
        Assert.Throws<JsonException>(() => new IncidentScope(input.ToJsonString()));
    }
}
