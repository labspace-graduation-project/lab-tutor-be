# 008 - Live Judge0 smoke check

- Date: 2026-12-10
- Type: Milestone

## Summary

FastAPI queued real Judge0 attempts and the standalone worker returned a successful C run for the maximum-value lab, a successful C++ submission for range sums, and a compile error for invalid C. A separate C run passed with a sample that would fail on every private fixture, confirming that Run used only the visible examples. The C++ submission returned two visible results and an aggregate of three private cases passed.

## Context

The Judge0 adapter was already present. The first end-to-end check exposed a missing model dependency in standalone worker startup. Referencing the user and problem models directly from the judging foreign keys resolved it. The check used an isolated PostgreSQL schema with generated fixtures and the public Judge0 CE endpoint, whose GCC 14.1 language IDs were 103 for C and 105 for C++.

## Outcome / Next steps

The test used synthetic accounts and source only. The shared local environment keeps its existing Judge0 settings. Select the endpoint and review the provider's compiler configuration, quotas, privacy, and retention before enabling student judging. Runtime failures, provider outages, worker restarts, and browser judging still need verification.
