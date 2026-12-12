-- Import legacy judging attempts written after the 0010 snapshot, so v2 holds the full
-- history before the API and worker read it. Rows already in v2 (same ID) are untouched,
-- so this is safe to repeat. The mapping is the one 0010 used. A snapshot table (not a view)
-- keeps the set fixed while the inserts below add rows.
LOCK TABLE judging_attempts IN SHARE MODE;

CREATE TEMP TABLE platform_v2_attempt_missing ON COMMIT DROP AS
SELECT a.id, a.user_id, a.problem_id, a.kind, a.language, a.tutor_source_digest,
       a.hidden_passed, a.hidden_total, a.deadline_at, a.created_at, a.updated_at,
       CASE WHEN a.status IN ('queued', 'running', 'judging_error') THEN 'failed'::evaluation_state
            ELSE 'completed'::evaluation_state END AS new_state,
       CASE WHEN a.status = 'accepted' THEN 'passed'::practice_outcome
            WHEN a.status NOT IN ('queued', 'running', 'judging_error') THEN 'needs_work'::practice_outcome
       END AS new_outcome,
       CASE WHEN a.status IN ('queued', 'running') THEN 'judging_error' ELSE a.status END AS verdict,
       COALESCE((
           SELECT jsonb_agg(jsonb_build_object(
                      'example', item.value -> 'example',
                      'status', item.value -> 'status',
                      'stdout', item.value -> 'stdout'
                  ) ORDER BY item.position)
           FROM jsonb_array_elements(
               CASE WHEN jsonb_typeof(a.visible_results) = 'array' THEN a.visible_results ELSE '[]'::jsonb END
           ) WITH ORDINALITY AS item(value, position)
       ), '[]'::jsonb) AS safe_results
FROM judging_attempts a
WHERE NOT EXISTS (SELECT 1 FROM practice_attempts p WHERE p.id = a.id);

INSERT INTO practice_attempts (
    id, user_id, unit_id, revision_no, client_request_id, mode, runtime_key,
    source_sha256, state, outcome, public_feedback, deadline_at, completed_at, created_at, updated_at
)
SELECT id, user_id, problem_id, 1, id, kind::attempt_mode, language, tutor_source_digest,
       new_state, new_outcome, jsonb_build_object('outcome_code', verdict, 'visible_results', safe_results),
       deadline_at, updated_at, created_at, updated_at
FROM platform_v2_attempt_missing;

INSERT INTO attempt_check_results (
    attempt_id, checker_id, unit_id, revision_no, mode, state, outcome, outcome_code,
    hidden_passed, hidden_total, public_feedback, created_at, updated_at
)
SELECT a.id, c.id, a.problem_id, 1, a.kind::attempt_mode, a.new_state, a.new_outcome, a.verdict,
       a.hidden_passed, a.hidden_total, jsonb_build_object('visible_results', a.safe_results),
       a.created_at, a.updated_at
FROM platform_v2_attempt_missing a
JOIN activity_checkers c ON c.unit_id = a.problem_id AND c.revision_no = 1 AND c.position = 1;


-- Start and completion records for every learner and unit with an attempt.
WITH activity AS (
    SELECT user_id, unit_id, min(created_at) AS started_at
    FROM practice_attempts GROUP BY user_id, unit_id
), first_pass AS (
    SELECT DISTINCT ON (user_id, unit_id) id, user_id, unit_id, completed_at
    FROM practice_attempts
    WHERE mode = 'submission' AND outcome = 'passed'
    ORDER BY user_id, unit_id, completed_at, id
)
INSERT INTO learner_unit_progress (
    user_id, unit_id, started_at, completed_at, completion_attempt_id, created_at, updated_at
)
SELECT a.user_id, a.unit_id, a.started_at, p.completed_at, p.id,
       a.started_at, COALESCE(p.completed_at, a.started_at)
FROM activity a LEFT JOIN first_pass p USING (user_id, unit_id)
ON CONFLICT (user_id, unit_id) DO UPDATE
SET completed_at = COALESCE(learner_unit_progress.completed_at, EXCLUDED.completed_at),
    completion_attempt_id = COALESCE(learner_unit_progress.completion_attempt_id, EXCLUDED.completion_attempt_id);
