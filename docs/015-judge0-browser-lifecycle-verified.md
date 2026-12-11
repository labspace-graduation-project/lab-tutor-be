# 015 - Judge0 browser lifecycle verified

- Date: 2026-12-11
- Type: Milestone

## Summary

Chrome exercised the frontend's Run, Submit, and polling controls against FastAPI, PostgreSQL, a local worker, and real Judge0. A C Run moved through `queued`, `running`, and `accepted`. The C++ Submit passed both public examples and both private cases for the same synthetic problem.

## Context

The check used a disposable PostgreSQL schema, two synthetic accounts, and the public Judge0 CE endpoint with C and C++ IDs 103 and 105. For queue expiry, the check set a real queued attempt's deadline into the past and observed the browser's response. A restarted worker persisted the expired result and cleared the queued source. [Judge0 CE language list](https://ce.judge0.com/languages)

## Outcome / Next steps

| Browser action | Observed response |
| --- | --- |
| C Run | `accepted`, two visible outputs, and `hidden_summary: null`. The submitted program would fail on the private inputs. |
| C++ Submit | `accepted`, two visible outputs, and `hidden_summary: {"passed":2,"total":2}`. |
| Invalid C++ Run | `compile_error` with a safe status for each visible example. |
| Wrong C++ Run | `wrong_answer` with the visible results. |
| Expired queued Run | `judging_error`, `visible_results: []`, and `hidden_summary: null`. |
| Other account polling the attempt | HTTP 404. |

Inspected result payloads and routine service logs omitted private case values, source code, and credentials. The test used synthetic data only. Configure and review the Judge0 instance selected for student traffic before enabling it for students.
