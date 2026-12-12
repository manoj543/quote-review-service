# Supplier Quote Review

A FastAPI service for comparing two to four supplier quotes for the same item. A buyer enters comparable INR prices, freight, delivery days and free-text commercial terms. The service returns calculated totals, the lowest-cost suppliers that meet the deadline, a terms review for each supplier and a short buyer brief.

## Try the included scenario

The buyer needs 20 USB-C docking stations within 10 days. The included Swagger example produces the following calculated results.

| Supplier | Unit price | Freight | Total INR | Delivery | Meets deadline |
| --- | ---: | ---: | ---: | ---: | --- |
| Deccan IT | 3,100 | 500 | 62,500 | 7 days | Yes |
| Metro Supply | 2,950 | 300 | 59,300 | 14 days | No |

Deccan IT is the lowest-priced on-time offer. Its advance-payment requirement and buyer-paid return freight are worth discussing. Change the deadline to 14 days and Metro Supply becomes the lowest-priced on-time offer. The model writes fresh reviews on each run.

## How a request runs

1. **LangGraph** runs three nodes in order. The score node calculates quantity × unit price + freight with Decimal, lists on-time offers first, and preserves all ties for the lowest on-time total. If all offers are late, the list of qualifying suppliers is empty.
2. **LangChain agents** review suppliers individually. Each reviewer calls a request-scoped tool that can read only that supplier’s terms. Reviews run sequentially to limit bursts of Groq calls. A missing source-tool call fails the review.
3. **Deep Agents** produces the buyer brief using the score and completed reviews. It can plan follow-ups and call inspect_quote to revisit an original offer. Planning and optional tool calls depend on the model. Neither agent changes the calculated ranking.

Inputs assume a common tax basis and firm unit and freight prices. Enter discounts or mandatory fees in comparable prices before submitting. Terms are advisory and may identify conditions requiring clarification. There is no database or purchase-order action. Quote details are sent to Groq.

## Deploy with GitHub Actions and Render

1. Extract the ZIP. Push the **contents of the quote-review folder** to a GitHub repository on branch main. Include the hidden .github directory. The initial push can finish tests and fail deployment until the values below are configured.
2. In Render choose **New → Blueprint**, connect that GitHub repository and apply render.yaml. Supply your Groq key when prompted. The Blueprint creates a native Python web service, generates SERVICE_API_KEY and sets its health check. It disables automatic Git deploys so the workflow controls subsequent releases.
3. Open the Render service. Copy its public https URL. Under **Settings → Deploy Hook**, copy the entire secret hook URL, including its query string.
4. In GitHub open **Settings → Secrets and variables → Actions**. Under **Secrets**, create RENDER_DEPLOY_HOOK_URL. Under **Variables**, create RENDER_SERVICE_URL with the public base URL, without /docs.
5. Open **Actions → Test and deploy → Run workflow**, choose main, or push another commit. Pull requests run tests. A successful main run requests deployment of the tested SHA and polls /healthz until its revision matches. The public health endpoint checks the web process only.
6. In Render **Environment**, reveal SERVICE_API_KEY. Open the service’s **/docs**, click **Authorize**, enter that service key, then execute **POST /comparisons** with the prefilled example. This call exercises Groq.

| Value | Where to set it | Purpose |
| --- | --- | --- |
| GROQ_API_KEY | Render environment | Authenticates the backend to Groq |
| GROQ_MODEL | Render environment | Tool-capable model ID enabled in your Groq project |
| SERVICE_API_KEY | Render environment | Client credential for X-Service-Key |
| RENDER_DEPLOY_HOOK_URL | GitHub Actions secret | Requests a Render deploy |
| RENDER_SERVICE_URL | GitHub Actions variable | Base URL for revision verification |

## Local run on Windows PowerShell

Use Python 3.12. From the extracted repository root:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python -m pip install -r requirements-dev.txt
.\.venv\Scripts\python -m pytest -q
$env:GROQ_API_KEY = Read-Host 'Groq API key' -MaskInput
$env:GROQ_MODEL = 'llama-3.3-70b-versatile'
$env:SERVICE_API_KEY = 'local-demo-key'
.\.venv\Scripts\python -m uvicorn app.main:app --port 8000
```

-MaskInput requires PowerShell 7.1+. On Windows PowerShell 5.1 use Read-Host without that switch in a private terminal. Visit http://localhost:8000/docs. On macOS or Linux use python3.12 -m venv .venv, activate with source .venv/bin/activate, export the three environment variables and run python -m uvicorn app.main:app.

## Groq troubleshooting

If a model is unavailable, run this in PowerShell with the same Groq project key as the service:

```powershell
(Invoke-RestMethod 'https://api.groq.com/openai/v1/models' -Headers @{
  Authorization = "Bearer $env:GROQ_API_KEY"
}).data.id
```

Choose a listed ID that supports local tool calls, update GROQ_MODEL in Render, save and redeploy. If you change the Blueprint's model setting, keep render.yaml in sync. A healthy /healthz plus a failing /comparisons means the web process is running. Read the API error for credential, model, tool-response, timeout or quota details. For HTTP 429 wait for your Groq rate window to reset. If GitHub times out verifying a deploy, compare the SHA in Render Events with the workflow commit and check RENDER_SERVICE_URL.

Model availability and limits vary by Groq project. Tests exercise the actual framework graph, agents and source tools with a simulated Groq HTTP transport. Running tests requires no provider credentials.

[Groq tool-capable models](https://console.groq.com/docs/tool-use/overview) · [Render deploy hooks](https://render.com/docs/deploy-hooks) · [Deep Agents](https://docs.langchain.com/oss/python/deepagents/overview)
