# ASPIRE M9 · Simulation Engine

For a completed M7 debate, M9 estimates monthly profit or adoption savings under explicit assumptions. It runs locally in Python and NumPy with no LLM, model credits or new retrieval. A simulated frequency describes the specified model. Measuring forecast accuracy would require comparable real outcomes.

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

The two KPIs are volume × (price − unit cost) − fixed cost and hours saved × hourly value − monthly cost. Trials draw independently from triangular distributions using a seed and a separate risk stream. Volume is a continuous estimate. Each independent loss is subtracted when its event occurs, unless already included. No risk scores are inferred from M7. Production capacity, maximum loss and minimum profit margin are checked for compatible monthly units. Unmeasurable constraints remain unverified. Constraints flag breaches without clipping results.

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
