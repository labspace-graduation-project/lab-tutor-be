# Range Sum through the frontend proxy (GRA-36)

Status on 2026-12-26: **passed for C and C++ on a local machine. No backend contract gap was found.** Synthetic pack, accounts, code and judge only.

```sh
# in lab-tutor-fe
npm run build
# in lab-tutor-be, with a disposable database
FRONTEND_DIR=<path to lab-tutor-fe> TEST_DATABASE_URL=<disposable PostgreSQL> python -m pytest tests/test_frontend_proxy.py
```

The test starts FastAPI and `next start` on free local ports and stops both. It is skipped when `FRONTEND_DIR` is not set, so GitHub Actions does not run it. The frontend build was `lab-tutor-fe` `develop` at `b061703`.

| Request through `/api/v1` on the website | Expected and observed |
| --- | --- |
| Guest `GET /courses/{id}/skills` | 200 with id, slug, name, position and lab ID |
| Guest or forged session: `GET` check and lesson, `POST` check answer and lesson completion | 401 every time. Zero rows in the answer, completion and request tables |
| `POST /auth/login` with a local password account | 200 and an HttpOnly session cookie |
| `GET /problems/{lab}` | Starter code for the student's language |
| `GET /skills/{id}/check` | Two items with only id, kind, prompt and code |
| `POST /skills/{id}/check/answers` from another origin | 403 |
| First answer, C student wrong and C++ student right | Graded, with the explanation and no recommendation until every item is answered |
| Same request again | Same reply, no new row |
| Same request ID with another answer | 409 |
| Correct answer after a wrong first answer | Still graded wrong |
| Last answer | Recommends `lesson` for the C student and `lab` for the C++ student |
| `POST /submissions` in each language with a missing left end | `wrong_answer` with the `left_end_excluded` diagnosis |
| `GET /skills/{id}/lesson`, general and for that mistake | Lesson with the exercise prompt only |
| `POST /skills/{id}/lesson/complete`, then a retry | Correct with the explanation. One completion per lesson and student |

Every response had `Cache-Control: private, no-store`. No response body contained an answer key, the answer field, a hidden test input, a hidden expected output, a diagnostic output or an undetected mistake code. A distinct expected-output marker was judged in both languages to test this.

The check and lesson routes do not take a language. "Both languages" means one student per language, with that language's starter code and Submit diagnosis.

Not covered: the page itself in a browser, the reviewed private pack, a real judge, and hosted staging.
