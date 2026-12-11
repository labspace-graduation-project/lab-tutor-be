# 014 - Local Qwen C++ pilot verified

- Date: 2026-12-10
- Type: Milestone

## Summary

All three C++ hint levels returned a reply from the locally served Qwen checkpoint through FastAPI. The synthetic examples used binary search and a hash map to exercise hints tied to the student's approach.

## Context

The initial Level 2 check produced a generic request for test results when only source code was available. The final check used the notebook's cause-guiding cue for that situation and required a specific check grounded in the request. The resulting hint referred to the draft's hash-map lookup.

## Outcome / Next steps

The backend smoke check verified matching visible feedback, isolation from hidden and other-student results, and no quota charge for an outage or unsafe or ungrounded model output. Concurrent requests could claim only one final quota slot. A Chrome check using synthetic API responses confirmed the retry message, same-level retry, edited-code payload, and C selection. The [pilot agreement](013-local-qwen-cpp-pilot.md) covers the local rollout. Broader hint-quality evaluation and release readiness remain open.
