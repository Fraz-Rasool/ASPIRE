# Simulation handoff v1

M5 submits a completed debate UUID to `POST /api/simulation/runs` with an `Idempotency-Key` header or calls `await service.submit(conn, request, key)` on a psycopg async connection with dict rows. Use a new key for changed inputs. Reusing a key with the same body returns the stored result. A changed body or unfinished parent returns 409, an unknown ID returns 404 and invalid request fields return 422. M9 does no model calls. Jobs finish within the request.

M10 reads `GET /api/simulation/runs/{simulation_run_id}`. Show the option, currency, period, conditional warnings and illustrative flag before the numbers. Only chart a complete outcome. For each case show count, probability as a fraction, inclusive lower and exclusive upper boundaries and within-case median and range. Empty cases have a null projection. The expected band means nonnegative but below target. Its median is not the overall expected value.

M12 can supply independent monthly loss events. Each needs a distinct ID, source, likelihood from 0 to 1, loss, currency, period and explicit fixture status. Set already_included for risks reflected in the base ranges. Never translate qualitative objections into a numeric loss. Current examples are fixtures.

M13 receives the full result including the original debate, disagreements, limited-evidence flags and gaps under prepared.context. A trial frequency is conditional on the chosen assumptions. It cannot stand in for evidence quality, M7 agreement or a confidence score. Keep any M7 restrictions on approval in force. For needs_inputs or unsupported, pass the reasons through without inventing projections.
