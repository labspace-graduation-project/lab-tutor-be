# 013 - Local Qwen C++ pilot

- Date: 2026-12-10
- Type: Agreement

## Summary

The local C++ pilot uses Qwen for all three student-requested hint levels. The model receives the public problem statement, the current C++ editor code, and any matched visible feedback. Model failures and unsuitable replies show “AI hint unavailable. Please try again.” and leave the student's quota unchanged.

## Context

The training notebook has four levels and the app has three. The pilot uses app-specific instructions and gives guidance that works with the student's viable approach. When Level 2 has no matching feedback, the backend uses the notebook's cause-guiding cue and supplies the requested app level in context, so the tutor can reason from the code alone. The existing 10-code-hint design applies because every pilot hint uses editor code, including the conceptual level.

## Outcome / Next steps

- **Level 1** asks a guiding question tied to the student's approach.
- **Level 2** points to a likely issue supported by the code or visible feedback. If evidence is unclear, it asks the student to check one input, variable, or line.
- **Level 3** suggests a concrete debugging step or points to the relevant code and leaves the fix to the student.

Use the pilot only with the local Qwen service. Match feedback by owner, problem, language, and exact editor code. Keep hidden inputs, expected hidden output, and hidden verdict summaries outside model context. C retains its usual hint flow. Review the quality of generated hints across approaches and levels before widening the rollout.
