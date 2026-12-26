from uuid import uuid4

from sqlalchemy import text

from app.repositories import tutor


def lock(db):
    # Shared with hint writers. Never held during the network request.
    db.execute(text("SELECT pg_advisory_xact_lock(429541302)"))


def session_id(db, uid, pid, *, create=False):
    params = {"uid": uid, "pid": pid}
    sid = db.scalar(text("""
        SELECT s.id FROM tutoring_sessions s JOIN learning_units u ON u.id=s.unit_id
        WHERE s.user_id=:uid AND s.unit_id=:pid AND s.revision_no=u.published_revision_no
        ORDER BY s.created_at DESC LIMIT 1
    """), params)
    if sid is None and create:
        sid = uuid4()
        db.execute(text("""
            INSERT INTO tutoring_sessions (id,user_id,subject_id,unit_id,revision_no)
            SELECT :sid,:uid,subject_id,id,published_revision_no FROM learning_units WHERE id=:pid
        """), {**params, "sid": sid})
    return sid


def history(db, sid):
    return db.execute(text("""
        SELECT role,content,created_at,request_id,
               CASE WHEN prompt_version='code-1' THEN 'code' ELSE 'discuss' END AS mode
        FROM tutoring_messages
        WHERE session_id=:sid AND kind='concept' ORDER BY id
    """), {"sid": sid}).mappings().all()


def recent_pairs(db, sid):
    rows = db.execute(text("""
        SELECT q.content, a.content FROM tutoring_messages q JOIN tutoring_messages a
        USING (session_id,request_id)
        WHERE q.session_id=:sid AND q.role='student' AND a.role='tutor'
          AND q.kind='concept' AND a.kind='concept'
          AND q.prompt_version IS DISTINCT FROM 'code-1'
          AND a.prompt_version IS DISTINCT FROM 'code-1'
        ORDER BY a.id DESC LIMIT 5
    """), {"sid": sid}).all()
    return [turn for q, a in reversed(rows) for turn in (("student", q), ("tutor", a))]


def saved(db, sid, key):
    return dict(db.execute(text("""
        SELECT role,content FROM tutoring_messages
        WHERE session_id=:sid AND request_id=:key AND kind='concept'
    """), {"sid": sid, "key": key}).all())


def saved_mode(db, sid, key):
    return db.scalar(text("""
        SELECT CASE WHEN prompt_version='code-1' THEN 'code' ELSE 'discuss' END
        FROM tutoring_messages WHERE session_id=:sid AND request_id=:key AND role='student'
    """), {"sid": sid, "key": key})


def begin_call(db, uid, sid, key, message, mode="discuss"):
    personal, total = db.execute(text("""
        SELECT count(*) FILTER (WHERE actor_user_id=:uid), count(*) FROM audit_events
        WHERE entity_type='tutor_model_call'
          AND created_at > statement_timestamp() - interval '1 minute'
    """), {"uid": uid}).one()
    if personal >= 8 or total >= 120:
        raise tutor.HintLimitExceeded
    db.execute(text("""
        INSERT INTO audit_events (actor_kind,actor_user_id,entity_type,action,changed_fields,created_at)
        VALUES ('user',:uid,'tutor_model_call','create','[]',clock_timestamp())
    """), {"uid": uid})
    db.execute(text("""
        INSERT INTO tutoring_messages (session_id,request_id,role,kind,content,prompt_version)
        VALUES (:sid,:key,'student','concept',:message,:version)
        ON CONFLICT (session_id,request_id,role) DO NOTHING
    """), {"sid": sid, "key": key, "message": message, "version": "code-1" if mode == "code" else "chat-1"})


def save_reply(db, uid, pid, sid, key, reply, model, mode="discuss"):
    lock(db)
    existing = saved(db, sid, key).get("tutor")
    if existing:
        return existing
    slot = tutor.next_quota_slot(db, uid, pid)
    mid = db.scalar(text("""
        INSERT INTO tutoring_messages (session_id,request_id,role,kind,content,model_key,prompt_version)
        VALUES (:sid,:key,'tutor','concept',:reply,:model,:version) RETURNING id
    """), {"sid": sid, "key": key, "reply": reply, "model": model,
           "version": "code-1" if mode == "code" else "chat-1"})
    db.execute(text("""
        INSERT INTO code_hint_usage (user_id,unit_id,quota_slot,tutor_message_id)
        VALUES (:uid,:pid,:slot,:mid)
    """), {"uid": uid, "pid": pid, "slot": slot, "mid": mid})
    return reply
