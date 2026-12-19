# 006 - First five array problems

- Date: 2026-02-10
- Type: Agreement

## Summary

The first five problems in Data Structures and Algorithms form the Arrays unit. They progress from finding a maximum to answering range sum queries.

## Context

The first development lab already covers finding the maximum in an array. The next four build on familiar input and output while introducing search, reverse traversal, ordering, and prefix sums.

## Outcome / Next steps

| Order | Title | Difficulty | Input after the array length and values | Output |
| --- | --- | --- | --- | --- |
| 1 | หาค่าสูงสุดในอาร์เรย์ | Easy | None | The maximum value |
| 2 | ค้นหาตำแหน่งแรกของค่า | Easy | One target value | Its first zero-based index, or `-1` if absent |
| 3 | กลับลำดับอาร์เรย์ | Easy | None | The values in reverse order, separated by spaces |
| 4 | ตรวจสอบว่าอาร์เรย์เรียงลำดับหรือไม่ | Easy | None | `YES` for nondecreasing order, including equal neighbors, or `NO` |
| 5 | หาผลรวมในช่วงของอาร์เรย์ | Medium | The query count, followed by one zero-based inclusive `l r` pair per line | One range sum per line, using a 64-bit integer type |

Students submit full C17 or C++17 programs that read standard input and write standard output. Each problem has a Thai statement, visible examples, starter code for both languages, and three student-requested hint levels.

### Level 3 hints

A Level 3 hint may name the technique and ask a focused question that helps students derive the solution. It must never give the final answer, the complete solution formula, or a ready-to-submit implementation. Use only public problem details in hints.

- **Allowed.** “Which two prefix totals bound the zero-based inclusive query from `l` through `r`?”
- **Prohibited.** Giving the exact indexed subtraction formula for `l` and `r` along with the full C17 or C++17 implementation that builds the prefix sums and answers each query.

The frontend uses `GET /api/v1/courses` to find the course, `GET /api/v1/courses/{course_id}/problems` to get the ordered list, and `GET /api/v1/problems/{problem_id}` to open a problem. Use the IDs in those responses because they are assigned by the database. Keep the API list order and fetch each hint level when the student requests it. The backend manages the private judging cases.

The team still needs to review the content and confirm compiler versions on the selected Judge0 instance before release.
