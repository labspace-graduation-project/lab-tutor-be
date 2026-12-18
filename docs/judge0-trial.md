# Managed Judge0 CE trial sizing

February planning uses 5?15 adult pilot participants and a separate synthetic workload of 1,800 A/B/C sessions and up to 9,000 scored submissions. Prior estimates with 10?20 students describe the earlier plan. Rehearse current workload and provider limits on development cases before using held-out data. See [the protocol](evaluation-plan.md).

Research snapshot 2026-12-14 · GRA-5 and GRA-48 · **No supplier selected or approved.** These are public offers, not measured service guarantees. Recheck checkout prices, taxes and terms before approval.

## Estimate before purchase

The current worker calls the judge once per case. Count executions separately from HTTP polling, validation jobs and model requests. The assumptions below are planning scenarios, not measured student behavior. Count the same student once across both languages.

| Scenario per student across two skills | Calculation | Executions for 10–20 adults | With 25% headroom |
| --- | --- | --- | --- |
| Two labs and two delayed reviews | 4 problems × (3 Runs × 2 visible + 2 Submits × 8 total cases) | 880–1,760 | 1,100–2,200 |
| Busy week with test-out, guided work or retries | 10 problems × (5 Runs × 2 visible + 3 Submits × 20 total cases) | 7,000–14,000 | 8,750–17,500 |

At 20 adults over seven days these scenarios average 315 and 2,500 executions/day rounded up with headroom. A single simultaneous full submission per participant can queue 400 case executions, even if the API worker serializes them. Budget for peak days. Add content validation separately as the sum of cases × reference and deliberately wrong program runs per problem. Recalculate from the actual pilot calendar, content and retry observations. Confirm how POSTs, batches, failed submissions, polling and bandwidth are billed.

## Shortlist

| Offer and public pricing | Capacity and languages | Latency, concurrency, isolation and privacy |
| --- | --- | --- |
| [Judge0 CE on RapidAPI](https://rapidapi.com/judge0-official/api/judge0-ce/pricing) · Basic USD 0.0017/use, Pro USD 44.99/month for 2,000/day, Ultra USD 89.99 for 5,000/day, Mega USD 169.99 for 10,000/day. Listed excess USD 0.0017/use. | Basic would cost USD 1.87–3.74 or USD 14.88–29.75 at one billed use per execution, before fees. [CE API](https://ce.judge0.com/docs) documents C/C++, sandboxing and configurable limits. | No verified latency or reserved concurrency for this trial. Verify actual CE settings and isolation, gateway and operator retention, deletion and processing locations. |
| [Judge0 direct pricing page](https://judge0.com/) · advertised EUR 27/54/107 monthly for 2,000/5,000/10,000 daily and EUR 0.001 extra. | Sign-up points to RapidAPI. Treat as a conflicting quote for the same supplier until confirmed. Check CE edition, C17/C++17 and real limits. | Same unresolved checks as above. No independent capacity assumed. |
| [DINAO managed Judge0 CE in France](https://dinao.com/en/conteneur/judge0-ce) · from EUR 31.70/month excluding VAT. | 2 vCPU, 4 GB RAM, 20 GB storage. C/C++ listed. No fixed daily execution quota established. Worker parallelism depends on configuration. | Isolated sandbox advertised. Measure queue time from staging. Confirm maintenance of CE itself, worker count, access, logs, backups and deletion. French hosting alone does not establish retention policy. |

## Approval evidence still required

1. Keep an interchangeable backend judge interface. Configure endpoint, credentials, language IDs and limits server-side. Never send expected outputs, identity or unrelated data. Public CE stays restricted to synthetic and team demos.
2. Run synthetic C17 and C++17 live checks against each viable plan. Compare end-to-end median and p95 wait and completion time at 1, 10 and 20 simultaneous students, queue capacity, throttling, failures, timeout handling and recovery. Record region, worker count and daily peak. No benchmark has been run for this comparison.
3. Obtain written evidence for sandbox resource limits, network and filesystem isolation, patch ownership, availability, incident support, subprocessors, source and private-input retention, logs, backups and deletion. Record use or reject in GRA-48.
4. Present measured capacity, privacy findings and total trial cost to the owner. Approval precedes selection, procurement and student traffic. No public fallback.
