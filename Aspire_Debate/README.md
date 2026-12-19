# ASPIRE M7 · Agent debate, consensus and context fusion

M7 compares decisions on a single saved business proposal. It keeps each M6 decision intact and creates a new PostgreSQL run with the disagreement history, final positions and SRS v2 Algorithm 2 scores. The user starts a debate explicitly. Opening a saved debate only reads its records.

## Try a debate locally

1. Follow the [Global RAG setup](../Aspire_Global_RAG/README.md) and [four-agent setup](../Aspire_Agents/README.md). The local API, M6 and M7 use the same Python 3.12 environment and locked dependencies. The ingestion reader has its own environment. Ensure that the application role owns the `agents` schema and back up the database before upgrading.
2. Configure the following settings in the private `_dev/rag.env`. Leave credentials out of the repository.

```dotenv
DEBATE_MAX_ROUNDS=2
DEBATE_LLM_MODE=free
```

3. From the project root, use PowerShell to start the service.

```powershell
& .\Aspire_Global_RAG\Start-RAG.ps1 -Action Run
```

The API runs Alembic at startup. Revision 003 adds `agents.debate_runs`, `agents.debate_events` and a queue index after revision 002. It leaves saved RAG and M6 records, ingestion SQLite and the frozen snapshot intact. If the old service is already running, finish its queue and restart it to load new code and settings. The launcher reuses an existing listener.

4. Open the [local inspector](http://127.0.0.1:8001/). Load an example, start retrieval, run four agents and choose **Start debate**. A saved analysis link skips retrieval and M6. Use sample scenarios suitable for your selected provider. Selected scenario fields, objections, positions and cited snippets go to the model.
5. Open **Debate timeline**. Compare the original and final positions, expand a role's source, and read outstanding constraints. Use **Open saved debate** to revisit it. Each fresh click on **Start debate** creates a new run.

## System boundaries

```mermaid
flowchart TD
  R[Global RAG · saved scenario and evidence] --> A[M6 · four independent role results]
  A --> P[FastAPI · explicit start with agent run ID]
  P --> V[Validate proposal, roles and cited IDs]
  V --> C[Python pair checks and semantic check]
  C --> D{Verified agreement or round cap?}
  D -->|No| S[Freeze this round's positions]
  S --> CEO[CEO]
  S --> F[Finance]
  S --> M[Marketing]
  S --> T[Product]
  CEO & F & M & T --> J[Validate replies and preserve prior positions on failure]
  J --> C
  D -->|Yes| W[Weighted stance and population agreement]
  W --> O[Context, constraints, dissent, gaps and references]
  O --> I[Inspector and downstream consumers]
  G[Shared LiteLLM gateway and usage ledger] -.-> C
  G -.-> S
  V & C & J & O -.-> DB[(PostgreSQL run and round history)]
```

| Component | Responsibility |
| --- | --- |
| `api.py`, `adapter.py`, `contracts.py` | Resolve one finished M6 parent. Validate roles, the saved scenario, constraints and cited evidence, observation, benchmark and calculation IDs. Exclude unusable roles. Require at least two valid decisions. |
| `configuration.py`, `provider.py` | Capture the role weights, round cap, mode and version. Enforce the parent model pin. Attribute calls to the original RAG run with a unique M7 operation ID. |
| `graph.py`, `debate.py`, `prompts.py` | Use LangGraph to check, revise and repeat. LangChain formats the model messages. Every role in a round sees the same pre-round positions. Revisions run concurrently. |
| `contradictions.py`, `constraints.py` | Check each pair for stance differences and incompatible constraint assessments. Add model-identified reasoning conflicts with participating roles and original statements. Preserve the constraint text from M6. |
| `consensus.py`, `fusion.py` | Calculate the two scores in Python, retain supporting and opposing arguments, and flag unresolved feasibility checks. |
| `store.py`, `worker.py` | Claim jobs using row locks, renew a 60-second lease every 15 seconds, and resume from saved checks and replies. Three owned processing attempts are allowed. |
| `evaluate.py`, `tests/` | Compare saved initial positions with final positions and test recovery, routing, validation and arithmetic. |

### Interpreting a result

Round zero compares the M6 positions. The cap accepts **1, 2 or 3**. An empty verified conflict list can end the run before a rebuttal. Otherwise the roles involved in open issues respond, followed by another check, including after the last round. A failed semantic check or retained reply prevents a verified stop in v2. A round-limit result may still contain useful shared conclusions. If the gateway exhausts a pinned route during a check, the graph stops with `model_unavailable`. Inspect the last valid positions and repeat with a fresh key when the provider is available. A completed record with this stop reason has no verified consensus.

The role weights below and the five-value scale are project choices. Algorithm 2 defines the formulas. Its standard deviation is implemented as the population standard deviation of the participating roles.

| Role | CEO | Finance | Marketing | Product |
| --- | ---: | ---: | ---: | ---: |
| Weight | 0.30 | 0.30 | 0.20 | 0.20 |

| Stance | Reject | Defer | Investigate | Pilot | Proceed |
| --- | ---: | ---: | ---: | ---: | ---: |
| Score | −1 | −0.5 | 0 | 0.5 | 1 |

- Weighted stance is `sum(weight × score) / sum(weight)`. Missing roles have no vote. The effective weights of participating roles sum to one.
- Agreement is `1 − pstdev(scores)`. It measures how similar the stances are. Four votes to reject yield stance −1 and agreement 100%. Four votes to investigate yield stance 0 and agreement 100%. Neither result proves that the underlying facts are correct.
- A CEO pilot, Finance deferral, Marketing pilot and Product pilot produce a weighted stance of +0.20 and agreement of about 56.7%. Read the disagreement before deciding.
- Older M6 recommendations without `decision.review` use conservative keyword mapping. Check the original wording for roles marked `legacy`. Prefer current structured reviews for evaluation.
- A role can revise its position using only its original cited records. The role-local S1, S2 and subsequent aliases resolve to its original reference order in v2. Unknown references, unsupported conflict IDs, monetary amounts and full-launch revisions under limited evidence are rejected. There is one repair attempt for malformed revisions. On failure the role's prior valid position remains visible as `carried`.
- Review `partial`, `carried`, `detection_error`, `constraints`, `conflicts`, `limited_evidence`, `confidence_cap` and `gaps` alongside both scores. Constraint assessment is a conservative text classification. A budget ceiling alone cannot establish affordability. Source-ID checks cannot establish that a citation supports the entire argument.

### Provider policy and recovery

`DEBATE_LLM_MODE` is independent of the data switch and agent mode. M7 never fetches new market data. Free mode calls only the shared free routes. Paid mode bypasses free routes and requires funded configuration. Fallback tries free routes first and can spend money through configured paid routes. Set `PAID_ROUTES` with up to two ordered objects containing `model`, `key_env` and a positive `max_usd`. Define each named credential privately and set `MONTHLY_USD` to a usable limit. Usage reservations and settlement use the shared PostgreSQL ledger.

A pinned parent restricts all calls to that model, including repairs. For formal evaluation use a matching frozen parent, model and mode throughout. Free-provider outages can cause incomplete verification. A separate budgeted live paid check is needed before relying on paid service.

Check the saved run policy when diagnosing a queued job. The worker only claims matching mode, evaluation setting and prompt version, with a matching pin required in evaluation. Finish queued jobs before changing versions. A worker restart resumes stored events and can repeat an interrupted external request whose reply was never recorded. For rollback drain the queue, restore the previous service and keep the additive tables for review.

### API and downstream handoff

```powershell
$base = "http://127.0.0.1:8001"
$parent = Read-Host "Completed agent_run_id"
$key = [guid]::NewGuid().ToString()
$job = Invoke-RestMethod "$base/api/debate/runs" -Method Post -ContentType 'application/json' -Headers @{'Idempotency-Key'=$key} -Body (@{agent_run_id=$parent} | ConvertTo-Json)
Invoke-RestMethod "$base$($job.url)"
```

POST returns 202 and `debate_run_id`. Retry with the same key and parent to recover the run. A key reused for an incompatible request returns 409. A missing parent returns 404, an unfinished one returns 409 and insufficient recoverable roles return 422. Poll `GET /api/debate/runs/{debate_run_id}` until complete or failed.

Downstream modules should keep `id`, `agent_run_id` and `rag_run_id` together. Use `initial` and `events` for the trace, `output.positions` and their role-specific M6 packets for source resolution, and `output.stance` and `output.agreement` for fusion. Keep the original scenario assumptions, outstanding constraints and dissent available. Do not convert agreement to an accuracy estimate or authorize business action automatically.

## Verification

```powershell
& .\Aspire_Global_RAG\Start-RAG.ps1 -Action Test
```

The test action uses the project environment and includes Global RAG, M6 and M7 tests. Use a test database for automated runs. The M7 API fixture rolls back its transaction. The paired replay below uses the running service and makes real free calls on submission.

Create a new private directory per batch with `inputs.json` containing a JSON array. Each object has a unique `case` identifier, `group` of `pilot` or `holdout`, saved `rag` and `agent` UUIDs, and `pin` matching the M6 policy. Choose eligible M6 runs before submission. Keep substitutions documented, including missing roles.

```powershell
$py = ".\_dev\ragvenv\Scripts\python.exe"
$dir = "_dev/debate/my-review"
& $py -m Aspire_Debate.evaluate submit --directory $dir --batch my-review
& $py -m Aspire_Debate.evaluate report --directory $dir
```

Repeat the report command until all cases reach a terminal state. It reads saved runs without submitting new jobs. The manifest ties each case to a debate. `comparison.csv` and `report.md` show completion, before/after agreement, errors and links. `review.csv` preserves manual annotations. Rate both initial and final recommendations on evidence support, feasibility, actionability and treatment of uncertainty. Report the sample size and all failed roles. Keep private manifests, reports, provider settings, playbooks and raw evidence under `_dev` outside Git.

## M7 v3 reliability and comparison

A normal submission attempts each missing or failed role once using the saved packet, or reconstructs the role packet from the same RAG record when missing. The retry respects the shared provider policy and parent pin. Incompatible free-only and paid-only modes skip recovery. A started attempt is recorded before contacting the model. An interrupted retry counts against the one-attempt limit. Inspect `recovery` and `recovered` on the debate record. A recovered role uses its debate-local packet for citation resolution. The original M6 run stays available for comparison. Fewer than two valid decisions after recovery produce `InsufficientRoles`.

The comparison prompt assesses claim meaning against excerpts, capped at 950 characters per cited record. The server checks role-specific references, verbatim quotations and numeric consistency for supported findings. A missing verdict or an invalid quotation becomes `unverified`. Read `claim_checks` in each check event. These labels are model assessments. Inspect the source before relying on them.

For conditional feasibility, use the following explicit assumption labels. Use a custom assumption for Investment cost, Marketing spend, Planned launch date and Expected break-even date. Monetary values need matching currencies, units and periods. Dates use ISO YYYY-MM-DD. Missing, ambiguous or incompatible data stays unverified.

| Constraint | Assumption |
| --- | --- |
| Maximum Investment Budget | Investment cost |
| Marketing Budget Limit | Marketing spend |
| Maximum Operating Expenses | Monthly Operating Costs with a monthly limit |
| Minimum Acceptable Profit Margin | Expected Profit Margin with % units |
| Launch Deadline | Planned launch date |
| Break-even Deadline | Expected break-even date |
| Production Capacity Limit | Production Capacity with matching units |

The graph groups disagreements by stance pair, constraint or reasoning issue. Roles outside active groups retain their vote with `source=unchanged` and consume no rebuttal call. `evidence_required` marks disagreements blocked by missing comparable inputs or by a lack of cited evidence and explicit gaps across participants. The inspector shows the affected roles and missing inputs.

### Comparing releases

Use a new private directory containing `baseline.json` in the manifest format above, including each baseline debate UUID. Use saved free-mode debates with a model pin and the original M6 run. Complete the baseline before upgrading. Repeat the same round cap or increase the server maximum to accommodate it.

```powershell
$dir = "_dev/debate/paired-review"
& $py -m Aspire_Debate.paired replay $dir --batch review-v3 --delay 60
& $py -m Aspire_Debate.paired report $dir
```

Replay uses `X-Evaluation-Model`, `round_cap` and `retry_missing=false` to hold the model, maximum rounds and eligible starting roles fixed. The API rejects conflicting pins and caps above the server setting. Run recovery comparisons separately by submitting the same partial M6 parent with recovery enabled under a fresh key.

The report checks the parent IDs, positions, model, weights and policy. `paired.csv` records completion, role turns, API attempts, end-to-end elapsed seconds including queue time, claim labels and constraints. An empty claim metric indicates a missing measurement. Model failures and retained replies exclude a pair from blind scoring. For eligible pairs, give reviewers `blind.json` and `ratings.csv`. Keep `answer-key.csv` private until ratings are complete. Score evidence support, constraint handling, actionability and uncertainty from 1 to 5. Compare the scores within each pair and report the eligible sample size.
