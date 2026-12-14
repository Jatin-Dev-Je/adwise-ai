# AI analyst

```mermaid
flowchart LR
  Q[Question and scoped previous run] --> Context[Workspace authorization and as-of report selection]
  Context --> Gate{Provider configured and consented}
  Gate -->|Disabled or unavailable| Local[Deterministic investigation]
  Gate -->|Enabled| Route[Strict structured next step]
  Route --> Validate[Validate tool arguments and scope]
  Validate --> Tools[Deterministic evidence tools]
  Tools -->|Result IDs and findings| Route
  Validate -->|Bounded validation feedback| Route
  Tools --> Finish[Verify selected result IDs]
  Local --> Tools
  Finish --> Render[Deterministic answer and trace]
```

The provider chooses the next read-only tool or verified result IDs for the
final answer. It returns no free-form numerical claims. The server checks
campaign and evidence IDs, periods, financial amounts, and tool limits.
The renderer receives only scoped result objects. The offline route uses those
same tools and is labelled separately.

A turn allows up to five tools, six generation attempts and a bounded time
window. Invalid or repeated steps receive short validation feedback. A missing
provider, insufficient consent, unavailable budget, or failed turn falls
back to offline analysis with a visible reason. Prior context is scoped to the
same workspace and report version. Changes to that version require a fresh
investigation. Tool traces and model usage are stored. Private model reasoning
text is never requested or retained.

The cache includes workspace, provider, model, prompt version, input and
evidence packet. It stores accepted structured steps only. HTTP status and
unmetered attempts are recorded separately. For OpenAI, a transaction reserves
a conservative amount from the workspace budget before every generation.
Reported input and output tokens reconcile known costs using server-side
configured rates. An uncertain call keeps its reservation. Currency estimates
are not a replacement for the provider invoice. Plan availability, rates and
actual connectivity must be checked before real use.

## Enable an external model deliberately

The application runs offline by default. **Use a synthetic workspace for the
first live verification.** These commands configure a future connection.
No live provider request was used to validate this release.

In a PowerShell terminal running the server, set the values for a provider
model you can access and its current input/output rates. Keep the key in the
backend process environment.

```powershell
$env:ADWISE_ENABLE_OPENAI = '1'
$env:ADWISE_OPENAI_MODEL = '<available structured-output model>'
$env:ADWISE_OPENAI_INPUT_USD_PER_1M = '<verified numeric input rate>'
$env:ADWISE_OPENAI_OUTPUT_USD_PER_1M = '<verified numeric output rate>'
$AdwiseSecret = Read-Host 'OpenAI API key' -AsSecureString
$env:OPENAI_API_KEY = [System.Net.NetworkCredential]::new('', $AdwiseSecret).Password
# From the repository root
.\scripts\start.ps1
```

Restart an already running Adwise server before enabling. In **AI settings**,
choose OpenAI, set a positive cumulative limit and explicitly enable
data-processing consent for the chosen workspace. Configuration status means
the settings are present. A recorded response indicates an actual request
completed. The app does not probe a provider when opening the settings screen.

For Ollama, install and run a local server with a compatible model already
available. Set `ADWISE_OLLAMA_MODEL` and optionally
`ADWISE_OLLAMA_URL=http://127.0.0.1:11434` before running the starter. Select
Ollama in AI settings. Only a loopback endpoint is accepted. The required
HTTP request shapes were checked against the official documentation and mocked
locally.

[Responses API](https://developers.openai.com/api/reference/cli/resources/responses/methods/create) ·
[OpenAI structured outputs](https://developers.openai.com/api/docs/guides/structured-outputs?api-mode=responses) ·
[Ollama structured outputs](https://docs.ollama.com/capabilities/structured-outputs)
