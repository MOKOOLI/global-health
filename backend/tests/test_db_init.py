from app import db


def test_postgres_init_db_never_executes_implicit_ddl(monkeypatch):
    calls = []
    monkeypatch.setattr(db, "_is_sqlite", False)
    monkeypatch.setattr(db.Base.metadata, "create_all", lambda engine: calls.append(engine))
    db.init_db()
    assert calls == []


def test_sqlite_init_db_keeps_local_development_bootstrap(monkeypatch):
    calls = []
    monkeypatch.setattr(db, "_is_sqlite", True)
    monkeypatch.setattr(db.Base.metadata, "create_all", lambda engine: calls.append(engine))
    db.init_db()
    assert calls == [db.engine]
