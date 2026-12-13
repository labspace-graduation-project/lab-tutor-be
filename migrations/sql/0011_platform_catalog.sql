CREATE FUNCTION platform_import_missing_dsa_catalog() RETURNS void
LANGUAGE plpgsql AS $$
DECLARE
    dsa_subject_id bigint;
    new_units bigint[];
    identity_table text;
    identity_sequence regclass;
    highest_id bigint;
BEGIN
    -- Share the lock with the development seeder and serialize catalog inserts.
    PERFORM pg_advisory_xact_lock(429541303);
    LOCK TABLE courses, topics, problems, visible_examples, hidden_tests IN SHARE MODE;
    LOCK TABLE learning_paths, skills, learning_units IN SHARE ROW EXCLUSIVE MODE;

    SELECT id INTO STRICT dsa_subject_id FROM subjects WHERE slug = 'data-structures-and-algorithms';
    UPDATE subjects SET published_at = (SELECT min(updated_at) FROM courses WHERE published)
    WHERE id = dsa_subject_id AND published_at IS NULL
      AND EXISTS (SELECT 1 FROM courses WHERE published)
      AND NOT EXISTS (SELECT 1 FROM learning_paths WHERE subject_id = dsa_subject_id);

    INSERT INTO learning_paths (id, subject_id, slug, title, description, published_at, created_at, updated_at)
    SELECT c.id, dsa_subject_id, 'course-' || c.id, c.title, c.description,
           CASE WHEN c.published THEN c.updated_at END, c.created_at, c.updated_at
    FROM courses c WHERE NOT EXISTS (SELECT 1 FROM learning_paths p WHERE p.id = c.id
        AND p.subject_id = dsa_subject_id AND p.slug = 'course-' || c.id);

    INSERT INTO skills (id, subject_id, slug, name, created_at, updated_at)
    SELECT t.id, dsa_subject_id, 'topic-' || t.id, t.name, t.created_at, t.updated_at
    FROM topics t WHERE NOT EXISTS (SELECT 1 FROM skills s WHERE s.id = t.id
        AND s.subject_id = dsa_subject_id AND s.slug = 'topic-' || t.id);

    WITH inserted AS (
        INSERT INTO learning_units (id, subject_id, slug, kind, title, difficulty, created_at, updated_at)
        SELECT p.id, dsa_subject_id, 'problem-' || p.id, 'coding_problem', p.title,
               CASE p.difficulty WHEN 'easy' THEN 'beginner' WHEN 'medium' THEN 'intermediate' ELSE 'advanced' END,
               p.created_at, p.updated_at
        FROM problems p WHERE NOT EXISTS (SELECT 1 FROM learning_units u WHERE u.id = p.id
            AND u.subject_id = dsa_subject_id AND u.slug = 'problem-' || p.id)
        RETURNING id
    )
    SELECT array_agg(id) INTO new_units FROM inserted;

    INSERT INTO learning_path_steps (subject_id, path_id, unit_id, position, created_at, updated_at)
    SELECT dsa_subject_id, p.course_id, p.id,
           COALESCE((SELECT max(position) FROM learning_path_steps WHERE path_id = p.course_id), 0)
               + row_number() OVER (PARTITION BY p.course_id ORDER BY p.position, p.id),
           p.created_at, p.updated_at
    FROM problems p WHERE p.id = ANY(new_units);

    INSERT INTO learning_unit_skills (subject_id, unit_id, skill_id, created_at)
    SELECT dsa_subject_id, id, topic_id, created_at FROM problems WHERE id = ANY(new_units);

    INSERT INTO learning_unit_revisions (unit_id, revision_no, public_content, created_at)
    SELECT p.id, 1, jsonb_build_object(
        'statement', p.statement, 'constraints', p.constraints,
        'starter_code', jsonb_build_array(
            jsonb_build_object('language', 'c', 'code', p.starter_code_c),
            jsonb_build_object('language', 'cpp', 'code', p.starter_code_cpp)),
        'visible_examples', COALESCE((
            SELECT jsonb_agg(jsonb_build_object('input', v.input, 'expected_output', v.expected_output)
                ORDER BY v.position, v.id)
            FROM visible_examples v WHERE v.problem_id = p.id), '[]'::jsonb)),
        p.created_at
    FROM problems p WHERE p.id = ANY(new_units);

    INSERT INTO activity_checkers (unit_id, revision_no, checker_kind, position, supports_run, private_config, created_at)
    SELECT p.id, 1, 'code_tests', 1, true, jsonb_build_object('hidden_tests', COALESCE((
        SELECT jsonb_agg(jsonb_build_object('input', h.input, 'expected_output', h.expected_output)
            ORDER BY h.position, h.id)
        FROM hidden_tests h WHERE h.problem_id = p.id), '[]'::jsonb)), p.created_at
    FROM problems p WHERE p.id = ANY(new_units);

    UPDATE learning_unit_revisions r SET published_at = p.updated_at
    FROM problems p WHERE r.unit_id = p.id AND r.revision_no = 1 AND p.published AND p.id = ANY(new_units);

    UPDATE learning_units SET published_revision_no = 1
    FROM problems p WHERE learning_units.id = p.id AND p.published AND p.id = ANY(new_units);

    FOREACH identity_table IN ARRAY ARRAY['learning_paths', 'skills', 'learning_units'] LOOP
        identity_sequence := pg_get_serial_sequence(identity_table, 'id')::regclass;
        EXECUTE format('SELECT max(id) FROM %I', identity_table) INTO highest_id;
        IF highest_id > COALESCE(pg_sequence_last_value(identity_sequence), 0) THEN
            PERFORM setval(identity_sequence, highest_id);
        END IF;
    END LOOP;
END;
$$;

SELECT platform_import_missing_dsa_catalog();
