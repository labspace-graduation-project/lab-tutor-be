# 026 - Show cleaned compiler messages

- Date: 2026-12-13
- Type: Decision

## Summary

The project owner decided that students see the compiler's message when their code does not compile.

## Context

Attempts reported only `compile_error`, which gave the student no line to look at.

## Outcome / Next steps

- `GET /submissions/{id}` (and the run and submit responses) include `compile_output` for compile errors.
- Judge host directories and terminal colour codes are removed and the text is limited to 4,000 characters. Echoed source lines are left as written. It is stored inside the attempt's visible results, so no migration is needed.
- Compiling does not read test input, so hidden cases cannot appear in it.
- The text is not sent to the tutor model: evaluate that with the hint harness first.
- Recheck the cleaning with the managed Judge0 provider before release.
