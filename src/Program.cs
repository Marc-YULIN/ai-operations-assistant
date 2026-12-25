using System.Text.Json;
using System.Text.Json.Serialization;
using ModelContextProtocol;
using ModelContextProtocol.Server;

var source = Environment.GetEnvironmentVariable("INCIDENT_CASE")
    ?? throw new InvalidOperationException("A single synthetic incident is required.");
var scope = new IncidentScope(source);
var options = new McpServerOptions
{
    ServerInfo = new() { Name = "incident-reader", Version = "0.1.0" },
    ToolCollection = [
        Tool("read_event", "Read the scoped submission, key and saved response.", scope.ReadEvent),
        Tool("read_snapshot", "Read the scoped remote observation and its capture time.", scope.ReadSnapshot),
        Tool("read_policy", "Read the scoped policy version and retry budget.", scope.ReadPolicy)
    ]
};
await using var server = McpServer.Create(new StdioServerTransport(options), options);
await server.RunAsync();

static McpServerTool Tool(string name, string description, Func<string, string> read) =>
    McpServerTool.Create(read, new()
    {
        Name = name, Description = description, ReadOnly = true, Destructive = false,
        Idempotent = true, OpenWorld = false
    });

public sealed class IncidentScope
{
    private static readonly JsonSerializerOptions Json = new(JsonSerializerDefaults.Web)
    {
        PropertyNameCaseInsensitive = false,
        UnmappedMemberHandling = JsonUnmappedMemberHandling.Disallow,
        RespectRequiredConstructorParameters = true,
        RespectNullableAnnotations = true
    };
    private readonly Incident incident;

    public IncidentScope(string input)
    {
        incident = JsonSerializer.Deserialize<Incident>(input, Json) ?? throw new JsonException();
        if (string.IsNullOrWhiteSpace(incident.Id) ||
            new[] { incident.Event.Ref, incident.Snapshot.Ref, incident.Policy.Ref }.Distinct().Count() != 3)
            throw new JsonException("Invalid scope or ambiguous evidence.");
    }

    public string ReadEvent(string eventId) => Read(eventId, incident.Event);
    public string ReadSnapshot(string eventId) => Read(eventId, incident.Snapshot);
    public string ReadPolicy(string eventId) => Read(eventId, incident.Policy);

    private string Read<T>(string eventId, T data)
    {
        if (!string.Equals(eventId, incident.Id, StringComparison.Ordinal))
            throw new McpException("Incident outside the active scope.");
        return JsonSerializer.Serialize(data, Json);
    }

    private sealed record Incident(string Id, string Alert, Submission Event, Observation Snapshot, Policy Policy);
    private sealed record Submission(string Ref, string Key, string Payload, string SentAt,
        string Delivery, Receipt? Saved, string PolicyVersion);
    private sealed record Receipt(string Key, string Payload, string Outcome);
    private sealed record Observation(string Ref, string Key, string Payload, string CapturedAt,
        string Status, bool Authoritative, bool Terminal);
    private sealed record Policy(string Ref, string Version, bool Active, int RetriesRemaining,
        int BackoffSeconds, bool SameKeyOnly, string Rule);
}
