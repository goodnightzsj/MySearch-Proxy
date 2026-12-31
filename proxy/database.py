"""
SQLite 数据库管理
"""
import atexit
import json
import math
import os
import re
import secrets
import sqlite3
import threading
from contextlib import closing
from datetime import datetime, timedelta, timezone

DEFAULT_DB_PATH = os.path.join(os.path.dirname(__file__), "data", "proxy.db")
_thread_local = threading.local()
SUPPORTED_SERVICES = ("tavily", "firecrawl", "exa")
EXA_OPERATIONS = ("search", "contents")
TOKEN_SERVICES = SUPPORTED_SERVICES + ("mysearch",)
TOKEN_PREFIX = {
    "tavily": "tvly-",
    "firecrawl": "fctk-",
    "exa": "exat-",
    "mysearch": "mysp-",
}
KEY_PATTERNS = {
    "tavily": r"(tvly-[A-Za-z0-9\-_]{20,})",
    "firecrawl": r"(fc-[A-Za-z0-9\-_]{20,})",
    "exa": r"([0-9a-fA-F]{8}(?:-[0-9a-fA-F]{4}){3}-[0-9a-fA-F]{12})",
}

KEY_USAGE_COLUMNS = {
    "usage_key_used": "INTEGER",
    "usage_key_limit": "INTEGER",
    "usage_key_remaining": "INTEGER",
    "usage_account_plan": "TEXT DEFAULT ''",
    "usage_account_used": "INTEGER",
    "usage_account_limit": "INTEGER",
    "usage_account_remaining": "INTEGER",
    "usage_synced_at": "TEXT",
    "usage_sync_error": "TEXT DEFAULT ''",
    "disabled_reason": "TEXT DEFAULT ''",
    "disabled_detail": "TEXT DEFAULT ''",
    "disabled_at": "TEXT",
    "schedule_until": "TEXT",
    "blocked_operations": "TEXT NOT NULL DEFAULT '{}'",
}

#: 失败诊断列。`success` 只有布尔，出事后无法回答"为什么失败"——而
#: `classify_upstream_key_failure()` 每次都已经算出了失败种类，只是没落库。
#: `failure_reason` 存失败种类（或网络层异常类名），`upstream_status` 存上游
#: HTTP 状态码。**只存分类结果与类名，不存异常原文**：异常消息里含带 key 的
#: 上游 URL（tavily 的 key 在 query 里），落库即泄露。
USAGE_LOG_COLUMNS = {
    "failure_reason": "TEXT DEFAULT ''",
    "upstream_status": "INTEGER",
}


def normalize_service(service):
    service = (service or "tavily").strip().lower()
    if service not in SUPPORTED_SERVICES:
        raise ValueError(f"unsupported service: {service}")
    return service


def normalize_token_service(service):
    service = (service or "tavily").strip().lower()
    if service not in TOKEN_SERVICES:
        raise ValueError(f"unsupported token service: {service}")
    return service


def get_db_path():
    configured = (os.environ.get("MYSEARCH_PROXY_DB_PATH") or "").strip()
    return configured or DEFAULT_DB_PATH


def create_db_backup(prefix="proxy-manual"):
    """在线备份当前 SQLite 到 <db 目录>/backups/<prefix>-<UTC>.db，返回备份条目（不含路径）。"""
    db_path = get_db_path()
    backup_dir = os.path.join(os.path.dirname(db_path), "backups")
    os.makedirs(backup_dir, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%d-%H%M%S")
    name = f"{prefix}-{stamp}.db"
    suffix = 2
    while os.path.exists(os.path.join(backup_dir, name)):
        name = f"{prefix}-{stamp}-{suffix}.db"
        suffix += 1
    target = os.path.join(backup_dir, name)
    try:
        with closing(sqlite3.connect(db_path)) as source, closing(sqlite3.connect(target)) as dest:
            source.backup(dest)
        with closing(sqlite3.connect(target)) as check:
            integrity = check.execute("PRAGMA integrity_check").fetchone()[0]
        if integrity != "ok":
            raise sqlite3.DatabaseError(f"integrity check failed: {integrity}")
    except Exception:
        try:
            os.remove(target)
        except OSError:
            pass
        raise
    stat = os.stat(target)
    return {
        "name": name,
        "size_bytes": stat.st_size,
        "created_at": datetime.fromtimestamp(stat.st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }


def prune_db_backups(keep=30):
    """删除 backups 目录中除最近 keep 个 .db 外的旧备份（含 -wal/-shm 旁文件），返回删除统计。"""
    if isinstance(keep, bool) or not isinstance(keep, int) or keep < 1:
        raise ValueError("keep must be a positive integer")
    db_path = get_db_path()
    backup_dir = os.path.join(os.path.dirname(db_path), "backups")
    if not os.path.isdir(backup_dir):
        return {"removed": 0, "freed_bytes": 0, "kept": 0, "remaining": 0, "failed": 0}
    entries = []
    for entry in os.scandir(backup_dir):
        try:
            if entry.is_file() and entry.name.endswith(".db"):
                stat = entry.stat()
                entries.append((stat.st_mtime, entry.name, stat.st_size))
        except OSError:
            continue
    entries.sort(key=lambda item: (item[0], item[1]), reverse=True)
    removed = 0
    freed_bytes = 0
    failed = 0
    for _, name, size in entries[keep:]:
        try:
            os.remove(os.path.join(backup_dir, name))
        except OSError:
            failed += 1
            continue
        for suffix in ("-wal", "-shm"):
            try:
                os.remove(os.path.join(backup_dir, name + suffix))
            except OSError:
                pass
        removed += 1
        freed_bytes += size
    return {
        "removed": removed,
        "freed_bytes": freed_bytes,
        "kept": min(keep, len(entries)),
        "remaining": len(entries) - removed,
        "failed": failed,
    }


def get_conn():
    conn = getattr(_thread_local, "conn", None)
    if conn is not None:
        try:
            conn.execute("SELECT 1")
            return conn
        except sqlite3.Error:
            _thread_local.conn = None
    db_path = get_db_path()
    os.makedirs(os.path.dirname(db_path), exist_ok=True)
    conn = sqlite3.connect(db_path, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode=WAL")
    _thread_local.conn = conn
    return conn


def close_conn():
    conn = getattr(_thread_local, "conn", None)
    if conn is not None:
        try:
            conn.close()
        except sqlite3.Error:
            pass
        _thread_local.conn = None


atexit.register(close_conn)


def init_db():
    conn = get_conn()
    conn.executescript("""
        CREATE TABLE IF NOT EXISTS api_keys (
            id INTEGER PRIMARY KEY,
            service TEXT NOT NULL DEFAULT 'tavily',
            key TEXT NOT NULL,
            email TEXT,
            active INTEGER DEFAULT 1,
            total_used INTEGER DEFAULT 0,
            total_failed INTEGER DEFAULT 0,
            consecutive_fails INTEGER DEFAULT 0,
            last_used_at TEXT,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(service, key)
        );

        CREATE TABLE IF NOT EXISTS tokens (
            id INTEGER PRIMARY KEY,
            service TEXT NOT NULL DEFAULT 'tavily',
            token TEXT UNIQUE NOT NULL,
            name TEXT DEFAULT '',
            hourly_limit INTEGER DEFAULT 0,
            daily_limit INTEGER DEFAULT 0,
            monthly_limit INTEGER DEFAULT 0,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS usage_logs (
            id INTEGER PRIMARY KEY,
            service TEXT NOT NULL DEFAULT 'tavily',
            token_id INTEGER,
            api_key_id INTEGER,
            endpoint TEXT,
            success INTEGER,
            latency_ms INTEGER,
            created_at TEXT DEFAULT CURRENT_TIMESTAMP,
            failure_reason TEXT DEFAULT '',
            upstream_status INTEGER
        );

        CREATE INDEX IF NOT EXISTS idx_usage_created ON usage_logs(created_at);
        CREATE INDEX IF NOT EXISTS idx_usage_token ON usage_logs(token_id);

        CREATE TABLE IF NOT EXISTS settings (
            key TEXT PRIMARY KEY,
            value TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS admin_events (
            id INTEGER PRIMARY KEY,
            created_at TEXT NOT NULL,
            action TEXT NOT NULL,
            target TEXT NOT NULL DEFAULT '',
            detail TEXT NOT NULL DEFAULT ''
        );

        CREATE TABLE IF NOT EXISTS tool_requests (
            id INTEGER PRIMARY KEY,
            token_id INTEGER NOT NULL,
            request_id TEXT NOT NULL,
            tool TEXT NOT NULL,
            outcome TEXT NOT NULL,
            started_at TEXT NOT NULL,
            elapsed_ms INTEGER NOT NULL CHECK(elapsed_ms >= 0),
            failure_reason TEXT NOT NULL DEFAULT '',
            cache_hit INTEGER,
            report_json TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
            UNIQUE(token_id, request_id)
        );
        CREATE INDEX IF NOT EXISTS idx_tool_requests_created ON tool_requests(created_at);

        CREATE TABLE IF NOT EXISTS request_attempts (
            id INTEGER PRIMARY KEY,
            token_id INTEGER,
            request_id TEXT,
            call_id TEXT,
            provider TEXT NOT NULL,
            operation TEXT NOT NULL,
            phase TEXT NOT NULL,
            started_at TEXT NOT NULL,
            elapsed_ms INTEGER NOT NULL CHECK(elapsed_ms >= 0),
            status_code INTEGER,
            outcome TEXT NOT NULL,
            failure_reason TEXT NOT NULL DEFAULT '',
            upstream_request_id TEXT NOT NULL DEFAULT '',
            usage_json TEXT NOT NULL,
            created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );
        CREATE INDEX IF NOT EXISTS idx_attempts_created ON request_attempts(created_at);
        CREATE INDEX IF NOT EXISTS idx_attempts_request ON request_attempts(token_id, request_id, call_id);
        CREATE INDEX IF NOT EXISTS idx_attempts_provider_created ON request_attempts(provider, created_at);
    """)
    _ensure_service_columns(conn)
    _ensure_usage_columns(conn)
    _ensure_usage_log_columns(conn)
    _ensure_provider_scoped_key_uniqueness(conn)
    _label_legacy_disabled_keys(conn)
    # 当前产品策略：关闭 token 级调用限流，统一把历史限额字段归零。
    conn.execute(
        """
        UPDATE tokens
        SET hourly_limit = 0,
            daily_limit = 0,
            monthly_limit = 0
        WHERE hourly_limit != 0 OR daily_limit != 0 OR monthly_limit != 0
        """
    )
    conn.execute("CREATE INDEX IF NOT EXISTS idx_usage_service_created ON usage_logs(service, created_at)")
    # 必须放在 _ensure_provider_scoped_key_uniqueness 之后：该迁移会重建 api_keys，
    # 先建的索引会随旧表一起被 DROP。取 key 热路径按 (service, active, schedule_until) 过滤，
    # 覆盖索引可免回表。
    conn.execute(
        "CREATE INDEX IF NOT EXISTS idx_api_keys_schedule ON api_keys(service, active, schedule_until)"
    )
    conn.commit()
    pass  # connection reused via thread-local


_VALID_TABLES = frozenset({"api_keys", "tokens", "usage_logs", "settings"})


def _table_columns(conn, table_name):
    if table_name not in _VALID_TABLES:
        raise ValueError(f"invalid table name: {table_name}")
    rows = conn.execute(f"PRAGMA table_info({table_name})").fetchall()
    return {row["name"] for row in rows}


def _ensure_service_columns(conn):
    service_columns = {
        "api_keys": "TEXT NOT NULL DEFAULT 'tavily'",
        "tokens": "TEXT NOT NULL DEFAULT 'tavily'",
        "usage_logs": "TEXT NOT NULL DEFAULT 'tavily'",
    }
    for table_name, definition in service_columns.items():
        existing = _table_columns(conn, table_name)
        if "service" not in existing:
            conn.execute(f"ALTER TABLE {table_name} ADD COLUMN service {definition}")


def _ensure_usage_columns(conn):
    existing = _table_columns(conn, "api_keys")
    for name, definition in KEY_USAGE_COLUMNS.items():
        if name not in existing:
            conn.execute(f"ALTER TABLE api_keys ADD COLUMN {name} {definition}")


def _ensure_usage_log_columns(conn):
    existing = _table_columns(conn, "usage_logs")
    for name, definition in USAGE_LOG_COLUMNS.items():
        if name not in existing:
            conn.execute(f"ALTER TABLE usage_logs ADD COLUMN {name} {definition}")


def _unique_index_columns(conn, table_name):
    indexes = conn.execute(f"PRAGMA index_list({table_name})").fetchall()
    unique_columns = []
    for index in indexes:
        if not index["unique"]:
            continue
        columns = conn.execute(f"PRAGMA index_info({index['name']})").fetchall()
        unique_columns.append(tuple(column["name"] for column in columns))
    return unique_columns


def _ensure_provider_scoped_key_uniqueness(conn):
    unique_columns = _unique_index_columns(conn, "api_keys")
    if ("service", "key") in unique_columns and ("key",) not in unique_columns:
        return

    columns = [row["name"] for row in conn.execute("PRAGMA table_info(api_keys)")]
    quoted_columns = ", ".join(f'"{column}"' for column in columns)
    conn.execute("SAVEPOINT migrate_api_keys_provider_scope")
    try:
        conn.execute("ALTER TABLE api_keys RENAME TO api_keys_legacy")
        conn.execute(
            """
            CREATE TABLE api_keys (
                id INTEGER PRIMARY KEY,
                service TEXT NOT NULL DEFAULT 'tavily',
                key TEXT NOT NULL,
                email TEXT,
                active INTEGER DEFAULT 1,
                total_used INTEGER DEFAULT 0,
                total_failed INTEGER DEFAULT 0,
                consecutive_fails INTEGER DEFAULT 0,
                last_used_at TEXT,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP,
                usage_key_used INTEGER,
                usage_key_limit INTEGER,
                usage_key_remaining INTEGER,
                usage_account_plan TEXT DEFAULT '',
                usage_account_used INTEGER,
                usage_account_limit INTEGER,
                usage_account_remaining INTEGER,
                usage_synced_at TEXT,
                usage_sync_error TEXT DEFAULT '',
                disabled_reason TEXT DEFAULT '',
                disabled_detail TEXT DEFAULT '',
                disabled_at TEXT,
                schedule_until TEXT,
                blocked_operations TEXT NOT NULL DEFAULT '{}',
                UNIQUE(service, key)
            )
            """
        )
        conn.execute(
            f"INSERT INTO api_keys ({quoted_columns}) SELECT {quoted_columns} FROM api_keys_legacy"
        )
        conn.execute("DROP TABLE api_keys_legacy")
        conn.execute("RELEASE SAVEPOINT migrate_api_keys_provider_scope")
    except Exception:
        conn.execute("ROLLBACK TO SAVEPOINT migrate_api_keys_provider_scope")
        conn.execute("RELEASE SAVEPOINT migrate_api_keys_provider_scope")
        raise


def _label_legacy_disabled_keys(conn):
    conn.execute(
        """
        UPDATE api_keys
        SET disabled_reason = 'legacy_failure_threshold',
            disabled_detail = 'disabled by the legacy consecutive failure threshold'
        WHERE active = 0
          AND COALESCE(disabled_reason, '') = ''
          AND disabled_at IS NULL
          AND consecutive_fails >= 3
        """
    )
    conn.execute(
        """
        UPDATE api_keys
        SET disabled_reason = 'manual',
            disabled_detail = 'manual disable migrated from the legacy key state'
        WHERE active = 0
          AND COALESCE(disabled_reason, '') = ''
          AND disabled_at IS NULL
        """
    )


def _service_where(service, normalizer=normalize_service):
    if not service:
        return "", []
    return " WHERE service = ?", [normalizer(service)]


def _query_all(conn, table_name, service=None):
    if table_name not in _VALID_TABLES:
        raise ValueError(f"invalid table name: {table_name}")
    where_sql, params = _service_where(service)
    return conn.execute(f"SELECT * FROM {table_name}{where_sql} ORDER BY id", params).fetchall()


# ═══ Settings ═══

def get_setting(key, default=None):
    conn = get_conn()
    try:
        row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return row["value"] if row else default
    finally:
        pass  # connection reused via thread-local


def set_setting(key, value):
    conn = get_conn()
    try:
        conn.execute("INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", (key, value))
        conn.commit()
    finally:
        pass  # connection reused via thread-local


def set_settings(values, expected=None):
    """原子发布一组设置（模型主备与评测证据必须属于同一轮）。"""
    with get_conn() as conn:
        conn.execute("BEGIN IMMEDIATE")
        if expected is not None:
            for key, value in expected.items():
                row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
                if (row["value"] if row else None) != value:
                    return False
        conn.executemany(
            "INSERT OR REPLACE INTO settings (key, value) VALUES (?, ?)", values.items()
        )
    return True


# ═══ API Keys ═══

def add_key(key, email="", service="tavily"):
    service = normalize_service(service)
    conn = get_conn()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO api_keys (service, key, email) VALUES (?, ?, ?)",
            (service, key, email),
        )
        conn.commit()
        return conn.execute(
            "SELECT * FROM api_keys WHERE service = ? AND key = ?",
            (service, key),
        ).fetchone()
    finally:
        pass  # connection reused via thread-local


def get_all_keys(service=None):
    conn = get_conn()
    try:
        return _query_all(conn, "api_keys", service)
    finally:
        pass  # connection reused via thread-local


def get_key_by_id(key_id):
    conn = get_conn()
    try:
        return conn.execute("SELECT * FROM api_keys WHERE id = ?", (key_id,)).fetchone()
    finally:
        pass  # connection reused via thread-local


def get_token_by_id(token_id):
    conn = get_conn()
    try:
        return conn.execute("SELECT * FROM tokens WHERE id = ?", (token_id,)).fetchone()
    finally:
        pass  # connection reused via thread-local


def update_key_email(key_id, email):
    conn = get_conn()
    try:
        conn.execute("UPDATE api_keys SET email = ? WHERE id = ?", (email, key_id))
        conn.commit()
        return conn.execute("SELECT * FROM api_keys WHERE id = ?", (key_id,)).fetchone()
    finally:
        pass  # connection reused via thread-local


def update_token_name(token_id, name):
    conn = get_conn()
    try:
        conn.execute("UPDATE tokens SET name = ? WHERE id = ?", (name, token_id))
        conn.commit()
        return conn.execute("SELECT * FROM tokens WHERE id = ?", (token_id,)).fetchone()
    finally:
        pass  # connection reused via thread-local


def get_active_keys(service=None):
    conn = get_conn()
    try:
        where_sql, params = _service_where(service)
        sql = f"SELECT * FROM api_keys{where_sql}"
        if where_sql:
            sql += " AND active = 1"
        else:
            sql += " WHERE active = 1"
        sql += " AND (schedule_until IS NULL OR schedule_until <= ?)"
        params.append(datetime.now(timezone.utc).isoformat())
        sql += " ORDER BY id"
        return conn.execute(sql, params).fetchall()
    finally:
        pass  # connection reused via thread-local


def key_blocked_operations(key):
    """Decode the persisted operation restrictions, or reuse an API row's mapping."""
    value = key.get("blocked_operations", "{}")
    return json.loads(value) if isinstance(value, str) else value


def key_supports_operation(key, operation=None):
    """Without a requested operation, retain keys usable by any Exa endpoint."""
    blocked = key_blocked_operations(key)
    if operation:
        return operation not in blocked
    return any(item not in blocked for item in EXA_OPERATIONS)


def get_next_key_schedule_delay(service=None, *, operation=None):
    """Return seconds until the next temporarily cooled key becomes schedulable."""
    if operation is not None and (service != "exa" or operation not in EXA_OPERATIONS):
        raise ValueError("unsupported key operation")
    conn = get_conn()
    try:
        where_sql, params = _service_where(service)
        now = datetime.now(timezone.utc)
        sql = f"SELECT MIN(schedule_until) AS next_at FROM api_keys{where_sql}"
        if where_sql:
            sql += " AND active = 1 AND schedule_until > ?"
        else:
            sql += " WHERE active = 1 AND schedule_until > ?"
        params.append(now.isoformat())
        if operation is not None:
            sql += " AND json_extract(blocked_operations, ?) IS NULL"
            params.append(f"$.{operation}")
        row = conn.execute(sql, params).fetchone()
        raw_next = str((row["next_at"] if row else "") or "").strip()
        if not raw_next:
            return None
        next_at = datetime.fromisoformat(raw_next)
        if next_at.tzinfo is None:
            next_at = next_at.replace(tzinfo=timezone.utc)
        return max(0.0, (next_at - now).total_seconds())
    except (TypeError, ValueError):
        return None
    finally:
        pass  # connection reused via thread-local


def normalize_retry_after_seconds(value, default=60):
    try:
        numeric = float(value)
        if not math.isfinite(numeric):
            raise ValueError("retry delay must be finite")
        return max(1, min(86400, math.ceil(numeric)))
    except (TypeError, ValueError, OverflowError):
        return max(1, min(86400, int(default)))


def update_key_usage(
    key_id,
    success,
    *,
    failure_kind="",
    failure_detail="",
    retry_after_seconds=None,
    operation=None,
):
    conn = get_conn()
    try:
        normalized_kind = (failure_kind or "").strip().lower()
        if normalized_kind == "team_blocked":
            row = conn.execute("SELECT service FROM api_keys WHERE id = ?", (key_id,)).fetchone()
            if success or operation not in EXA_OPERATIONS or row is None or row["service"] != "exa":
                raise ValueError("team_blocked requires a failed Exa operation")
        now = datetime.now(timezone.utc).isoformat()
        if success:
            conn.execute(
                """
                UPDATE api_keys
                SET total_used = total_used + 1,
                    consecutive_fails = 0,
                    last_used_at = ?,
                    disabled_reason = CASE
                        WHEN active = 1 AND (schedule_until IS NULL OR schedule_until <= ?)
                        THEN '' ELSE disabled_reason END,
                    disabled_detail = CASE
                        WHEN active = 1 AND (schedule_until IS NULL OR schedule_until <= ?)
                        THEN '' ELSE disabled_detail END,
                    schedule_until = CASE
                        WHEN active = 1 AND schedule_until IS NOT NULL AND schedule_until <= ?
                        THEN NULL ELSE schedule_until END,
                    disabled_at = CASE
                        WHEN active = 1 AND (schedule_until IS NULL OR schedule_until <= ?)
                        THEN NULL ELSE disabled_at END
                WHERE id = ?
                """,
                (now, now, now, now, now, key_id),
            )
        else:
            normalized_detail = " ".join(str(failure_detail or "").split())[:500]
            conn.execute(
                "UPDATE api_keys SET total_failed = total_failed + 1, consecutive_fails = consecutive_fails + 1, last_used_at = ? WHERE id = ?",
                (now, key_id),
            )
            if normalized_kind == "team_blocked":
                # Merge in SQL: overlapping search/contents failures must both survive.
                conn.execute(
                    """UPDATE api_keys SET blocked_operations = json_set(blocked_operations, ?, json(?))
                       WHERE id = ? AND active = 1""",
                    (f"$.{operation}", json.dumps({
                        "reason": normalized_kind, "detail": normalized_detail, "blocked_at": now,
                    }), key_id),
                )
            elif normalized_kind == "rate_limited":
                cooldown_seconds = normalize_retry_after_seconds(retry_after_seconds)
                schedule_until = (
                    datetime.now(timezone.utc) + timedelta(seconds=cooldown_seconds)
                ).isoformat()
                conn.execute(
                    """
                    UPDATE api_keys
                    SET disabled_reason = ?,
                        disabled_detail = ?,
                        disabled_at = ?,
                        schedule_until = CASE
                            WHEN schedule_until IS NULL OR schedule_until < ?
                            THEN ? ELSE schedule_until END
                    WHERE id = ? AND active = 1
                    """,
                    (
                        normalized_kind,
                        normalized_detail,
                        now,
                        schedule_until,
                        schedule_until,
                        key_id,
                    ),
                )
            elif normalized_kind:
                # A late quota failure must not turn a manual/auth/account
                # suspension into one that a later usage sync may auto-resume.
                conn.execute(
                    """
                    UPDATE api_keys
                    SET active = 0,
                        disabled_reason = ?,
                        disabled_detail = ?,
                        disabled_at = ?,
                        schedule_until = NULL
                    WHERE id = ?
                      AND (active = 1 OR disabled_reason IN ('quota_exhausted', 'pay_as_you_go_limit'))
                    """,
                    (normalized_kind, normalized_detail, now, key_id),
                )
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        pass  # connection reused via thread-local


def toggle_key(key_id, active):
    conn = get_conn()
    try:
        if active:
            conn.execute(
                """
                UPDATE api_keys
                SET active = 1,
                    consecutive_fails = 0,
                    disabled_reason = '',
                    disabled_detail = '',
                    disabled_at = NULL,
                    schedule_until = NULL,
                    blocked_operations = '{}'
                WHERE id = ?
                """,
                (key_id,),
            )
        else:
            now = datetime.now(timezone.utc).isoformat()
            conn.execute(
                """
                UPDATE api_keys
                SET active = 0,
                    consecutive_fails = 0,
                    disabled_reason = 'manual',
                    disabled_detail = '',
                    disabled_at = ?,
                    schedule_until = NULL
                WHERE id = ?
                """,
                (now, key_id),
            )
        conn.commit()
    finally:
        pass  # connection reused via thread-local


def delete_key(key_id):
    conn = get_conn()
    try:
        conn.execute("DELETE FROM api_keys WHERE id = ?", (key_id,))
        conn.commit()
    finally:
        pass  # connection reused via thread-local


def toggle_keys_bulk(ids, active, service):
    if not ids:
        return 0
    placeholders = ",".join("?" for _ in ids)
    params = list(ids) + [service]
    conn = get_conn()
    try:
        if active:
            cursor = conn.execute(
                f"""
                UPDATE api_keys
                SET active = 1,
                    consecutive_fails = 0,
                    disabled_reason = '',
                    disabled_detail = '',
                    disabled_at = NULL,
                    schedule_until = NULL,
                    blocked_operations = '{{}}'
                WHERE id IN ({placeholders}) AND service = ?
                """,
                params,
            )
        else:
            now = datetime.now(timezone.utc).isoformat()
            cursor = conn.execute(
                f"""
                UPDATE api_keys
                SET active = 0,
                    consecutive_fails = 0,
                    disabled_reason = 'manual',
                    disabled_detail = '',
                    disabled_at = ?,
                    schedule_until = NULL
                WHERE id IN ({placeholders}) AND service = ?
                """,
                [now] + params,
            )
        conn.commit()
        return cursor.rowcount
    finally:
        pass  # connection reused via thread-local


MAX_ADMIN_EVENTS = 1000


def record_admin_event(action, target="", detail=""):
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO admin_events (created_at, action, target, detail) VALUES (?, ?, ?, ?)",
            (
                datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                str(action or "")[:80],
                str(target or "")[:200],
                str(detail or "")[:500],
            ),
        )
        # 只保留最近 MAX_ADMIN_EVENTS 条，避免审计表无限增长。
        conn.execute(
            "DELETE FROM admin_events WHERE id < (SELECT COALESCE(MAX(id), 0) FROM admin_events) - ?",
            (MAX_ADMIN_EVENTS - 1,),
        )
        conn.commit()
    finally:
        pass  # connection reused via thread-local


ADMIN_EVENT_CATEGORIES = ("key", "token", "settings", "system")


def _admin_events_where(target=None, hours=None, category=None):
    clauses = []
    params = []
    if target:
        clauses.append("target = ?")
        params.append(str(target))
    try:
        hours_value = int(hours) if hours is not None else 0
    except (TypeError, ValueError):
        hours_value = 0
    if hours_value > 0:
        since = (datetime.now(timezone.utc) - timedelta(hours=hours_value)).strftime("%Y-%m-%dT%H:%M:%SZ")
        clauses.append("created_at >= ?")
        params.append(since)
    category_value = str(category or "").strip().lower()
    if category_value in ("key", "token", "settings"):
        clauses.append("action LIKE ?")
        params.append(f"{category_value}.%")
    elif category_value == "system":
        clauses.append("action NOT LIKE 'key.%' AND action NOT LIKE 'token.%' AND action NOT LIKE 'settings.%'")
    where = f" WHERE {' AND '.join(clauses)}" if clauses else ""
    return where, params


def get_admin_events(limit=50, target=None, offset=0, hours=None, category=None):
    try:
        limit = int(limit)
    except (TypeError, ValueError):
        limit = 50
    limit = max(1, min(limit, 200))
    try:
        offset = int(offset)
    except (TypeError, ValueError):
        offset = 0
    offset = max(0, offset)
    where, params = _admin_events_where(target, hours, category)
    conn = get_conn()
    rows = conn.execute(
        f"SELECT id, created_at, action, target, detail FROM admin_events{where} ORDER BY id DESC LIMIT ? OFFSET ?",
        (*params, limit, offset),
    ).fetchall()
    return [dict(row) for row in rows]


def count_admin_events(target=None, hours=None, category=None):
    where, params = _admin_events_where(target, hours, category)
    conn = get_conn()
    row = conn.execute(f"SELECT COUNT(*) FROM admin_events{where}", params).fetchone()
    return int(row[0] or 0)


def delete_keys_bulk(ids, service):
    if not ids:
        return 0
    placeholders = ",".join("?" for _ in ids)
    conn = get_conn()
    try:
        cursor = conn.execute(
            f"DELETE FROM api_keys WHERE id IN ({placeholders}) AND service = ?",
            [*ids, service],
        )
        conn.commit()
        return cursor.rowcount
    finally:
        pass  # connection reused via thread-local


def _normalize_ingested_key(key, service):
    if not isinstance(key, str):
        raise ValueError("key must be a string")
    normalized = key.strip()
    if not normalized:
        raise ValueError(f"invalid {service} API key")
    for known_service, pattern in KEY_PATTERNS.items():
        if known_service != service and re.fullmatch(pattern, normalized):
            raise ValueError(f"invalid {service} API key")
    # Keep the original single-key API compatible with opaque gateway credentials;
    # batch imports remain format-filtered by ingest_keys_from_text().
    return normalized


def ingest_key(key, email="", service="tavily", *, reactivate=False):
    service = normalize_service(service)
    normalized_key = _normalize_ingested_key(key, service)
    if email is None:
        normalized_email = ""
    elif isinstance(email, str):
        normalized_email = email.strip()
    else:
        raise ValueError("email must be a string")

    conn = get_conn()
    cursor = conn.execute(
        "INSERT OR IGNORE INTO api_keys (service, key, email) VALUES (?, ?, ?)",
        (service, normalized_key, normalized_email),
    )
    conn.commit()
    if cursor.rowcount == 1:
        return {
            "id": cursor.lastrowid,
            "status": "inserted",
            "inserted": True,
            "reactivated": False,
            "metadata_updated": False,
        }

    row = conn.execute(
        "SELECT * FROM api_keys WHERE service = ? AND key = ?",
        (service, normalized_key),
    ).fetchone()
    if row is None:
        raise sqlite3.IntegrityError("key ingestion conflict did not resolve to an existing row")
    row = dict(row)
    disabled_reason = str(row.get("disabled_reason") or "").strip()
    is_legacy_disabled = not row["active"] and disabled_reason in {
        "",
        "legacy_failure_threshold",
    }
    should_reactivate = bool(reactivate) and (
        not row["active"] or disabled_reason or row.get("schedule_until") or key_blocked_operations(row)
    )
    should_reactivate = should_reactivate or is_legacy_disabled
    metadata_updated = bool(normalized_email and normalized_email != (row.get("email") or ""))

    updates = []
    params = []
    if metadata_updated:
        updates.append("email = ?")
        params.append(normalized_email)
    if should_reactivate:
        updates.extend(
            [
                "active = 1",
                "consecutive_fails = 0",
                "disabled_reason = ''",
                "disabled_detail = ''",
                "disabled_at = NULL",
                "schedule_until = NULL",
                "blocked_operations = '{}'",
            ]
        )
    if updates:
        params.extend([service, normalized_key])
        conn.execute(
            f"UPDATE api_keys SET {', '.join(updates)} WHERE service = ? AND key = ?",
            params,
        )
        conn.commit()

    if should_reactivate:
        status = "reactivated"
    elif not row["active"]:
        status = "disabled"
    else:
        status = "duplicate"
    return {
        "id": row["id"],
        "status": status,
        "inserted": False,
        "reactivated": should_reactivate,
        "metadata_updated": metadata_updated,
    }


def ingest_keys_from_text(text, service="tavily", *, reactivate=False):
    if not isinstance(text, str):
        raise ValueError("file must be a string")
    service = normalize_service(service)
    pattern = KEY_PATTERNS[service]
    summary = {
        "received": 0,
        "parsed": 0,
        "inserted": 0,
        "reactivated": 0,
        "duplicates": 0,
        "disabled": 0,
        "invalid": 0,
        "metadata_updated": 0,
        "imported": 0,
    }
    for raw_line in text.splitlines():
        line = raw_line.strip()
        if not line:
            continue
        summary["received"] += 1
        match = re.search(pattern, line)
        if not match:
            summary["invalid"] += 1
            continue
        summary["parsed"] += 1
        parts = line.split(",")
        email = parts[0].strip() if len(parts) >= 2 else ""
        result = ingest_key(
            match.group(1),
            email,
            service,
            reactivate=reactivate,
        )
        status_field = "duplicates" if result["status"] == "duplicate" else result["status"]
        summary[status_field] += 1
        if result["metadata_updated"]:
            summary["metadata_updated"] += 1
    summary["imported"] = summary["inserted"] + summary["reactivated"]
    return summary


def update_key_remote_usage(
    key_id,
    *,
    key_used=None,
    key_limit=None,
    key_remaining=None,
    account_plan="",
    account_used=None,
    account_limit=None,
    account_remaining=None,
    synced_at=None,
    sync_started_at=None,
):
    conn = get_conn()
    try:
        observed_after = sync_started_at or synced_at or datetime.now(timezone.utc).isoformat()
        conn.execute(
            """
            UPDATE api_keys
            SET usage_key_used = ?,
                usage_key_limit = ?,
                usage_key_remaining = ?,
                usage_account_plan = ?,
                usage_account_used = ?,
                usage_account_limit = ?,
                usage_account_remaining = ?,
                usage_synced_at = ?,
                usage_sync_error = ''
            WHERE id = ?
            """,
            (
                key_used,
                key_limit,
                key_remaining,
                account_plan or "",
                account_used,
                account_limit,
                account_remaining,
                synced_at or datetime.now(timezone.utc).isoformat(),
                key_id,
            ),
        )
        quota_exhausted = any(
            value is not None and int(value) <= 0
            for value in (key_remaining, account_remaining)
        )
        if quota_exhausted:
            now = synced_at or datetime.now(timezone.utc).isoformat()
            conn.execute(
                """
                UPDATE api_keys
                SET active = 0,
                    disabled_reason = 'quota_exhausted',
                    disabled_detail = 'provider usage sync reported no remaining quota',
                    disabled_at = ?,
                    schedule_until = NULL
                WHERE id = ?
                  AND (active = 1 OR disabled_reason = 'quota_exhausted')
                """,
                (now, key_id),
            )
        elif account_remaining is not None and account_remaining > 0:
            # Only authoritative, post-disable quota observations may recover a
            # quota suspension. Manual/auth/verification states remain untouched.
            conn.execute(
                """
                UPDATE api_keys
                SET active = 1, consecutive_fails = 0,
                    disabled_reason = '', disabled_detail = '',
                    disabled_at = NULL, schedule_until = NULL
                WHERE id = ? AND active = 0
                  AND disabled_reason IN ('quota_exhausted', 'pay_as_you_go_limit')
                  AND disabled_at IS NOT NULL AND disabled_at <= ?
                  AND (service = 'firecrawl' OR (service = 'tavily' AND ? > 0))
                """,
                (key_id, observed_after, key_remaining),
            )
        conn.commit()
    finally:
        pass  # connection reused via thread-local


def update_key_remote_usage_error(key_id, error_message):
    conn = get_conn()
    try:
        row = conn.execute("SELECT key FROM api_keys WHERE id = ?", (key_id,)).fetchone()
        safe_error = str(error_message or "").strip()
        if row and row["key"]:
            safe_error = safe_error.replace(str(row["key"]), "<redacted>")
        conn.execute(
            "UPDATE api_keys SET usage_sync_error = ? WHERE id = ?",
            (safe_error[:200], key_id),
        )
        conn.commit()
    finally:
        pass  # connection reused via thread-local


# ═══ Tokens ═══

def create_token(name="", service="tavily"):
    service = normalize_token_service(service)
    token = TOKEN_PREFIX[service] + secrets.token_urlsafe(24)
    conn = get_conn()
    try:
        conn.execute(
            "INSERT INTO tokens (service, token, name) VALUES (?, ?, ?)",
            (service, token, name),
        )
        conn.commit()
        return conn.execute("SELECT * FROM tokens WHERE token = ?", (token,)).fetchone()
    finally:
        pass  # connection reused via thread-local


def get_all_tokens(service=None):
    conn = get_conn()
    try:
        where_sql, params = _service_where(service, normalize_token_service)
        return conn.execute(f"SELECT * FROM tokens{where_sql} ORDER BY id", params).fetchall()
    finally:
        pass  # connection reused via thread-local


def get_token_by_value(token_value):
    conn = get_conn()
    try:
        return conn.execute("SELECT * FROM tokens WHERE token = ?", (token_value,)).fetchone()
    finally:
        pass  # connection reused via thread-local


def get_token_by_name(name, service="tavily"):
    service = normalize_token_service(service)
    conn = get_conn()
    try:
        return conn.execute(
            "SELECT * FROM tokens WHERE service = ? AND name = ? ORDER BY id LIMIT 1",
            (service, name),
        ).fetchone()
    finally:
        pass  # connection reused via thread-local


def delete_token(token_id):
    conn = get_conn()
    try:
        conn.execute("DELETE FROM tokens WHERE id = ?", (token_id,))
        conn.commit()
    finally:
        pass  # connection reused via thread-local


# ═══ Usage Logs ═══

def log_usage(
    token_id,
    api_key_id,
    endpoint,
    success,
    latency_ms,
    service="tavily",
    *,
    failure_reason="",
    upstream_status=None,
):
    service = normalize_token_service(service)
    conn = get_conn()
    try:
        conn.execute(
            """
            INSERT INTO usage_logs
                (service, token_id, api_key_id, endpoint, success, latency_ms, failure_reason, upstream_status)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (
                service,
                token_id,
                api_key_id,
                endpoint,
                success,
                latency_ms,
                (failure_reason or "")[:120],
                upstream_status,
            ),
        )
        conn.commit()
    finally:
        pass  # connection reused via thread-local


def save_tool_request(token_id, report):
    """A terminal report is immutable; repeated identical delivery is accepted."""
    encoded = json.dumps(report, sort_keys=True, separators=(",", ":"), allow_nan=False)
    conn = get_conn()
    with conn:
        cursor = conn.execute(
            "INSERT INTO tool_requests (token_id, request_id, tool, outcome, started_at, elapsed_ms, "
            "failure_reason, cache_hit, report_json) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?) "
            "ON CONFLICT(token_id, request_id) DO NOTHING",
            (token_id, report["request_id"], report["tool"], report["outcome"], report["started_at"],
             report["elapsed_ms"], report["failure_reason"], report["cache_hit"], encoded),
        )
        stored = conn.execute(
            "SELECT report_json FROM tool_requests WHERE token_id = ? AND request_id = ?",
            (token_id, report["request_id"]),
        ).fetchone()
        if stored["report_json"] != encoded:
            raise ValueError("diagnostic_report_conflict")
        return cursor.rowcount == 1


def save_request_attempts(attempts):
    if not attempts:
        return
    conn = get_conn()
    with conn:
        conn.executemany(
            "INSERT INTO request_attempts (token_id, request_id, call_id, provider, operation, phase, "
            "started_at, elapsed_ms, status_code, outcome, failure_reason, upstream_request_id, usage_json) "
            "VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
            [(row["token_id"], row["request_id"], row["call_id"], row["provider"], row["operation"], row["phase"],
              row["started_at"], row["elapsed_ms"], row["status_code"], row["outcome"], row["failure_reason"],
              row["upstream_request_id"], json.dumps(row["usage"], allow_nan=False)) for row in attempts],
        )


def get_diagnostics(service="", limit=20, hours=24, outcome="", q=""):
    conn = get_conn()
    since = (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
    attempt_filter = "created_at >= ?"
    attempt_params = [since]
    request_filter = "t.created_at >= ?"
    request_params = [since]
    if service:
        attempt_filter += " AND provider = ?"
        attempt_params.append(service)
        request_filter += (
            " AND (EXISTS (SELECT 1 FROM request_attempts a WHERE a.token_id = t.token_id "
            "AND a.request_id = t.request_id AND a.provider = ?) OR EXISTS ("
            "SELECT 1 FROM json_each(t.report_json, '$.diagnostics.calls') c "
            "WHERE json_extract(c.value, '$.provider') = ?))"
        )
        request_params.extend([service, service])

    def summarize(table, where, params, *, logical=False):
        rows = conn.execute(
            f"SELECT outcome, COUNT(*) AS count FROM {table} WHERE {where} GROUP BY outcome", params,
        ).fetchall()
        outcomes = {row["outcome"]: row["count"] for row in rows}
        count = sum(outcomes.values())
        percentiles = {}
        for label, fraction in (("p50_ms", 0.5), ("p95_ms", 0.95)):
            percentiles[label] = None
            if count:
                percentiles[label] = conn.execute(
                    f"SELECT elapsed_ms FROM {table} WHERE {where} ORDER BY elapsed_ms LIMIT 1 OFFSET ?",
                    [*params, max(0, math.ceil(count * fraction) - 1)],
                ).fetchone()[0]
        reasons = conn.execute(
            f"SELECT failure_reason, COUNT(*) AS count FROM {table} WHERE {where} "
            "AND failure_reason != '' GROUP BY failure_reason ORDER BY count DESC", params,
        ).fetchall()
        successes = sum(outcomes.get(name, 0) for name in (("success", "empty") if logical else ("success",)))
        failures = sum(outcomes.get(name, 0) for name in ("unavailable", "error", "deadline", "cancelled"))
        result = {"count": count, "success_count": successes, "failure_count": failures,
                  "degraded_count": outcomes.get("degraded", 0),
                  "outcomes": outcomes, "failure_reasons": {row["failure_reason"]: row["count"] for row in reasons}, **percentiles}
        if not logical:
            provider_outcomes = {}
            for row in conn.execute(
                f"SELECT provider, outcome, COUNT(*) AS count FROM {table} WHERE {where} GROUP BY provider, outcome",
                params,
            ).fetchall():
                provider_outcomes.setdefault(row["provider"] or "unknown", {})[row["outcome"]] = row["count"]
            providers = {}
            for provider, outcomes_by_provider in sorted(
                provider_outcomes.items(), key=lambda item: (-sum(item[1].values()), item[0]),
            ):
                provider_count = sum(outcomes_by_provider.values())
                providers[provider] = {
                    "count": provider_count,
                    "success_count": outcomes_by_provider.get("success", 0),
                    "failure_count": sum(outcomes_by_provider.get(name, 0) for name in ("unavailable", "error", "deadline", "cancelled")),
                    "degraded_count": outcomes_by_provider.get("degraded", 0),
                    "outcomes": outcomes_by_provider,
                }
            result["providers"] = providers
        return result

    def attempt_dict(row):
        result = dict(row)
        result["usage"] = json.loads(result.pop("usage_json"))
        result["layer"] = "proxy"
        return result

    recent_filter = request_filter + (" AND t.outcome = ?" if outcome else "")
    recent_params = [*request_params, outcome] if outcome else request_params
    keyword = str(q or "").strip()
    if keyword:
        pattern = _usage_logs_like_pattern(keyword)
        recent_filter += (
            " AND (t.tool LIKE ? ESCAPE '\\' OR t.request_id LIKE ? ESCAPE '\\'"
            " OR t.outcome LIKE ? ESCAPE '\\' OR t.failure_reason LIKE ? ESCAPE '\\')"
        )
        recent_params = [*recent_params, pattern, pattern, pattern, pattern]
    requests = []
    for row in conn.execute(
        f"SELECT t.* FROM tool_requests t WHERE {recent_filter} ORDER BY t.id DESC LIMIT ?",
        [*recent_params, limit],
    ).fetchall():
        record = dict(row)
        record.update(json.loads(record.pop("report_json")))
        record["attempts"] = [attempt_dict(item) for item in conn.execute(
            "SELECT * FROM request_attempts WHERE token_id = ? AND request_id = ? ORDER BY id LIMIT 1001",
            (row["token_id"], row["request_id"]),
        ).fetchall()]
        record["attempts_truncated"] = len(record["attempts"]) > 1000
        record["attempts"] = record["attempts"][:1000]
        requests.append(record)
    return {
        "hours": hours, "limit": limit, "service": service or "mysearch", "since": since, "outcome": outcome, "q": keyword,
        "logical_requests": summarize("tool_requests t", request_filter, request_params, logical=True),
        "physical_attempts": summarize("request_attempts", attempt_filter, attempt_params),
        "recent_requests": requests,
        "recent_attempts": [attempt_dict(row) for row in conn.execute(
            f"SELECT * FROM request_attempts WHERE {attempt_filter} ORDER BY id DESC LIMIT ?",
            [*attempt_params, limit],
        ).fetchall()],
    }


def get_usage_stats(token_id=None, service=None):
    """获取用量统计。"""
    conn = get_conn()
    try:
        now = datetime.now(timezone.utc)
        today = now.strftime("%Y-%m-%d")
        month = now.strftime("%Y-%m")
        hour_ago = now.replace(minute=0, second=0, microsecond=0).strftime("%Y-%m-%d %H:%M:%S")

        filters = []
        filter_params = []
        if service and service != "mysearch":
            filters.append("service = ?")
            filter_params.append(normalize_service(service))
        if token_id is not None:
            filters.append("token_id = ?")
            filter_params.append(token_id)

        def count(condition, extra_params=None):
            where_parts = [condition] + filters
            sql = "SELECT COUNT(*) as c FROM usage_logs WHERE " + " AND ".join(where_parts)
            params = list(extra_params or []) + filter_params
            row = conn.execute(sql, params).fetchone()
            return row["c"]

        return {
            "today_success": count("success = 1 AND created_at >= ?", [today]),
            "today_failed": count("success = 0 AND created_at >= ?", [today]),
            "month_success": count("success = 1 AND created_at >= ?", [month]),
            "month_failed": count("success = 0 AND created_at >= ?", [month]),
            "hour_count": count("created_at >= ?", [hour_ago]),
            "today_count": count("created_at >= ?", [today]),
            "month_count": count("created_at >= ?", [month]),
        }
    finally:
        pass  # connection reused via thread-local


def _usage_filter_sql(since, service=None, exact_service=False, endpoint=None, token_ids=None, *, alias=""):
    """usage_logs 查询的 WHERE 子句（不含 WHERE 关键字）与参数，过滤语义与 get_usage_stats 一致。

    service="mysearch" 默认不按 service 过滤；exact_service=True 时严格按 service 过滤；
    endpoint 再按端点精确过滤；token_ids 非 None 时只统计这些 token（优先于 service，
    空列表由调用方提前返回，不调用本函数）。
    """
    prefix = f"{alias}." if alias else ""
    filters = [f"{prefix}created_at >= ?"]
    params = [since]
    if token_ids is not None:
        ids = [int(token_id) for token_id in token_ids]
        filters.append(f"{prefix}token_id IN (" + ",".join("?" * len(ids)) + ")")
        params.extend(ids)
    elif service and (exact_service or service != "mysearch"):
        filters.append(f"{prefix}service = ?")
        params.append(normalize_token_service(service) if exact_service else normalize_service(service))
    if endpoint:
        filters.append(f"{prefix}endpoint = ?")
        params.append(endpoint)
    return " AND ".join(filters), params


def _previous_usage_total(conn, previous_since, since, token_ids=None):
    """紧邻前一个窗口 [previous_since, since) 的 usage_logs 计数（可选 token_ids 过滤）。"""
    where, params = _usage_filter_sql(previous_since, token_ids=token_ids)
    return int(conn.execute(
        "SELECT COUNT(*) FROM usage_logs WHERE " + where + " AND created_at < ?",
        params + [since],
    ).fetchone()[0] or 0)


def get_usage_trend(days=14, service=None, token_ids=None, exact_service=False, endpoint=None):
    """最近 days 天（UTC，含今天）的每日用量，缺失日期补零。

    每项为 {"date", "success", "failed", "total"}，按日期升序。
    过滤语义与 get_usage_stats 一致：service="mysearch" 不按 service 过滤；
    exact_service=True 时严格按 service 过滤，endpoint 可选再按端点精确过滤
    （Social 趋势取 service="mysearch" 且 endpoint="social/search" 的记录）；
    传入 token_ids 时只统计这些 token 的记录（空列表返回全零，不查库）。
    """
    days = max(1, min(int(days), 90))
    start = datetime.now(timezone.utc).date() - timedelta(days=days - 1)
    dates = [(start + timedelta(days=offset)).strftime("%Y-%m-%d") for offset in range(days)]
    by_day = {}
    ids = None if token_ids is None else [int(token_id) for token_id in token_ids]
    if ids != []:
        where_sql, params = _usage_filter_sql(dates[0], service, exact_service, endpoint, ids)
        conn = get_conn()
        rows = conn.execute(
            "SELECT substr(created_at, 1, 10) AS day,"
            " SUM(CASE WHEN success = 1 THEN 1 ELSE 0 END) AS success,"
            " COUNT(*) AS total"
            " FROM usage_logs WHERE " + where_sql +
            " GROUP BY day",
            params,
        ).fetchall()
        by_day = {
            row["day"]: (int(row["success"] or 0), int(row["total"] or 0) - int(row["success"] or 0))
            for row in rows
        }
    trend = []
    for day in dates:
        success, failed = by_day.get(day, (0, 0))
        trend.append({"date": day, "success": success, "failed": failed, "total": success + failed})
    return trend


def get_usage_hourly(hours=24, service=None, token_ids=None, exact_service=False, endpoint=None):
    """最近 hours 小时（UTC，含当前小时）的每小时用量，缺失小时补零。

    每项为 {"hour": "YYYY-MM-DDTHH:00Z", "success", "failed", "total"}，按时间升序。
    过滤语义与 get_usage_trend 一致：service="mysearch" 不按 service 过滤；
    exact_service=True 时严格按 service 过滤，endpoint 可选再按端点精确过滤；
    传入 token_ids 时只统计这些 token 的记录（空列表返回全零，不查库）。
    """
    hours = max(1, min(int(hours), 168))
    current = datetime.now(timezone.utc).replace(minute=0, second=0, microsecond=0)
    buckets = [current - timedelta(hours=hours - 1 - offset) for offset in range(hours)]
    keys = [bucket.strftime("%Y-%m-%d %H") for bucket in buckets]
    by_hour = {}
    ids = None if token_ids is None else [int(token_id) for token_id in token_ids]
    if ids != []:
        where_sql, params = _usage_filter_sql(buckets[0].strftime("%Y-%m-%d %H:%M:%S"), service, exact_service, endpoint, ids)
        conn = get_conn()
        rows = conn.execute(
            "SELECT substr(created_at, 1, 13) AS hour,"
            " SUM(CASE WHEN success = 1 THEN 1 ELSE 0 END) AS success,"
            " COUNT(*) AS total"
            " FROM usage_logs WHERE " + where_sql +
            " GROUP BY hour",
            params,
        ).fetchall()
        by_hour = {
            row["hour"]: (int(row["success"] or 0), int(row["total"] or 0) - int(row["success"] or 0))
            for row in rows
        }
    result = []
    for bucket, key in zip(buckets, keys):
        success, failed = by_hour.get(key, (0, 0))
        result.append({
            "hour": bucket.strftime("%Y-%m-%dT%H:00Z"),
            "success": success,
            "failed": failed,
            "total": success + failed,
        })
    return result


def get_usage_heatmap(days=28, service=None, token_ids=None, exact_service=False, endpoint=None):
    """最近 days 天（UTC，含今天）按星期（0=周一 … 6=周日）与小时的调用分布。

    返回长度 168 的列表，索引 = weekday * 24 + hour，每项为
    {"weekday", "hour", "success", "failed", "total"}，按 weekday/hour 升序；缺失格补零。
    过滤语义与 get_usage_trend 一致：service="mysearch" 不按 service 过滤；
    exact_service=True 时严格按 service 过滤，endpoint 可选再按端点精确过滤；
    传入 token_ids 时只统计这些 token 的记录（空列表返回全零，不查库）。
    """
    days = max(1, min(int(days), 90))
    start = (datetime.now(timezone.utc).date() - timedelta(days=days - 1)).strftime("%Y-%m-%d")
    by_slot = {}
    ids = None if token_ids is None else [int(token_id) for token_id in token_ids]
    if ids != []:
        where_sql, params = _usage_filter_sql(start, service, exact_service, endpoint, ids)
        conn = get_conn()
        rows = conn.execute(
            "SELECT strftime('%w', created_at) AS dow,"
            " CAST(strftime('%H', created_at) AS INTEGER) AS hour,"
            " SUM(CASE WHEN success = 1 THEN 1 ELSE 0 END) AS success,"
            " COUNT(*) AS total"
            " FROM usage_logs WHERE " + where_sql +
            " GROUP BY dow, hour",
            params,
        ).fetchall()
        for row in rows:
            # SQLite strftime('%w')：0=周日 … 6=周六；统一转成 0=周一 … 6=周日。
            weekday = (int(row["dow"]) + 6) % 7
            success = int(row["success"] or 0)
            total = int(row["total"] or 0)
            by_slot[(weekday, int(row["hour"]))] = (success, total - success)
    result = []
    for weekday in range(7):
        for hour in range(24):
            success, failed = by_slot.get((weekday, hour), (0, 0))
            result.append({
                "weekday": weekday,
                "hour": hour,
                "success": success,
                "failed": failed,
                "total": success + failed,
            })
    return result


def _percentile(values, fraction):
    """最近秩（nearest-rank）分位数；空列表返回 None。values 需已升序。"""
    if not values:
        return None
    index = max(0, min(len(values) - 1, math.ceil(len(values) * fraction) - 1))
    return values[index]


def get_recent_usage_logs(service=None, limit=10, hours=168, exact_service=False, endpoint=None, token_ids=None):
    """最近 hours 小时内的代理调用记录（usage_logs），按时间倒序。

    只返回控制台需要的字段，不含任何凭证或请求内容；created_at 统一转成带 Z 的 ISO
    字符串，前端按本地时区显示。service="mysearch" 默认与 get_usage_stats 一致不按
    service 过滤；exact_service=True 时严格按 service 过滤，endpoint 可选再按端点精确过滤
    （Social 面板取 service="mysearch" 且 endpoint="social/search" 的记录）；
    传入 token_ids 时只统计这些 token 的记录（空列表返回空结果，不查库）。

    除最近 limit 条 rows 外，还返回同窗口聚合：
    summary = {total, success, failed, p50_ms, p95_ms}（耗时分位覆盖窗口内全部记录，不截断）
    与 top_endpoints = [{endpoint, count}]（按次数倒序前 3）。
    """
    hours = max(1, min(int(hours), 168))
    limit = max(1, min(int(limit), 100))
    ids = None if token_ids is None else [int(token_id) for token_id in token_ids]
    if ids == []:
        return {
            "hours": hours,
            "summary": {"total": 0, "success": 0, "failed": 0, "p50_ms": None, "p95_ms": None},
            "top_endpoints": [],
            "rows": [],
        }
    since = (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
    where_sql, params = _usage_filter_sql(since, service, exact_service, endpoint, ids, alias="u")
    where = " WHERE " + where_sql
    conn = get_conn()
    rows = conn.execute(
        "SELECT u.id, u.service, u.endpoint, u.success, u.latency_ms,"
        " strftime('%Y-%m-%dT%H:%M:%SZ', u.created_at) AS created_at,"
        " u.failure_reason, u.upstream_status, u.token_id, u.api_key_id, COALESCE(t.name, '') AS token_name"
        " FROM usage_logs u LEFT JOIN tokens t ON t.id = u.token_id" + where +
        " ORDER BY u.id DESC LIMIT ?",
        params + [limit],
    ).fetchall()
    totals = conn.execute(
        "SELECT COUNT(*) AS total, COALESCE(SUM(CASE WHEN u.success = 1 THEN 1 ELSE 0 END), 0) AS success"
        " FROM usage_logs u" + where,
        params,
    ).fetchone()
    latencies = sorted(
        int(row["latency_ms"]) for row in conn.execute(
            "SELECT u.latency_ms FROM usage_logs u" + where + " AND u.latency_ms IS NOT NULL",
            params,
        ).fetchall()
    )
    endpoint_rows = conn.execute(
        "SELECT u.endpoint, COUNT(*) AS count FROM usage_logs u" + where +
        " GROUP BY u.endpoint ORDER BY count DESC, u.endpoint LIMIT 3",
        params,
    ).fetchall()
    total = int(totals["total"] or 0)
    success = int(totals["success"] or 0)
    return {
        "hours": hours,
        "summary": {
            "total": total,
            "success": success,
            "failed": total - success,
            "p50_ms": _percentile(latencies, 0.5),
            "p95_ms": _percentile(latencies, 0.95),
        },
        "top_endpoints": [
            {"endpoint": row["endpoint"] or "", "count": int(row["count"])}
            for row in endpoint_rows
        ],
        "rows": [
            {
                "id": row["id"],
                "service": row["service"],
                "endpoint": row["endpoint"] or "",
                "success": bool(row["success"]),
                "latency_ms": row["latency_ms"],
                "created_at": row["created_at"],
                "failure_reason": row["failure_reason"] or "",
                "upstream_status": row["upstream_status"],
                "token_id": row["token_id"],
                "key_id": row["api_key_id"],
                "token_name": row["token_name"],
            }
            for row in rows
        ],
    }


USAGE_BREAKDOWN_ORDER = ("tavily", "firecrawl", "exa", "social", "mysearch")
USAGE_BREAKDOWN_HOURS_MAX = 720


USAGE_LOGS_PAGE_HOURS_MAX = 720
USAGE_LOGS_PAGE_SIZE_MAX = 100
USAGE_LOGS_SORT_VALUES = ("newest", "slowest", "oldest", "failed")
USAGE_LOGS_RESULT_VALUES = ("all", "success", "failed")


def _usage_logs_like_pattern(value):
    """把用户搜索词转成 LIKE 子串模式：转义反斜杠与 % / _，配合 ESCAPE '\\' 使用。"""
    escaped = str(value).replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
    return f"%{escaped}%"


def get_usage_logs_page(hours=168, service=None, result=None, q=None, sort="newest", page=1, page_size=50,
                        token_id=None, endpoint=None, reason=None, date=None, key_id=None, hour=None, min_ms=None, month=None,
                        date_to=None):
    """分页浏览 usage_logs 明细（控制台「调用日志」），按时间倒序或耗时倒序。

    过滤语义与 export_usage_logs 对齐：service=None/""/"all" 不过滤；"social" 取
    service="mysearch" 且 endpoint="social/search"；"mysearch" 取 token 属于 mysearch
    通用 Token 的记录（含这些 Token 的任意上游 service 行）；tavily / firecrawl / exa
    按 service 精确过滤。result: None/""/"all" 全部，"success" 只取成功，"failed" 只取
    失败。q 为可选子串，不区分大小写匹配 endpoint、failure_reason、Token 名称或 API Key 邮箱（LIKE 通配符按字面
    匹配）。token_id 精确过滤某个 Token（可与 service 组合）；endpoint 精确过滤某个端点；
    reason 精确过滤某个 failure_reason（可与其余过滤叠加）。reasons 返回当前时间 / 服务 /
    token_id / endpoint 范围内出现过的非空失败原因及次数（按次数倒序，最多 50 个；不受
    result / q / reason 影响，供筛选下拉稳定展示）。
    sort: "newest"（id 倒序）、"slowest"（latency_ms 倒序，无耗时排最后）、"oldest"（id 正序）或 "failed"
    （失败记录优先、组内 id 倒序）。
    date 为 "YYYY-MM-DD"（UTC 自然日）时按该日 [00:00, 次日 00:00) 过滤并覆盖 hours 窗口（非法格式抛
    ValueError）；reasons 范围同步限定在该日。date_to 为可选结束日（YYYY-MM-DD，须与 date 同时提供且不早于 date），
    与 date 组成闭区间 [date 00:00, date_to 次日 00:00)。hour 为 "YYYY-MM-DDTHH"（UTC 小时）时按该小时
    [HH:00, HH+1:00) 过滤并覆盖 hours / date（非法格式抛 ValueError）；reasons 范围同步限定在该小时。
    key_id 精确过滤某个 API Key（usage_logs.api_key_id），与 token_id / endpoint 一样计入 reasons 范围。
    month 为 "YYYY-MM"（UTC 自然月）时按该月 [月初 00:00, 次月月初 00:00) 过滤并覆盖 hours，优先级低于 hour / date
    （非法格式抛 ValueError）；reasons 范围同步限定在该月。
    min_ms 为耗时下限（毫秒）：>0 时只保留 latency_ms >= min_ms 的记录（无耗时记录被排除），并计入 reasons 范围。
    返回 {"hours", "date", "hour", "month", "min_ms", "total", "success_count", "failed_count", "page", "page_size", "pages", "rows",
    "p50_ms", "p95_ms", "reasons"}；page 越界会被夹到 [1, pages]，pages 至少为 1；rows 字段与
    get_recent_usage_logs 相同，不含凭证与请求内容；success_count / failed_count 与 p50_ms / p95_ms 均按
    当前过滤条件下全部记录（不受分页截断）统计，无耗时数据时 p50_ms / p95_ms 为 None。
    """
    hours = max(1, min(int(hours), USAGE_LOGS_PAGE_HOURS_MAX))
    page_size = max(1, min(int(page_size), USAGE_LOGS_PAGE_SIZE_MAX))
    page = max(1, int(page))
    normalized_service = (service or "").strip().lower()
    normalized_result = (result or "").strip().lower() or "all"
    normalized_sort = (sort or "newest").strip().lower()
    if normalized_service == "all":
        normalized_service = ""
    if normalized_service not in ("", "tavily", "firecrawl", "exa", "social", "mysearch"):
        raise ValueError(f"unsupported service: {service}")
    if normalized_result not in USAGE_LOGS_RESULT_VALUES:
        raise ValueError(f"unsupported result: {result}")
    if normalized_sort not in USAGE_LOGS_SORT_VALUES:
        raise ValueError(f"unsupported sort: {sort}")
    date_filter = str(date or "").strip()
    date_to_filter = str(date_to or "").strip()
    hour_filter = str(hour or "").strip()
    month_filter = str(month or "").strip()
    date_end = None
    hour_end = None
    month_end = None
    if hour_filter:
        hour_start = datetime.strptime(hour_filter, "%Y-%m-%dT%H")
        since = hour_start.strftime("%Y-%m-%d %H:%M:%S")
        hour_end = (hour_start + timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S")
        date_filter = ""
        date_to_filter = ""
        month_filter = ""
    elif date_filter:
        day = datetime.strptime(date_filter, "%Y-%m-%d").date()
        since = day.strftime("%Y-%m-%d 00:00:00")
        end_day = day
        if date_to_filter:
            end_day = datetime.strptime(date_to_filter, "%Y-%m-%d").date()
            if end_day < day:
                raise ValueError(f"unsupported date range: {date_filter}..{date_to_filter}")
        date_end = (end_day + timedelta(days=1)).strftime("%Y-%m-%d 00:00:00")
        month_filter = ""
    elif date_to_filter:
        raise ValueError("unsupported date range: date_to without date")
    elif month_filter:
        month_start = datetime.strptime(month_filter, "%Y-%m")
        since = month_start.strftime("%Y-%m-%d %H:%M:%S")
        next_month = (month_start.replace(day=28) + timedelta(days=4)).replace(day=1)
        month_end = next_month.strftime("%Y-%m-%d %H:%M:%S")
    else:
        since = (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
    conn = get_conn()
    if normalized_service == "social":
        where_sql, params = _usage_filter_sql(since, "mysearch", exact_service=True, endpoint="social/search", alias="u")
    elif normalized_service == "mysearch":
        # 与 export_usage_logs 同口径：子查询避免 token 数量触到 SQLite 绑定参数上限。
        where_sql, params = _usage_filter_sql(since, alias="u")
        where_sql += " AND u.token_id IN (SELECT id FROM tokens WHERE service = 'mysearch')"
    elif normalized_service:
        where_sql, params = _usage_filter_sql(since, normalized_service, alias="u")
    else:
        where_sql, params = _usage_filter_sql(since, alias="u")
    params = list(params)
    if date_end:
        where_sql += " AND u.created_at < ?"
        params.append(date_end)
    if hour_end:
        where_sql += " AND u.created_at < ?"
        params.append(hour_end)
    if month_end:
        where_sql += " AND u.created_at < ?"
        params.append(month_end)
    filters = [where_sql]
    scope_filters = [where_sql]
    scope_params = list(params)
    if normalized_result == "success":
        filters.append("u.success = 1")
    elif normalized_result == "failed":
        filters.append("u.success = 0")
    if token_id is not None:
        filters.append("u.token_id = ?")
        params.append(int(token_id))
        scope_filters.append("u.token_id = ?")
        scope_params.append(int(token_id))
    endpoint_filter = str(endpoint or "").strip()
    if endpoint_filter:
        filters.append("u.endpoint = ?")
        params.append(endpoint_filter)
        scope_filters.append("u.endpoint = ?")
        scope_params.append(endpoint_filter)
    if key_id is not None:
        filters.append("u.api_key_id = ?")
        params.append(int(key_id))
        scope_filters.append("u.api_key_id = ?")
        scope_params.append(int(key_id))
    min_ms_filter = None if min_ms is None else max(0, int(min_ms))
    if min_ms_filter:
        filters.append("u.latency_ms IS NOT NULL AND u.latency_ms >= ?")
        params.append(min_ms_filter)
        scope_filters.append("u.latency_ms IS NOT NULL AND u.latency_ms >= ?")
        scope_params.append(min_ms_filter)
    keyword = str(q or "").strip()
    keyword_join = ""
    if keyword:
        pattern = _usage_logs_like_pattern(keyword)
        keyword_join = " LEFT JOIN tokens t ON t.id = u.token_id LEFT JOIN api_keys k ON k.id = u.api_key_id"
        filters.append("(COALESCE(u.failure_reason, '') LIKE ? ESCAPE '\\' OR COALESCE(u.endpoint, '') LIKE ? ESCAPE '\\' OR COALESCE(t.name, '') LIKE ? ESCAPE '\\' OR COALESCE(k.email, '') LIKE ? ESCAPE '\\')")
        params.extend([pattern, pattern, pattern, pattern])
    reason_filter = str(reason or "").strip()
    if reason_filter:
        filters.append("u.failure_reason = ?")
        params.append(reason_filter)
    where = " WHERE " + " AND ".join(filters)
    totals = conn.execute(
        "SELECT COUNT(*) AS total,"
        " COALESCE(SUM(CASE WHEN u.success = 1 THEN 1 ELSE 0 END), 0) AS success_count,"
        " COALESCE(SUM(CASE WHEN u.success = 0 THEN 1 ELSE 0 END), 0) AS failed_count"
        " FROM usage_logs u" + keyword_join + where,
        params,
    ).fetchone()
    total = int(totals["total"] or 0)
    success_count = int(totals["success_count"] or 0)
    failed_count = int(totals["failed_count"] or 0)
    latency_rows = conn.execute(
        "SELECT u.latency_ms FROM usage_logs u" + keyword_join + where + " AND u.latency_ms IS NOT NULL",
        params,
    ).fetchall()
    latencies = sorted(int(row["latency_ms"]) for row in latency_rows)
    p50_ms = _percentile(latencies, 0.5)
    p95_ms = _percentile(latencies, 0.95)
    pages = max(1, (total + page_size - 1) // page_size)
    page = min(page, pages)
    if normalized_sort == "slowest":
        order_by = " ORDER BY (u.latency_ms IS NULL), u.latency_ms DESC, u.id DESC"
    elif normalized_sort == "oldest":
        order_by = " ORDER BY u.id ASC"
    elif normalized_sort == "failed":
        order_by = " ORDER BY (u.success = 0) DESC, u.id DESC"
    else:
        order_by = " ORDER BY u.id DESC"
    rows = conn.execute(
        "SELECT u.id, u.service, u.endpoint, u.success, u.latency_ms,"
        " strftime('%Y-%m-%dT%H:%M:%SZ', u.created_at) AS created_at,"
        " u.failure_reason, u.upstream_status, u.token_id, u.api_key_id, COALESCE(t.name, '') AS token_name"
        " FROM usage_logs u LEFT JOIN tokens t ON t.id = u.token_id LEFT JOIN api_keys k ON k.id = u.api_key_id" + where + order_by +
        " LIMIT ? OFFSET ?",
        params + [page_size, (page - 1) * page_size],
    ).fetchall()
    reason_rows = conn.execute(
        "SELECT u.failure_reason AS reason, COUNT(*) AS count FROM usage_logs u"
        " WHERE " + " AND ".join(scope_filters + ["COALESCE(u.failure_reason, '') != ''"]) +
        " GROUP BY u.failure_reason ORDER BY COUNT(*) DESC, u.failure_reason ASC LIMIT 50",
        scope_params,
    ).fetchall()
    return {
        "hours": hours,
        "date": date_filter,
        "date_to": date_to_filter,
        "hour": hour_filter,
        "month": month_filter,
        "min_ms": min_ms_filter or 0,
        "total": total,
        "success_count": success_count,
        "failed_count": failed_count,
        "page": page,
        "page_size": page_size,
        "pages": pages,
        "p50_ms": p50_ms,
        "p95_ms": p95_ms,
        "reasons": [{"reason": row["reason"], "count": int(row["count"])} for row in reason_rows],
        "rows": [
            {
                "id": row["id"],
                "service": row["service"],
                "endpoint": row["endpoint"] or "",
                "success": bool(row["success"]),
                "latency_ms": row["latency_ms"],
                "created_at": row["created_at"],
                "failure_reason": row["failure_reason"] or "",
                "upstream_status": row["upstream_status"],
                "token_id": row["token_id"],
                "key_id": row["api_key_id"],
                "token_name": row["token_name"],
            }
            for row in rows
        ],
    }


def get_usage_breakdown(hours=168, token_ids=None):
    """最近 hours 小时内按上游服务分组的调用量，窗口语义与 get_recent_usage_logs 一致。

    Social 搜索记在 service="mysearch" 且 endpoint="social/search"，归入 "social"；
    service="mysearch" 的其他端点归入 "mysearch"；传入 token_ids 时只统计这些 token
    的记录（空列表返回空结果，不查库）。返回
    {"hours", "total", "previous_total", "items": [{"service", "success", "failed", "total", "p50_ms", "p95_ms"}]}：
    已知工作台按 USAGE_BREAKDOWN_ORDER 固定顺序排列，未知 service 按调用量倒序追加，
    只包含窗口内有记录的分组；previous_total 是紧邻前一个等长窗口的调用总数（无基线为 0）；
    p50_ms / p95_ms 是该分组窗口内全部记录（含失败）的耗时分位数，无耗时数据为 None。
    """
    hours = max(1, min(int(hours), USAGE_BREAKDOWN_HOURS_MAX))
    ids = None if token_ids is None else [int(token_id) for token_id in token_ids]
    if ids == []:
        return {"hours": hours, "total": 0, "previous_total": 0, "items": []}
    since_dt = datetime.now(timezone.utc) - timedelta(hours=hours)
    since = since_dt.strftime("%Y-%m-%d %H:%M:%S")
    previous_since = (since_dt - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
    where_sql, params = _usage_filter_sql(since, token_ids=ids)
    conn = get_conn()
    rows = conn.execute(
        "SELECT CASE WHEN service = 'mysearch' AND endpoint = 'social/search' THEN 'social'"
        " ELSE service END AS bucket,"
        " SUM(CASE WHEN success = 1 THEN 1 ELSE 0 END) AS success,"
        " COUNT(*) AS total"
        " FROM usage_logs WHERE " + where_sql + " GROUP BY bucket",
        params,
    ).fetchall()
    previous_total = _previous_usage_total(conn, previous_since, since, token_ids=ids)
    latency_rows = conn.execute(
        "SELECT CASE WHEN service = 'mysearch' AND endpoint = 'social/search' THEN 'social'"
        " ELSE service END AS bucket, latency_ms"
        " FROM usage_logs WHERE " + where_sql + " AND latency_ms IS NOT NULL",
        params,
    ).fetchall()
    latencies_by_bucket = {}
    for row in latency_rows:
        latencies_by_bucket.setdefault(row["bucket"], []).append(int(row["latency_ms"]))
    buckets = {}
    for row in rows:
        success = int(row["success"] or 0)
        total = int(row["total"] or 0)
        buckets[row["bucket"]] = (success, total - success)
    known = [name for name in USAGE_BREAKDOWN_ORDER if name in buckets]
    unknown = sorted(
        (name for name in buckets if name not in USAGE_BREAKDOWN_ORDER),
        key=lambda name: (-sum(buckets[name]), name),
    )
    items = []
    for name in known + unknown:
        success, failed = buckets[name]
        bucket_latencies = sorted(latencies_by_bucket.get(name, []))
        items.append({
            "service": name,
            "success": success,
            "failed": failed,
            "total": success + failed,
            "p50_ms": _percentile(bucket_latencies, 0.5),
            "p95_ms": _percentile(bucket_latencies, 0.95),
        })
    return {
        "hours": hours,
        "total": sum(item["total"] for item in items),
        "previous_total": previous_total,
        "items": items,
    }


def get_endpoint_breakdown(hours=168, limit=5, token_ids=None):
    """最近 hours 小时内按端点分组的调用量，窗口语义与 get_usage_breakdown 一致。

    返回 {"hours", "total", "previous_total", "endpoint_count",
    "items": [{"endpoint", "success", "failed", "total", "p50_ms", "p95_ms", "other"}]}：
    按调用量倒序取前 limit 个端点（同量按端点名升序），其余合并为 other=True 的一行
    （endpoint 为空字符串、p50_ms / p95_ms 为 None）；endpoint 为空的记录单独成组（前端显示为未记录端点）；
    endpoint_count 是窗口内不同端点数（含被合并进 other 的）；只包含窗口内有记录的分组。
    传入 token_ids 时只统计这些 token 的记录（空列表返回空结果，不查库）。
    """
    hours = max(1, min(int(hours), USAGE_BREAKDOWN_HOURS_MAX))
    limit = max(1, min(int(limit), 20))
    ids = None if token_ids is None else [int(token_id) for token_id in token_ids]
    if ids == []:
        return {"hours": hours, "total": 0, "previous_total": 0, "endpoint_count": 0, "items": []}
    since_dt = datetime.now(timezone.utc) - timedelta(hours=hours)
    since = since_dt.strftime("%Y-%m-%d %H:%M:%S")
    previous_since = (since_dt - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
    where_sql, where_params = _usage_filter_sql(since, token_ids=ids)
    conn = get_conn()
    rows = conn.execute(
        "SELECT COALESCE(endpoint, '') AS endpoint,"
        " SUM(CASE WHEN success = 1 THEN 1 ELSE 0 END) AS success,"
        " COUNT(*) AS total"
        " FROM usage_logs WHERE " + where_sql + " GROUP BY COALESCE(endpoint, '')"
        " ORDER BY total DESC, endpoint",
        where_params,
    ).fetchall()
    previous_total = _previous_usage_total(conn, previous_since, since, token_ids=ids)
    latency_rows = conn.execute(
        "SELECT COALESCE(endpoint, '') AS endpoint, latency_ms FROM usage_logs"
        " WHERE " + where_sql + " AND latency_ms IS NOT NULL",
        where_params,
    ).fetchall()
    latencies = {}
    for row in latency_rows:
        latencies.setdefault(row["endpoint"], []).append(int(row["latency_ms"]))
    items = []
    other_success = 0
    other_total = 0
    for index, row in enumerate(rows):
        success = int(row["success"] or 0)
        total = int(row["total"] or 0)
        if index < limit:
            endpoint_latencies = sorted(latencies.get(row["endpoint"], []))
            items.append({
                "endpoint": row["endpoint"],
                "success": success,
                "failed": total - success,
                "total": total,
                "p50_ms": _percentile(endpoint_latencies, 0.5),
                "p95_ms": _percentile(endpoint_latencies, 0.95),
                "other": False,
            })
        else:
            other_success += success
            other_total += total
    if other_total:
        items.append({
            "endpoint": "",
            "success": other_success,
            "failed": other_total - other_success,
            "total": other_total,
            "p50_ms": None,
            "p95_ms": None,
            "other": True,
        })
    return {
        "hours": hours,
        "total": sum(item["total"] for item in items),
        "previous_total": previous_total,
        "endpoint_count": len(rows),
        "items": items,
    }


def get_token_breakdown(hours=168, limit=5, token_ids=None):
    """最近 hours 小时内按调用 Token 分组的调用量，窗口语义与 get_usage_breakdown 一致。

    token_id 关联 tokens 表：有名称用名称、无名称用 "#<id>"，未关联 token 的记录归入
    token=""（前端显示为未归属 Token）。返回 {"hours", "total", "previous_total",
    "token_count", "items": [{"token_id", "token", "service", "success", "failed",
    "total", "p50_ms", "p95_ms", "other"}]}：按调用量倒序取前 limit 个 Token（同量按 token_id 升序，
    未归属排最后），其余合并为 other=True 一行（token=""、p50_ms / p95_ms=None）；token_count 是
    窗口内不同 Token 分组数（含未归属与并入 other 的）。
    传入 token_ids 时只统计这些 token 的记录（空列表返回空结果，不查库）。
    """
    hours = max(1, min(int(hours), USAGE_BREAKDOWN_HOURS_MAX))
    limit = max(1, min(int(limit), 20))
    ids = None if token_ids is None else [int(token_id) for token_id in token_ids]
    if ids == []:
        return {"hours": hours, "total": 0, "previous_total": 0, "token_count": 0, "items": []}
    since_dt = datetime.now(timezone.utc) - timedelta(hours=hours)
    since = since_dt.strftime("%Y-%m-%d %H:%M:%S")
    previous_since = (since_dt - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
    where_sql, where_params = _usage_filter_sql(since, token_ids=ids, alias="u")
    conn = get_conn()
    rows = conn.execute(
        "SELECT u.token_id AS token_id, COALESCE(t.name, '') AS token_name,"
        " COALESCE(t.service, '') AS token_service,"
        " SUM(CASE WHEN u.success = 1 THEN 1 ELSE 0 END) AS success,"
        " COUNT(*) AS total"
        " FROM usage_logs u LEFT JOIN tokens t ON t.id = u.token_id"
        " WHERE " + where_sql + " GROUP BY u.token_id",
        where_params,
    ).fetchall()
    previous_total = _previous_usage_total(conn, previous_since, since, token_ids=ids)
    latency_rows = conn.execute(
        "SELECT u.token_id, u.latency_ms FROM usage_logs u"
        " WHERE " + where_sql + " AND u.latency_ms IS NOT NULL",
        where_params,
    ).fetchall()
    latencies = {}
    for row in latency_rows:
        latencies.setdefault(row["token_id"], []).append(int(row["latency_ms"]))
    ordered = sorted(
        rows,
        key=lambda row: (-int(row["total"] or 0), row["token_id"] is None, int(row["token_id"] or 0)),
    )
    items = []
    other_success = 0
    other_total = 0
    for index, row in enumerate(ordered):
        success = int(row["success"] or 0)
        total = int(row["total"] or 0)
        token_id = row["token_id"]
        if index < limit:
            token_latencies = sorted(latencies.get(token_id, []))
            items.append({
                "token_id": token_id,
                "token": row["token_name"] or (f"#{token_id}" if token_id is not None else ""),
                "service": row["token_service"],
                "success": success,
                "failed": total - success,
                "total": total,
                "p50_ms": _percentile(token_latencies, 0.5),
                "p95_ms": _percentile(token_latencies, 0.95),
                "other": False,
            })
        else:
            other_success += success
            other_total += total
    if other_total:
        items.append({
            "token_id": None,
            "token": "",
            "service": "",
            "success": other_success,
            "failed": other_total - other_success,
            "total": other_total,
            "p50_ms": None,
            "p95_ms": None,
            "other": True,
        })
    return {
        "hours": hours,
        "total": sum(item["total"] for item in items),
        "previous_total": previous_total,
        "token_count": len(rows),
        "items": items,
    }


def get_key_breakdown(hours=168, limit=5, token_ids=None):
    """最近 hours 小时内按 API Key 分组的调用量，窗口语义与 get_usage_breakdown 一致。

    api_key_id 关联 api_keys 表：有邮箱用邮箱、无邮箱用 "#<id>"，未关联 key 的记录归入
    key=""（前端显示为未归属 Key）。返回 {"hours", "total", "previous_total",
    "key_count", "items": [{"key_id", "key", "service", "success", "failed",
    "total", "p50_ms", "p95_ms", "other"}]}：按调用量倒序取前 limit 个 Key（同量按 key_id 升序，
    未归属排最后），其余合并为 other=True 一行（key=""、p50_ms / p95_ms=None）；key_count 是
    窗口内不同 Key 分组数（含未归属与并入 other 的）。
    传入 token_ids 时只统计这些 token 的记录（空列表返回空结果，不查库）。
    """
    hours = max(1, min(int(hours), USAGE_BREAKDOWN_HOURS_MAX))
    limit = max(1, min(int(limit), 20))
    ids = None if token_ids is None else [int(token_id) for token_id in token_ids]
    if ids == []:
        return {"hours": hours, "total": 0, "previous_total": 0, "key_count": 0, "items": []}
    since_dt = datetime.now(timezone.utc) - timedelta(hours=hours)
    since = since_dt.strftime("%Y-%m-%d %H:%M:%S")
    previous_since = (since_dt - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
    where_sql, where_params = _usage_filter_sql(since, token_ids=ids, alias="u")
    conn = get_conn()
    rows = conn.execute(
        "SELECT u.api_key_id AS key_id, COALESCE(k.email, '') AS key_email,"
        " COALESCE(k.service, '') AS key_service,"
        " SUM(CASE WHEN u.success = 1 THEN 1 ELSE 0 END) AS success,"
        " COUNT(*) AS total"
        " FROM usage_logs u LEFT JOIN api_keys k ON k.id = u.api_key_id"
        " WHERE " + where_sql + " GROUP BY u.api_key_id",
        where_params,
    ).fetchall()
    previous_total = _previous_usage_total(conn, previous_since, since, token_ids=ids)
    latency_rows = conn.execute(
        "SELECT u.api_key_id, u.latency_ms FROM usage_logs u"
        " WHERE " + where_sql + " AND u.latency_ms IS NOT NULL",
        where_params,
    ).fetchall()
    latencies = {}
    for row in latency_rows:
        latencies.setdefault(row["api_key_id"], []).append(int(row["latency_ms"]))
    ordered = sorted(
        rows,
        key=lambda row: (-int(row["total"] or 0), row["key_id"] is None, int(row["key_id"] or 0)),
    )
    items = []
    other_success = 0
    other_total = 0
    for index, row in enumerate(ordered):
        success = int(row["success"] or 0)
        total = int(row["total"] or 0)
        key_id = row["key_id"]
        if index < limit:
            key_latencies = sorted(latencies.get(key_id, []))
            email = (row["key_email"] or "").strip()
            items.append({
                "key_id": key_id,
                "key": email or (f"#{key_id}" if key_id is not None else ""),
                "service": row["key_service"] or "",
                "success": success,
                "failed": total - success,
                "total": total,
                "p50_ms": _percentile(key_latencies, 0.5),
                "p95_ms": _percentile(key_latencies, 0.95),
                "other": False,
            })
        else:
            other_success += success
            other_total += total
    if other_total:
        items.append({
            "key_id": None,
            "key": "",
            "service": "",
            "success": other_success,
            "failed": other_total - other_success,
            "total": other_total,
            "p50_ms": None,
            "p95_ms": None,
            "other": True,
        })
    return {
        "hours": hours,
        "total": sum(item["total"] for item in items),
        "previous_total": previous_total,
        "key_count": len(rows),
        "items": items,
    }


def export_usage_logs(days=7, service=None, limit=50000, result=None, q=None, reason=None, token_id=None, endpoint=None, date=None, key_id=None, hour=None, min_ms=None, month=None, date_to=None):
    """导出最近 days 天（UTC 日，含今天）的 usage_logs 明细，按 id 倒序。

    只返回对账需要的字段，不含任何凭证、请求内容或上游响应；token 只带名称。
    service 支持 tavily / firecrawl / exa；"social" 取 service="mysearch" 且
    endpoint="social/search"；"mysearch" 取 token 属于 mysearch 通用 Token 的记录
    （与接入台最近调用同口径）；None / "all" 不过滤。result: None/""/"all" 全部，
    "success" 只取成功，"failed" 只取失败。q 为可选子串，不区分大小写按字面匹配
    endpoint、failure_reason、Token 名称或 API Key 邮箱（与 get_usage_logs_page 同口径）。reason 精确匹配
    failure_reason；token_id 精确过滤某个 Token；endpoint 精确过滤某个端点
    （三者可与其余过滤组合，与 get_usage_logs_page 一致）。date 为 "YYYY-MM-DD"（UTC 自然日）时
    只导出该日并覆盖 days 窗口（非法格式抛 ValueError）；date_to 为可选结束日（须与 date 同时提供且不早于 date），
    与 date 组成闭区间；hour 为 "YYYY-MM-DDTHH"（UTC 小时）时
    只导出该小时并覆盖 days / date（非法格式抛 ValueError）。key_id 精确过滤某个 API Key
    （usage_logs.api_key_id）。min_ms 为耗时下限（毫秒）：>0 时只导出 latency_ms >= min_ms 的记录。
    month 为 "YYYY-MM"（UTC 自然月）时只导出该月并覆盖 days，优先级低于 hour / date（非法格式抛 ValueError）。
    返回 {"days", "date", "hour", "month", "min_ms", "since", "rows": [...]}，最多 limit 行。
    """
    days = max(1, min(int(days), 90))
    limit = max(1, min(int(limit), 100000))
    normalized_result = (result or "").strip().lower() or "all"
    if normalized_result not in USAGE_LOGS_RESULT_VALUES:
        raise ValueError(f"unsupported result: {result}")
    date_filter = str(date or "").strip()
    date_to_filter = str(date_to or "").strip()
    hour_filter = str(hour or "").strip()
    month_filter = str(month or "").strip()
    date_end = None
    if hour_filter:
        hour_start = datetime.strptime(hour_filter, "%Y-%m-%dT%H")
        start = hour_start.strftime("%Y-%m-%d %H:%M:%S")
        date_end = (hour_start + timedelta(hours=1)).strftime("%Y-%m-%d %H:%M:%S")
        date_filter = ""
        date_to_filter = ""
        month_filter = ""
    elif date_filter:
        day = datetime.strptime(date_filter, "%Y-%m-%d").date()
        start = day.strftime("%Y-%m-%d")
        end_day = day
        if date_to_filter:
            end_day = datetime.strptime(date_to_filter, "%Y-%m-%d").date()
            if end_day < day:
                raise ValueError(f"unsupported date range: {date_filter}..{date_to_filter}")
        date_end = (end_day + timedelta(days=1)).strftime("%Y-%m-%d")
        month_filter = ""
    elif date_to_filter:
        raise ValueError("unsupported date range: date_to without date")
    elif month_filter:
        month_start = datetime.strptime(month_filter, "%Y-%m")
        start = month_start.strftime("%Y-%m-%d %H:%M:%S")
        next_month = (month_start.replace(day=28) + timedelta(days=4)).replace(day=1)
        date_end = next_month.strftime("%Y-%m-%d %H:%M:%S")
    else:
        start = (datetime.now(timezone.utc).date() - timedelta(days=days - 1)).strftime("%Y-%m-%d")
    filters = ["u.created_at >= ?"]
    params = [start]
    if date_end:
        filters.append("u.created_at < ?")
        params.append(date_end)
    if service and service != "all":
        if service == "mysearch":
            filters.append("u.token_id IN (SELECT id FROM tokens WHERE service = 'mysearch')")
        elif service == "social":
            filters.append("u.service = ?")
            filters.append("u.endpoint = ?")
            params.extend(["mysearch", "social/search"])
        else:
            filters.append("u.service = ?")
            params.append(normalize_service(service))
    if normalized_result == "success":
        filters.append("u.success = 1")
    elif normalized_result == "failed":
        filters.append("u.success = 0")
    keyword = str(q or "").strip()
    if keyword:
        pattern = _usage_logs_like_pattern(keyword)
        filters.append("(COALESCE(u.failure_reason, '') LIKE ? ESCAPE '\\' OR COALESCE(u.endpoint, '') LIKE ? ESCAPE '\\' OR COALESCE(t.name, '') LIKE ? ESCAPE '\\' OR COALESCE(k.email, '') LIKE ? ESCAPE '\\')")
        params.extend([pattern, pattern, pattern, pattern])
    reason_filter = str(reason or "").strip()
    if reason_filter:
        filters.append("u.failure_reason = ?")
        params.append(reason_filter)
    if token_id is not None:
        filters.append("u.token_id = ?")
        params.append(int(token_id))
    endpoint_filter = str(endpoint or "").strip()
    if endpoint_filter:
        filters.append("u.endpoint = ?")
        params.append(endpoint_filter)
    if key_id is not None:
        filters.append("u.api_key_id = ?")
        params.append(int(key_id))
    min_ms_filter = None if min_ms is None else max(0, int(min_ms))
    if min_ms_filter:
        filters.append("u.latency_ms IS NOT NULL AND u.latency_ms >= ?")
        params.append(min_ms_filter)
    conn = get_conn()
    rows = conn.execute(
        "SELECT u.id, strftime('%Y-%m-%dT%H:%M:%SZ', u.created_at) AS created_at, u.service, u.endpoint,"
        " u.success, u.latency_ms, COALESCE(u.failure_reason, '') AS failure_reason,"
        " u.upstream_status, u.token_id, u.api_key_id, COALESCE(t.name, '') AS token_name"
        " FROM usage_logs u LEFT JOIN tokens t ON t.id = u.token_id LEFT JOIN api_keys k ON k.id = u.api_key_id"
        " WHERE " + " AND ".join(filters) +
        " ORDER BY u.id DESC LIMIT ?",
        params + [limit],
    ).fetchall()
    return {
        "days": days,
        "date": date_filter,
        "date_to": date_to_filter,
        "hour": hour_filter,
        "month": month_filter,
        "min_ms": min_ms_filter or 0,
        "since": start,
        "rows": [
            {
                "id": row["id"],
                "created_at": row["created_at"],
                "service": row["service"],
                "endpoint": row["endpoint"] or "",
                "success": bool(row["success"]),
                "latency_ms": row["latency_ms"],
                "failure_reason": row["failure_reason"],
                "upstream_status": row["upstream_status"],
                "token_id": row["token_id"],
                "key_id": row["api_key_id"],
                "token_name": row["token_name"],
            }
            for row in rows
        ],
    }


def get_usage_failures(hours=168, limit=5, service=None, exact_service=False, endpoint=None, token_ids=None):
    """最近 hours 小时内失败调用按 (service, failure_reason) 聚合，按次数倒序。

    过滤语义与 get_recent_usage_logs / get_usage_trend 一致：service="mysearch" 默认不按
    service 过滤，exact_service=True 时严格按 service 过滤，endpoint 可选再按端点精确过滤
    （Social 失败取 service="mysearch" 且 endpoint="social/search"），传入 token_ids 时
    只统计这些 token 的记录（空列表返回空结果，不查库）。
    返回 {"hours", "total", "reasons": [{"service", "reason", "count", "last_at"}]}；
    failure_reason 为空时归入 ""（前端显示为 unknown）；last_at 是该组最近一次失败的
    ISO UTC 时间（YYYY-MM-DDTHH:MM:SSZ）。
    """
    hours = max(1, min(int(hours), 168))
    limit = max(1, min(int(limit), 20))
    ids = None if token_ids is None else [int(token_id) for token_id in token_ids]
    if ids == []:
        return {"hours": hours, "total": 0, "reasons": []}
    since = (datetime.now(timezone.utc) - timedelta(hours=hours)).strftime("%Y-%m-%d %H:%M:%S")
    where_sql, params = _usage_filter_sql(since, service, exact_service, endpoint, ids)
    where = " WHERE " + where_sql + " AND success = 0"
    conn = get_conn()
    total = conn.execute("SELECT COUNT(*) FROM usage_logs" + where, params).fetchone()[0]
    rows = conn.execute(
        "SELECT service, COALESCE(failure_reason, '') AS failure_reason, COUNT(*) AS count,"
        " strftime('%Y-%m-%dT%H:%M:%SZ', MAX(created_at)) AS last_at"
        " FROM usage_logs" + where +
        " GROUP BY service, COALESCE(failure_reason, '')"
        " ORDER BY count DESC, service, failure_reason LIMIT ?",
        params + [limit],
    ).fetchall()
    return {
        "hours": hours,
        "total": int(total or 0),
        "reasons": [
            {
                "service": row["service"],
                "reason": row["failure_reason"] or "",
                "count": int(row["count"]),
                "last_at": row["last_at"] or "",
            }
            for row in rows
        ],
    }


def get_token_usage_stats(token_ids, service=None):
    """批量获取多个 token 的用量统计，返回 {token_id: stats}。

    与逐个调用 get_usage_stats(token_id=...) 等价，但只发一条 GROUP BY 查询，
    避免 token 数量线性放大查询次数。请求的每个 id 都会出现，无记录时为零值。
    """
    ids = [int(token_id) for token_id in (token_ids or [])]
    if not ids:
        return {}

    conn = get_conn()
    try:
        now = datetime.now(timezone.utc)
        today = now.strftime("%Y-%m-%d")
        month = now.strftime("%Y-%m")
        hour_ago = now.replace(minute=0, second=0, microsecond=0).strftime("%Y-%m-%d %H:%M:%S")

        # CASE 参数按 SQL 文本顺序绑定，位于 WHERE 参数之前。
        case_params = [today, today, month, month, hour_ago, today, month]
        where_parts = ["token_id IN (" + ",".join("?" * len(ids)) + ")"]
        where_params = list(ids)
        # 与 get_usage_stats 一致：mysearch 不做 service 过滤。
        if service and service != "mysearch":
            where_parts.append("service = ?")
            where_params.append(normalize_service(service))

        sql = (
            "SELECT token_id,"
            " SUM(CASE WHEN success = 1 AND created_at >= ? THEN 1 ELSE 0 END) AS today_success,"
            " SUM(CASE WHEN success = 0 AND created_at >= ? THEN 1 ELSE 0 END) AS today_failed,"
            " SUM(CASE WHEN success = 1 AND created_at >= ? THEN 1 ELSE 0 END) AS month_success,"
            " SUM(CASE WHEN success = 0 AND created_at >= ? THEN 1 ELSE 0 END) AS month_failed,"
            " SUM(CASE WHEN created_at >= ? THEN 1 ELSE 0 END) AS hour_count,"
            " SUM(CASE WHEN created_at >= ? THEN 1 ELSE 0 END) AS today_count,"
            " SUM(CASE WHEN created_at >= ? THEN 1 ELSE 0 END) AS month_count"
            " FROM usage_logs WHERE " + " AND ".join(where_parts) +
            " GROUP BY token_id"
        )
        rows = conn.execute(sql, case_params + where_params).fetchall()

        empty = {
            "today_success": 0,
            "today_failed": 0,
            "month_success": 0,
            "month_failed": 0,
            "hour_count": 0,
            "today_count": 0,
            "month_count": 0,
        }
        stats = {token_id: dict(empty) for token_id in ids}
        for row in rows:
            stats[int(row["token_id"])] = {
                "today_success": row["today_success"] or 0,
                "today_failed": row["today_failed"] or 0,
                "month_success": row["month_success"] or 0,
                "month_failed": row["month_failed"] or 0,
                "hour_count": row["hour_count"] or 0,
                "today_count": row["today_count"] or 0,
                "month_count": row["month_count"] or 0,
            }
        return stats
    finally:
        pass  # connection reused via thread-local


def check_quota(token_id, hourly_limit, daily_limit, monthly_limit, service=None):
    """保留兼容接口：当前版本不对 token 做调用限额拦截。"""
    return True, ""
