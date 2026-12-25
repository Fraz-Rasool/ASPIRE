# ASPIRE M9 Â· Simulation Engine

For a completed M7 debate, M9 evaluates one of eight monthly KPIs under explicit assumptions. It runs locally in Python and NumPy with no LLM, model credits or new retrieval. A simulated frequency describes the specified model. Measuring forecast accuracy would require comparable real outcomes.

## Start and inspect

Use the [Global RAG setup](../Aspire_Global_RAG/README.md) and the project Python 3.12 environment. For an existing installation, run these commands from the project root in PowerShell. Keep the database connection in the private environment file.

```powershell
$env:TEMP=$env:TMP="$PWD\_dev\scratch"
$env:PYTHONDONTWRITEBYTECODE='1'
$py='.\_dev\ragvenv\Scripts\python.exe'
& $py -m pip install --no-cache-dir -r .\Aspire_Global_RAG\requirements-lock.txt
& $py -m Aspire_Global_RAG.db
.\Aspire_Global_RAG\Start-RAG.ps1 -Action Run
```

Migration 004 adds agents.simulation_runs and agents.simulation_cases. It uses the existing agents schema. Keep the inspector on loopback for a trusted local user. The result contains private decision context. Never put its contents, IDs or links in public fixtures. Restart a previously running server after deploying this code.

1. Open a completed debate in the [evidence inspector](http://127.0.0.1:8001/), then choose **Open simulation inspector**. You can also paste a request into the [simulation inspector](http://127.0.0.1:8001/simulation).
2. Submit just the debate ID for a missing-input report. Use **Fill sales example** for a clearly labeled test. Replace the option and values with compatible inputs for a real decision. Check the source and illustrative flags on every amount.
3. Click **Run and save**. Bookmark the resulting URL. Review unresolved constraints, debate warnings and input sources before interpreting the medians.

## Request example

Replace the example UUID with a saved debate ID. This example uses illustrative monthly time savings. The target is a positive fixed amount in the same currency as the result.

```json
{
  "debate_run_id": "00000000-0000-0000-0000-000000000001",
  "option": "Test invoice automation in one shop for a month",
  "model": "adoption_savings",
  "currency": "PKR",
  "target": {"mode": 5000, "unit": "money", "currency": "PKR", "period": "month", "source": "Example target", "illustrative": true},
  "overrides": {
    "hours_saved": {"low": 3, "mode": 12, "high": 24, "unit": "hours", "period": "month", "source": "Example time study", "illustrative": true},
    "hourly_value": {"mode": 500, "unit": "money/hour", "currency": "PKR", "period": "month", "source": "Example rate", "illustrative": true},
    "monthly_cost": {"mode": 2000, "unit": "money", "currency": "PKR", "period": "month", "source": "Example fee", "illustrative": true}
  },
  "risks": [{"id": "downtime", "source": "Example outage", "likelihood": 0.1, "loss": 500, "period": "month", "currency": "PKR", "fixture": true, "already_included": false}],
  "trials": 1000,
  "seed": 42
}
```

## Input rules

- The saved debate points to the exact M6 and M4 runs. Keep the proposal, positions, gaps and limitations. Prefer a recovered M7 Finance packet. Preserve Finance calculations and historical M4 observations for review. Neither automatically replaces a monthly input.
- Explicit overrides take precedence. Otherwise use one compatible numeric M4 assumption with the label shown below. Ambiguous rows, free text, mixed periods or missing units require clarification. Only enter mode alone for a fixed input. Low, mode and high must be ordered for uncertainty.
- In sales_profit, use volume (Expected Sales Volume, units), price (Selling Price, money/unit), unit_cost (Cost per Unit, money/unit) and fixed_cost (Monthly Operating Costs, money). When all three saved sales rows use a product name such as bottle as their unit, provide sales_unit with that exact value. All overrides must use the standardized units on the same product basis. Keep variable costs out of fixed overhead.
- In adoption_savings, use hours_saved (Hours Saved, hours), hourly_value (Hourly Value, money/hour) and monthly_cost (Monthly Adoption Cost, money). Time saved is valued capacity and may differ from realized cash savings.
- All inputs refer to one month. Currency belongs only on money values. No automatic conversion. An override source is supplied by the caller and needs human verification.

## Calculation and limitations

The original two KPIs are volume Ã— (price âˆ’ unit cost) âˆ’ fixed cost and hours saved Ã— hourly value âˆ’ monthly cost. Trials draw independently from triangular distributions using a seed and a separate risk stream. Volume is a continuous estimate. Each independent loss is subtracted when its event occurs, unless already included. No risk scores are inferred from M7. Production capacity, maximum loss and minimum profit margin are checked for compatible monthly units. Unmeasurable constraints remain unverified. Constraints flag breaches without clipping results.

Below zero is pessimistic. From zero up to but excluding the target is expected. At or above target is optimistic. Counts partition the trials. Divide each count by the total to get its probability. Rounded percentages may differ slightly from 100%. A case with zero observations retains its boundaries. Sensitivity compares each uncertain input at its endpoints with all other inputs at their modes, before risk effects. Fixed inputs have no sensitivity range. Use 1 to 100,000 trials, default 1,000. Pin the environment, inputs and seed for a replay.

## CLI and checks

```powershell
& $py -m Aspire_Simulation.cli --debate <saved-debate-uuid>
& $py -m Aspire_Simulation.cli --file _dev/simulation/request.json --run
& $py -m Aspire_Simulation.cli --file _dev/simulation/request.json --save-key example-v1
.\Aspire_Global_RAG\Start-RAG.ps1 -Action Test
& $py -m Aspire_Simulation.evaluate --name review-01 --options _dev/simulation/options.json --save
```

Replace the UUID placeholder before running. The CLI preflight is read-only. The private panel requires the original M7 manifest in _dev/debate/evaluation and its saved runs. Each new output folder under _dev/simulation contains results.json and comparison.csv. Omit --options for the original pass only. The optional file maps case labels to request fields excluding debate_run_id. Omit --save to avoid database writes. Keep illustrative cases separate from measured outcomes. See [integration notes](HANDOFF.md) for API and downstream contracts.

## Version 1.1 and source selection

Use **Build a monthly scenario** to choose a model and enter only the values you know. The form prepares a new JSON request. Review it before saving. Blank numeric inputs allow automatic resolution. Start from the latest request JSON when editing a saved run so you retain its risks, source choices and seed. The [model catalog](http://127.0.0.1:8001/api/simulation/models) lists exact field labels, units and descriptions.

| Model | Monthly calculation | Target |
| --- | --- | --- |
| sales_profit | Volume × unit contribution less fixed costs | Profit in currency |
| adoption_savings | Hours saved × hourly value less fee | Savings in currency |
| market_entry | Smaller of demand and capacity × unit contribution less fixed and allocated entry costs | Profit in currency |
| pricing_change | New contribution less current contribution at a common unit cost | Increase in currency |
| marketing_roi | 100 × (attributed units × unit contribution − advertising spend) / spend | Percent |
| investment_return | 100 × (monthly inflow − monthly expenses) / initial investment | Percent |
| inventory | Receipts on fulfilled demand less all procurement, holding and fixed costs | Cash in currency |
| prevention_savings | (Baseline probability − residual probability) × incident loss / 100 less prevention cost | Savings in currency |

For percentage targets use unit % without a currency. Enter probabilities in the prevention model as percentages from 0 to 100. Risk event likelihoods outside that model remain fractions between 0 and 1. Prevention estimates the change in expected loss. It cannot decide regulatory compliance or predict an actual incident. Investment return does not predict the probability of obtaining funding.

1. M4 adds scoped series searches and up to two quantitative subqueries to each existing retrieval pass. The three-pass and time limits still apply. A saved debate always reuses its original evidence. Create a new upstream run to search again.
2. M6 computes role quantities from the packet. Monthly Tasks × Minutes Saved per Task / 60 yields hours saved. Monthly Leads × Conversion Rate × Units per Order / 100 yields attributed units if the leads belong to the campaign. Only supply these labels when that interpretation holds. Use the Custom Assumption option for new labels and specify the monthly period. See Aspire_Common/quantities.py.
3. M7 groups by metric, units, currency, period, geography and subject. Equal-priority conflicting values require review. Capacity checks preserve both demand and capacity. The role vote and confidence policy are unchanged.
4. M9 prefers explicit overrides and compatible assumptions. For a market proxy, inspect prepared.context.candidates and set input_refs to a mapping from the driver key to the returned ID. A quote requires the sales unit, geography and currency to match. Verify product identity and date manually. A matched same-package wholesale and retail pair can use the same ID for price and unit_cost. This assumes no extra variable costs. Other market references cannot supply that pair. Review the source and choose it explicitly before using it.
5. Traceable calculations by participating agents can fill remaining gaps. A fixed selling price and an explicitly chosen benchmark_id can estimate a missing unit cost from a same-geography sector gross margin. Use the benchmark only when its date, sector and cost basis fit. Historical snapshots, broad sectors and SME differences limit comparability. Inspect prepared.conditional before using results. No estimate overrides an existing business cost.
6. With incomplete inputs, inspect prepared.diagnostics and prepared.context.checks. A break-even check uses mode values. A quoted price spread is a market comparison. Neither implies that M9 measured profit or that a target was reached.

Replaying saved data tests the new resolver with old evidence. Keep alternative actions, selected proxies and illustrative trials separate from the unchanged baseline when reporting performance. The model cannot supply private costs or goals from general industry articles.
