# Managed Judge0 CE trial sizing

**2026-12-28: the study does not need a paid provider.** The owner chose to run it on the team laptop with [our own Judge0](code-help-verification.md#private-judge-on-the-same-computer). The [checklist](#own-judge-on-the-study-laptop) below records what was verified there. The rest of this page is kept for hosting the site for more people.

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

## Own judge on the study laptop

Judge0 CE 1.13.1 from `scripts/local_judge.sh`, checked on 2026-12-27 and 2026-12-28 with synthetic programs. It covers one participant at a time on this laptop. It says nothing about a class or a public site.

| Requirement | Result |
| --- | --- |
| Compilers and language IDs | C is ID 50, GCC 9.2 with C17. C++ is ID 54, GCC 9.2 with C++17 |
| Correct, wrong, crashing, endless and invalid programs | Pass, `tests/test_live_judge0.py`, 14 of 14 |
| Limits and isolation | Memory, processes, network, the judge's own passwords and endless output are contained |
| Speed | 1.6 s for each case, 20 cases in 31 s |
| Endless loop | 6.1 s for each case, because the 5-second wall limit ends it. A study task may have 12 cases, about 74 s of the 90 allowed. **20 cases run out of time and show a judge error instead of a time limit**, so give regular labs at most 12 cases if they ever use this judge |
| Provider failure | Killing the judge during a case returned a judge failure after 3.6 s, not a wrong verdict |
| A part of the judge dies | Found and fixed: the script kept waiting unless every part died. Now it ends, removes all containers, and the start window reports it |
| Retention | Stopping it removes every submission. No program was found on disk after a normal stop, a hard kill or a crash |
| Price and quota | Free, no quota, nothing leaves the laptop |

Not verified: a worker restart while the judge is busy, more than one participant, and security updates. Judge0 1.13.1 runs privileged containers, so nothing else may live in that Linux system. Team approval for real participants remains open.

## February sizing and synthetic rehearsal

On December 19, two simulated students exercised the local API, worker and disposable PostgreSQL against public Judge0 CE using synthetic inputs and code. The C student used an optional skill check and reproduced an omitted right endpoint. The C++ student used the micro-lesson and reproduced an omitted left endpoint. Each ran and submitted a first attempt, requested one prepared hint, and ran and submitted a correction. Each incorrect Submit produced its safe diagnosis. Runs returned visible results only. Accepted Submits passed both synthetic hidden cases and updated V1 Progress. The issue tracker records the [rehearsal scope](https://linear.app/graduate-project-ai-tutor/issue/GRA-13).

| Measurement | Result |
| --- | --- |
| App activity | 4 Runs and 4 Submits |
| Public Judge0 traffic | 16 create requests and 49 result polls |
| Worker time for a one-case Run | 2.89–5.71 seconds |
| Worker time for a three-case Submit | 8.30–8.57 seconds |

Worker timings cover case submission and polling after the worker took the attempt. This was a serial rehearsal with two synthetic accounts. It establishes neither sustained capacity nor provider billing. Track create requests and polls separately when asking vendors for an itemized quote.

For the February capacity estimate, assume two visible cases per Run and use 20 total cases per Submit as a ceiling pending the approved study tasks. For the human pilot, the five-Submit allowance applies separately to each of the two sessions. Two Runs per session and 25% headroom are sizing assumptions.

| Workload | Case executions | With 25% headroom |
| --- | ---: | ---: |
| 5–15 adults, two sessions each, five Submits and two Runs per session | 1,040–3,120 | 1,300–3,900 |
| A/B/C, 9,000 scored Submits at 20 cases each | 180,000 | 225,000 |

Add unscored development validation, any evaluation Runs and provider retries separately. A batch of 15 simultaneous full Submits can queue 300 case executions. Daily quota and polling charges depend on the approved calendar, actual task sizes and the provider's billing rules. Still required are measured capacity on the selected plan, provider pricing and retention confirmation, and team approval.
