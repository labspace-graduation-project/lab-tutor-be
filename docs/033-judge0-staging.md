# 033 - Judge0 CE on staging

Date: 2026-12-13
Type: Decision

## Summary

Use the public CE endpoint on Render for synthetic demonstrations only. Use C17 ID 103 and C++17 ID 105. No API key is required for these checks.

## Context

Each Run sends two visible inputs to CE. Each Submit sends those two and three generated development cases. CE receives source and input separately for each execution. Expected answers stay in the backend. The public service has no confirmed availability or retention guarantee for this project.

## Outcome / Next steps

- The Render Blueprint sets JUDGE0_DEMO_ONLY=true. The API checks the signed-in account before enqueueing. The worker rechecks eligibility before sending work. Only controlled fixtures with an email ending in @lab-tutor.invalid qualify. This reserved domain cannot receive registration email. Use only fabricated code without personal data.
- Keep ordinary accounts blocked on public CE. For student traffic, first review a provider, change the endpoint, check language IDs, then disable demo mode on the API and worker together.
- To pause judging, remove the Judge0 endpoint and IDs and redeploy. Keep the staging seed off after the initial import.
- Live verification on 2026-12-13 used a temporary fixture on Neon. Render needed approval for the environment sync after the code deploy. The first Run returned 503 until the Blueprint rollout completed. Afterward C Run returned wrong_answer on two visible examples with no hidden summary, C++ Submit returned accepted with 3/3 hidden counts, and invalid C returned compile_error with diagnostics. Login and logout succeeded. No student code was used. The temporary fixture and its three attempts were removed and zero remaining records verified.
- Verify POST /api/v1/runs and POST /api/v1/submissions with an authenticated synthetic account. Poll each Location until terminal. Expect two visible results, no hidden summary on Run and only counts for the hidden portion of Submit.
