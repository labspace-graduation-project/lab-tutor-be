-- The existing site's only subject is DSA. Stable numeric IDs stay usable
-- across the migration, and deterministic slugs avoid collisions for Thai titles.
LOCK TABLE courses, topics, problems, visible_examples, hidden_tests,
    judging_attempts, hint_requests IN SHARE MODE;

INSERT INTO subjects (slug, name, published_at)
SELECT 'data-structures-and-algorithms', 'Data Structures and Algorithms',
       min(updated_at) FILTER (WHERE published)
FROM courses;

INSERT INTO learning_paths (id, subject_id, slug, title, description, published_at, created_at, updated_at)
SELECT c.id, s.id, 'course-' || c.id, c.title, c.description,
       CASE WHEN c.published THEN c.updated_at END, c.created_at, c.updated_at
FROM courses c CROSS JOIN subjects s
WHERE s.slug = 'data-structures-and-algorithms';

INSERT INTO skills (id, subject_id, slug, name, created_at, updated_at)
SELECT t.id, p.subject_id, 'topic-' || t.id, t.name, t.created_at, t.updated_at
FROM topics t JOIN learning_paths p ON p.id = t.course_id;

INSERT INTO learning_units (id, subject_id, slug, kind, title, difficulty, created_at, updated_at)
SELECT p.id, lp.subject_id, 'problem-' || p.id, 'coding_problem', p.title,
       CASE p.difficulty WHEN 'easy' THEN 'beginner' WHEN 'medium' THEN 'intermediate' ELSE 'advanced' END,
       p.created_at, p.updated_at
FROM problems p JOIN learning_paths lp ON lp.id = p.course_id;

INSERT INTO learning_path_steps (subject_id, path_id, unit_id, position, created_at, updated_at)
SELECT u.subject_id, p.course_id, p.id,
       row_number() OVER (PARTITION BY p.course_id ORDER BY p.position, p.id),
       p.created_at, p.updated_at
FROM problems p JOIN learning_units u ON u.id = p.id;

INSERT INTO learning_unit_skills (subject_id, unit_id, skill_id, created_at)
SELECT u.subject_id, p.id, p.topic_id, p.created_at
FROM problems p JOIN learning_units u ON u.id = p.id;

INSERT INTO learning_unit_revisions (unit_id, revision_no, public_content, published_at, created_at)
SELECT p.id, 1,
       jsonb_build_object(
           'statement', p.statement,
           'constraints', p.constraints,
           'starter_code', jsonb_build_array(
               jsonb_build_object('language', 'c', 'code', p.starter_code_c),
               jsonb_build_object('language', 'cpp', 'code', p.starter_code_cpp)
           ),
           'visible_examples', COALESCE((
               SELECT jsonb_agg(jsonb_build_object('input', v.input, 'expected_output', v.expected_output)
                                ORDER BY v.position, v.id)
               FROM visible_examples v WHERE v.problem_id = p.id
           ), '[]'::jsonb)
       ),
       CASE WHEN p.published THEN p.updated_at END,
       p.created_at
FROM problems p;

INSERT INTO activity_checkers (unit_id, revision_no, checker_kind, position, supports_run, private_config, created_at)
SELECT p.id, 1, 'code_tests', 1, true,
       jsonb_build_object('hidden_tests', COALESCE((
           SELECT jsonb_agg(jsonb_build_object('input', h.input, 'expected_output', h.expected_output)
                            ORDER BY h.position, h.id)
           FROM hidden_tests h WHERE h.problem_id = p.id
       ), '[]'::jsonb)),
       p.created_at
FROM problems p;

UPDATE learning_units u
SET published_revision_no = 1
FROM learning_unit_revisions r
WHERE r.unit_id = u.id AND r.revision_no = 1 AND r.published_at IS NOT NULL;

-- V1 discarded source at claim. Never invent or recover a missing payload.
-- Imported work belongs to the old worker, so pending rows in this snapshot
-- are archived as failures to avoid replay when a v2 worker is introduced.
CREATE TEMP VIEW platform_v2_attempt_import AS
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
FROM judging_attempts a;

INSERT INTO practice_attempts (
    id, user_id, unit_id, revision_no, client_request_id, mode, runtime_key,
    source_sha256, state, outcome, public_feedback, deadline_at, completed_at, created_at, updated_at
)
SELECT id, user_id, problem_id, 1, id, kind::attempt_mode, language, tutor_source_digest,
       new_state, new_outcome, jsonb_build_object('outcome_code', verdict, 'visible_results', safe_results),
       deadline_at, updated_at, created_at, updated_at
FROM platform_v2_attempt_import;

INSERT INTO attempt_check_results (
    attempt_id, checker_id, unit_id, revision_no, mode, state, outcome, outcome_code,
    hidden_passed, hidden_total, public_feedback, created_at, updated_at
)
SELECT a.id, c.id, a.problem_id, 1, a.kind::attempt_mode, a.new_state, a.new_outcome, a.verdict,
       a.hidden_passed, a.hidden_total, jsonb_build_object('visible_results', a.safe_results),
       a.created_at, a.updated_at
FROM platform_v2_attempt_import a
JOIN activity_checkers c ON c.unit_id = a.problem_id AND c.revision_no = 1 AND c.position = 1;

DROP VIEW platform_v2_attempt_import;

-- Preserve only previously charged Qwen slots. Ordinary authored hints
-- remain available in the legacy history and do not spend this quota.
INSERT INTO code_hint_usage (user_id, unit_id, quota_slot, created_at)
SELECT user_id, problem_id, quota_slot, created_at
FROM hint_requests WHERE quota_slot IS NOT NULL;

WITH activity AS (
    SELECT user_id, unit_id, min(created_at) AS started_at
    FROM practice_attempts
    GROUP BY user_id, unit_id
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
FROM activity a LEFT JOIN first_pass p USING (user_id, unit_id);

-- Reserve future identity values above the preserved IDs.
SELECT setval(pg_get_serial_sequence('learning_paths', 'id'), GREATEST(COALESCE(max(id), 1), 1), max(id) >= 1)
FROM learning_paths HAVING count(*) > 0;
SELECT setval(pg_get_serial_sequence('learning_units', 'id'), GREATEST(COALESCE(max(id), 1), 1), max(id) >= 1)
FROM learning_units HAVING count(*) > 0;
SELECT setval(pg_get_serial_sequence('skills', 'id'), GREATEST(COALESCE(max(id), 1), 1), max(id) >= 1)
FROM skills HAVING count(*) > 0;

CREATE FUNCTION platform_keep_published_revision() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF OLD.published_at IS NOT NULL THEN
        IF TG_OP = 'DELETE' THEN
            RAISE EXCEPTION 'Published learning unit revisions cannot be deleted' USING ERRCODE = '23514';
        END IF;
        IF NEW IS DISTINCT FROM OLD THEN
            RAISE EXCEPTION 'Published learning unit revisions cannot be edited' USING ERRCODE = '23514';
        END IF;
    END IF;
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER platform_keep_published_revision
BEFORE UPDATE OR DELETE ON learning_unit_revisions
FOR EACH ROW EXECUTE FUNCTION platform_keep_published_revision();

CREATE FUNCTION platform_keep_published_checker() RETURNS trigger
LANGUAGE plpgsql AS $$
DECLARE
    publication timestamptz;
BEGIN
    IF TG_OP <> 'INSERT' THEN
        SELECT published_at INTO publication FROM learning_unit_revisions
        WHERE unit_id = OLD.unit_id AND revision_no = OLD.revision_no FOR UPDATE;
        IF publication IS NOT NULL THEN
            RAISE EXCEPTION 'Published checker definitions cannot be edited or deleted' USING ERRCODE = '23514';
        END IF;
    END IF;
    IF TG_OP <> 'DELETE' THEN
        SELECT published_at INTO publication FROM learning_unit_revisions
        WHERE unit_id = NEW.unit_id AND revision_no = NEW.revision_no FOR UPDATE;
        IF publication IS NOT NULL THEN
            RAISE EXCEPTION 'Published checker definitions cannot be added or edited' USING ERRCODE = '23514';
        END IF;
        RETURN NEW;
    END IF;
    RETURN OLD;
END;
$$;

CREATE TRIGGER platform_keep_published_checker
BEFORE INSERT OR UPDATE OR DELETE ON activity_checkers
FOR EACH ROW EXECUTE FUNCTION platform_keep_published_checker();

CREATE FUNCTION platform_require_published_revision() RETURNS trigger
LANGUAGE plpgsql AS $$
BEGIN
    IF EXISTS (
        SELECT 1 FROM learning_units u
        JOIN learning_unit_revisions r ON r.unit_id = u.id AND r.revision_no = u.published_revision_no
        WHERE u.id = NEW.id AND r.published_at IS NULL
    ) THEN
        RAISE EXCEPTION 'The selected learning unit revision must be published' USING ERRCODE = '23514';
    END IF;
    RETURN NULL;
END;
$$;

CREATE CONSTRAINT TRIGGER platform_require_published_revision
AFTER INSERT OR UPDATE ON learning_units
DEFERRABLE INITIALLY DEFERRED
FOR EACH ROW EXECUTE FUNCTION platform_require_published_revision();

DO $$
DECLARE
    table_name text;
BEGIN
    FOREACH table_name IN ARRAY ARRAY[
        'subjects', 'learning_paths', 'learning_units', 'learning_path_steps', 'skills',
        'practice_attempts', 'attempt_check_results', 'learner_unit_progress', 'learner_skill_progress', 'badges'
    ] LOOP
        EXECUTE format(
            'CREATE TRIGGER lab_tutor_record_timestamps BEFORE UPDATE ON %I
             FOR EACH ROW EXECUTE FUNCTION lab_tutor_record_timestamps()',
            table_name
        );
    END LOOP;
END;
$$;
