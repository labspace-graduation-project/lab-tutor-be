# AI Lab Tutor Database Schema

The proposed PostgreSQL schema connects C/C++ lab problems, student accounts, code judging, AI tutoring, and activity history. This guide describes what each table stores and how the application uses it.

## How to read the DBML

| DBML notation | Meaning |
|---|---|
| `Table` | Defines a table. Each row represents one record. |
| `[pk]` | Identifies a row by its primary key. |
| `[not null]` | Requires a value. |
| `[unique]` | Prevents duplicates. A composite unique index applies to a combination of columns. |
| `Ref: child.column > parent.column` | Links many child rows to one parent by a foreign key. |
| `checks` | Rules PostgreSQL enforces when a record is written. |
| `delete: cascade` / `delete: set null` | Deleting the parent removes dependent rows or clears their reference, respectively. |
| `timestamptz` / `jsonb` | PostgreSQL types for time-zone-aware timestamps and structured JSON. |

## Tables

| Area | Table | What one row represents |
|---|---|---|
| Course content | `courses` | A course with a title, description, publication status, and display position. |
| Course content | `topics` | A topic within a course. |
| Course content | `problems` | A programming problem with a course, topic, statement, constraints, difficulty, and C/C++ starter code. |
| Course content | `visible_examples` | A public input and expected output for a problem. |
| Course content | `hidden_tests` | A private input and expected output used by the judge for full submissions. |
| Accounts | `users` | A student account with Google sign-in, username/password sign-in, or both after linking. Password accounts use an Argon2id hash and require a verified recovery email. |
| Accounts | `browser_sessions` | An expiring login session identified by a hashed token. Both sign-in methods issue this kind of session. |
| Accounts | `email_auth_tokens` | A hashed, expiring token for email verification or password reset. `consumed_at` records its use. |
| Judging | `judging_attempts` | A student's Run or Submit operation, its status, visible results, and aggregate hidden-test counts when available. |
| Tutoring | `tutoring_sessions` | A saved conversation belonging to one student and one problem. |
| Tutoring | `tutoring_messages` | One ordered student or tutor message in a conversation. |
| Tutoring | `hint_requests` | A hint request that can link to its tutor reply and consume one code-hint quota slot. |
| Auditing | `audit_events` | A record of who made a change, what they did, which record they changed, and which fields changed. |

## How the records connect

- A course has many topics and problems. The composite reference on `(course_id, topic_id)` ensures a problem's topic belongs to the same course as the problem.
- A problem has many visible examples and hidden tests. Each test table enforces a unique position within a problem.
- A student can make many judging attempts and open multiple tutoring conversations for the same problem. A conversation has many messages, ordered by their IDs.
- A hint request can link to one tutor message. The unique `tutor_message_id` prevents a reply from being counted twice. Deleting that message can clear the reference while preserving the hint request.
- An audit event can reference the user who made the change. Deleting that account clears the actor reference and preserves the event.

## Run and Submit

| Action | Cases evaluated | Result |
|---|---|---|
| **Run** | Public examples | The student can see example-level feedback. The design treats Run source as transient. |
| **Submit** | Public examples and hidden tests | The student can reopen submitted source and see an overall verdict and counts such as **7 of 10 hidden tests passed**. |

Both actions create a `judging_attempts` record. An attempt starts queued, can move to running, and ends with a status such as accepted, wrong answer, or compile error. Only submissions can store hidden-test counts. The private inputs and expected outputs stay with the judge and outside client responses and AI prompts.

## AI tutoring, hint levels, and the quota

Students can reopen a conversation from another signed-in device. For each new reply, the backend gives the model relevant chat history, the current editor code, public problem details, and available visible judge feedback. The student and tutor messages are saved in `tutoring_messages`.

```mermaid
sequenceDiagram
    participant Student
    participant Backend
    participant DB as Database
    participant AI as AI tutor
    Student->>Backend: Request a code hint
    Backend->>DB: Check ownership, history, and quota
    Backend->>AI: Send code, public context, and optional level
    AI-->>Backend: Return one actionable hint
    Backend->>DB: Save the reply and claim a quota slot
    Backend-->>Student: Show the hint and remaining quota
```

**Hint level controls specificity. Quota counts how many code hints the student has used.** The optional `hint_requests.level` field accepts levels 1 through 3 when supplied. The backend can choose a level and ask the fine-tuned model to generate the hint in one call. `quota_slot` tracks one of **10 code hints per student per problem**, shared across chats and submissions. Conceptual tutoring uses no slots. Older records can have empty slots.

For example, four code hints in one chat and two in another leave four slots for that problem. The backend saves the tutor's reply and its quota slot together, so a failed model call need not consume a slot.

## Audit history and progress

- `audit_events` records create, update, and delete actions by a user or the system, including changes to judge status. It stores changed field names such as `status`. Passwords, tokens, hidden test content, and student source stay out of the audit payload.
- Every table records `created_at`. Mutable tables also have `updated_at`, which the proposed PostgreSQL triggers will refresh.
- Progress and recommendations are derived from judging attempts and hint requests. For example, the application can count distinct problems with an accepted submission.

## What the backend and migrations must enforce

- **Authorize reads and writes.** Check the signed-in student owns the requested attempt or conversation. A foreign key links records, while the backend controls who can access them.
- **Keep hint records consistent.** Verify a linked message has the tutor role and belongs to the same student and problem. Save the reply and quota slot in one transaction. The unique student/problem/slot index prevents the same slot from being claimed twice.
- **Use email tokens once.** Check expiration, purpose, and consumption status. For a reset, match the account's current verified email. Consume the token in the same transaction as the associated operation.
- **Write audit entries with the domain change.** Use one transaction for both operations. Add the planned timestamp triggers in the database migration.

Schema source is available as [DBML](https://chatgpt.com/library?file_id=libfile_68ba6a63be5c8191813a0b9bdda37bcf&account_id=personal) or [plain text](https://chatgpt.com/library?file_id=libfile_090bc18eb6c08191a495475f1579e996&account_id=personal).

## Full DBML schema

Copy this block into dbdiagram.io to view the table relationships.

```dbml
Project lab_tutor_ai {
  database_type: 'PostgreSQL'
  Note: 'Proposed application schema for the code-aware AI tutor with Google and username/password sign-in. Tutor replies are generated per conversation turn. Progress and recommendations are derived from submissions and hint requests. Each row has a creation timestamp. PostgreSQL triggers will refresh updated_at on mutable tables.'
}

Table courses {
  id integer [pk, not null, increment]
  title varchar(200) [not null]
  description text [not null]
  published boolean [not null, default: false]
  position integer [not null, default: 0]
  created_at timestamptz [not null, default: `now()`]
  updated_at timestamptz [not null, default: `now()`]
}

Table topics {
  id integer [pk, not null, increment]
  course_id integer [not null]
  name varchar(120) [not null]
  created_at timestamptz [not null, default: `now()`]
  updated_at timestamptz [not null, default: `now()`]

  indexes {
    (course_id, id) [unique, name: 'uq_topics_course_id']
  }
}

Table problems {
  id integer [pk, not null, increment]
  course_id integer [not null]
  topic_id integer [not null]
  title varchar(200) [not null]
  statement text [not null]
  constraints text [not null]
  difficulty varchar(10) [not null]
  starter_code_c text [not null]
  starter_code_cpp text [not null]
  published boolean [not null, default: false]
  position integer [not null, default: 0]
  created_at timestamptz [not null, default: `now()`]
  updated_at timestamptz [not null, default: `now()`]

  indexes {
    course_id [name: 'ix_problems_course_id']
  }

  checks {
    `difficulty IN ('easy', 'medium', 'hard')` [name: 'ck_problems_difficulty']
  }
}

Table visible_examples {
  id integer [pk, not null, increment]
  problem_id integer [not null]
  position integer [not null]
  input text [not null]
  expected_output text [not null]
  created_at timestamptz [not null, default: `now()`]
  updated_at timestamptz [not null, default: `now()`]

  indexes {
    (problem_id, position) [unique, name: 'uq_visible_examples_problem_position']
  }
}

Table hidden_tests {
  id integer [pk, not null, increment]
  problem_id integer [not null]
  position integer [not null]
  input text [not null]
  expected_output text [not null]
  created_at timestamptz [not null, default: `now()`]
  updated_at timestamptz [not null, default: `now()`]

  indexes {
    (problem_id, position) [unique, name: 'uq_hidden_tests_problem_position']
  }

  Note: 'The backend uses these cases for full submissions and returns aggregate counts to students.'
}

Table users {
  id integer [pk, not null, increment]
  google_subject varchar(255) [unique, note: 'Verified Google account ID. Optional for password-only accounts. A verified Google account can be linked later.']
  username varchar(32) [unique, note: 'Lowercase username used for password sign-in.']
  password_hash text [note: 'Encoded Argon2id password hash.']
  email varchar(254) [note: 'Verified recovery address for password accounts. Optional for Google-only accounts.']
  email_verified_at timestamptz
  display_name varchar(200)
  active boolean [not null, default: true]
  created_at timestamptz [not null, default: `now()`]
  updated_at timestamptz [not null, default: `now()`]

  checks {
    `google_subject IS NOT NULL OR username IS NOT NULL` [name: 'ck_users_has_sign_in_method']
    `(username IS NULL) = (password_hash IS NULL)` [name: 'ck_users_password_credentials_pair']
    `username ~ '^[a-z0-9_]{3,32}$'` [name: 'ck_users_username_format']
    `email_verified_at IS NULL OR email IS NOT NULL` [name: 'ck_users_verified_email_present']
    `password_hash IS NULL OR email_verified_at IS NOT NULL` [name: 'ck_users_password_recovery_verified']
  }
}

Table browser_sessions {
  token_hash varchar(64) [pk, not null]
  user_id integer [not null]
  expires_at timestamptz [not null]
  created_at timestamptz [not null, default: `now()`]

  indexes {
    user_id [name: 'ix_browser_sessions_user_id']
    expires_at [name: 'ix_browser_sessions_expires_at']
  }

  Note: 'Both sign-in methods issue the same Lab Tutor browser session.'
}

Table email_auth_tokens {
  token_hash varchar(64) [pk, not null]
  user_id integer [note: 'Optional for email verification before signup. Required for password reset.']
  email varchar(254) [not null]
  purpose varchar(20) [not null]
  expires_at timestamptz [not null]
  consumed_at timestamptz
  created_at timestamptz [not null, default: `now()`]

  indexes {
    (user_id, purpose) [name: 'ix_email_auth_tokens_user_purpose']
    expires_at [name: 'ix_email_auth_tokens_expires']
  }

  checks {
    `purpose IN ('verify_email', 'reset_password')` [name: 'ck_email_auth_tokens_purpose']
    `purpose <> 'reset_password' OR user_id IS NOT NULL` [name: 'ck_email_auth_tokens_reset_owner']
  }

  Note: 'Single-use expiring links. Consume in the same transaction as the verified operation. Reset links must still match the current verified account email.'
}

Table judging_attempts {
  id uuid [pk, not null]
  user_id integer [not null]
  problem_id integer [not null]
  kind varchar(10) [not null, note: 'Run evaluates visible examples. Submission evaluates both visible and hidden cases.']
  language varchar(3) [not null]
  source_code text [note: 'Keep full submission source for the student to reopen. Visible-only run source remains transient.']
  status varchar(20) [not null]
  created_at timestamptz [not null, default: `now()`]
  updated_at timestamptz [not null, default: `now()`]
  deadline_at timestamptz [not null]
  visible_results jsonb
  hidden_total integer
  hidden_passed integer

  indexes {
    (user_id, created_at) [name: 'ix_judging_attempts_user_created']
    (status, deadline_at) [name: 'ix_judging_attempts_status_deadline']
  }

  checks {
    `kind IN ('run', 'submission')` [name: 'ck_judging_attempts_kind']
    `language IN ('c', 'cpp')` [name: 'ck_judging_attempts_language']
    `status IN ('queued', 'running', 'accepted', 'wrong_answer', 'time_limit', 'compile_error', 'runtime_error', 'judging_error')` [name: 'ck_judging_attempts_status']
    `(hidden_passed IS NULL AND hidden_total IS NULL) OR (kind = 'submission' AND hidden_passed IS NOT NULL AND hidden_total IS NOT NULL AND hidden_passed BETWEEN 0 AND hidden_total)` [name: 'ck_judging_attempts_hidden_counts']
  }
}

Table tutoring_sessions {
  id uuid [pk, not null]
  user_id integer [not null]
  problem_id integer [not null]
  created_at timestamptz [not null, default: `now()`]

  indexes {
    (user_id, problem_id, created_at) [name: 'ix_tutoring_sessions_user_problem_created']
  }

  Note: 'One conversation belongs to a single student and problem. The owner can reopen and continue an existing conversation on any signed-in device or start another.'
}

Table tutoring_messages {
  id bigint [pk, not null, increment]
  session_id uuid [not null]
  role varchar(10) [not null]
  content text [not null]
  created_at timestamptz [not null, default: `now()`]

  indexes {
    (session_id, id) [name: 'ix_tutoring_messages_session_id']
  }

  checks {
    `role IN ('student', 'tutor')` [name: 'ck_tutoring_messages_role']
    `length(trim(content)) > 0` [name: 'ck_tutoring_messages_content']
  }

  Note: 'Stores student messages and AI replies in conversation order. For each reply, the backend passes the current editor code, public problem details, relevant conversation history, and visible judge feedback when available. Hidden inputs and expected outputs stay outside the model context.'
}

Table hint_requests {
  id integer [pk, not null, increment]
  user_id integer [not null]
  problem_id integer [not null]
  level integer [note: 'Historical or optional hint level.']
  quota_slot integer [note: 'For a saved code hint only. Empty on legacy records.']
  tutor_message_id bigint [unique]
  created_at timestamptz [not null, default: `now()`]

  indexes {
    (user_id, created_at) [name: 'ix_hint_requests_user_created']
    created_at [name: 'ix_hint_requests_created_at']
    (user_id, problem_id, quota_slot) [unique, name: 'uq_hint_requests_problem_slot']
  }

  checks {
    `level BETWEEN 1 AND 3` [name: 'ck_hint_requests_level']
    `quota_slot BETWEEN 1 AND 10` [name: 'ck_hint_requests_quota_slot']
    `tutor_message_id IS NULL OR quota_slot IS NOT NULL` [name: 'ck_hint_requests_quota_message']
  }

  Note: 'Record one quota slot and its tutor reply in one transaction. Slots are shared across conversations and submissions for the same student and problem. Conceptual tutoring uses no slots.'
}

Table audit_events {
  id bigint [pk, not null, increment]
  actor_kind varchar(10) [not null]
  actor_user_id integer [note: 'Lab Tutor user who made the change, when identifiable.']
  entity_type varchar(64) [not null]
  entity_id varchar(128) [note: 'Non-secret record identifier when available.']
  action varchar(10) [not null]
  changed_fields jsonb [not null, note: 'Names of changed fields.']
  created_at timestamptz [not null, default: `now()`]

  indexes {
    (entity_type, entity_id, created_at) [name: 'ix_audit_events_entity_created']
  }

  checks {
    `action IN ('create', 'update', 'delete')` [name: 'ck_audit_events_action']
    `actor_kind IN ('user', 'system')` [name: 'ck_audit_events_actor_kind']
    `actor_kind <> 'system' OR actor_user_id IS NULL` [name: 'ck_audit_events_system_actor']
    `jsonb_typeof(changed_fields) = 'array'` [name: 'ck_audit_events_fields_array']
  }

  Note: 'Append events for user and automated domain changes, including judge status transitions, in the same transaction as the change. Keep event metadata when the target row is deleted. Log field names without passwords, tokens, private test data, or student source code.'
}

Ref: topics.course_id > courses.id
Ref: problems.course_id > courses.id
Ref fk_problems_course_topic: problems.(course_id, topic_id) > topics.(course_id, id)
Ref: visible_examples.problem_id > problems.id
Ref: hidden_tests.problem_id > problems.id
Ref: browser_sessions.user_id > users.id [delete: cascade]
Ref: judging_attempts.user_id > users.id [delete: cascade]
Ref: judging_attempts.problem_id > problems.id
Ref: tutoring_sessions.user_id > users.id [delete: cascade]
Ref: tutoring_sessions.problem_id > problems.id [delete: cascade]
Ref: tutoring_messages.session_id > tutoring_sessions.id [delete: cascade]
Ref: hint_requests.user_id > users.id [delete: cascade]
Ref: hint_requests.problem_id > problems.id [delete: cascade]

Ref: audit_events.actor_user_id > users.id [delete: set null]

Ref: email_auth_tokens.user_id > users.id [delete: cascade]
Ref: tutoring_messages.id - hint_requests.tutor_message_id [delete: set null]
```
