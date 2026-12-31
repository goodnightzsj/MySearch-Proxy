"""系统与数据概况：GET /api/system 与 build_system_payload 的回归测试。"""

from __future__ import annotations

import importlib.util
import os
import platform
import sqlite3
import sys
import tempfile
import unittest
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import patch

import httpx


ROOT = Path(__file__).resolve().parents[1]
PROXY_ROOT = ROOT / "proxy"
if str(PROXY_ROOT) not in sys.path:
    sys.path.insert(0, str(PROXY_ROOT))


spec = importlib.util.spec_from_file_location("system_endpoint_test_server", PROXY_ROOT / "server.py")
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)


class SystemEndpointTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.db_path = Path(self.directory.name) / "proxy.db"
        self.env = patch.dict(os.environ, {"MYSEARCH_PROXY_DB_PATH": str(self.db_path)})
        self.env.start()
        server.db.close_conn()
        server.db.init_db()
        self.client = httpx.AsyncClient(transport=httpx.ASGITransport(app=server.app), base_url="http://test")

    async def asyncTearDown(self):
        await self.client.aclose()
        server.db.close_conn()
        self.env.stop()
        self.directory.cleanup()

    async def _get(self, path: str, headers=None):
        with patch.object(server, "get_admin_password", return_value="admin-test"):
            return await self.client.get(path, headers=headers)

    async def test_requires_admin(self) -> None:
        response = await self._get("/api/system")
        self.assertEqual(response.status_code, 401)

    async def test_payload_shape_and_no_path_leak(self) -> None:
        conn = server.db.get_conn()
        conn.execute("INSERT INTO tokens (service, token, name) VALUES ('tavily','tok-a','a')")
        conn.execute(
            "INSERT INTO usage_logs (service, endpoint, success, latency_ms) VALUES ('tavily','search',1,120)"
        )
        conn.commit()
        response = await self._get("/api/system", {"X-Admin-Password": "admin-test"})
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(set(payload), {"db", "backups", "runtime"})
        self.assertEqual(set(payload["db"]), {"size_bytes", "counts"})
        self.assertGreater(payload["db"]["size_bytes"], 0)
        self.assertEqual(
            payload["db"]["counts"],
            {"usage_logs": 1, "tool_requests": 0, "request_attempts": 0, "tokens": 1, "api_keys": 0},
        )
        self.assertEqual(
            payload["backups"],
            {"available": False, "count": 0, "total_bytes": 0, "latest": None, "items": []},
        )
        runtime = payload["runtime"]
        self.assertEqual(runtime["python"], platform.python_version())
        self.assertEqual(runtime["platform"], platform.system())
        self.assertRegex(runtime["started_at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
        self.assertIsInstance(runtime["uptime_seconds"], int)
        self.assertGreaterEqual(runtime["uptime_seconds"], 0)
        self.assertNotIn(self.directory.name, response.text, "filesystem paths must not leak")
        self.assertNotIn("tok-a", response.text, "raw token must never be returned")

    async def test_backups_latest_by_mtime(self) -> None:
        backups = Path(self.directory.name) / "backups"
        backups.mkdir()
        older = backups / "proxy-before-aaa.db"
        newer = backups / "proxy-before-bbb.db"
        older.write_bytes(b"x" * 10)
        newer.write_bytes(b"y" * 20)
        os.utime(older, (1_700_000_000, 1_700_000_000))
        os.utime(newer, (1_700_000_500, 1_700_000_500))
        (backups / "notes.txt").write_text("ignored")
        payload = server.build_system_payload()
        self.assertEqual(payload["backups"]["available"], True)
        self.assertEqual(payload["backups"]["count"], 2)
        latest = payload["backups"]["latest"]
        self.assertEqual(latest["name"], "proxy-before-bbb.db")
        self.assertEqual(latest["size_bytes"], 20)
        self.assertEqual(latest["created_at"], "2023-11-14T22:21:40Z")
        items = payload["backups"]["items"]
        self.assertEqual([item["name"] for item in items], ["proxy-before-bbb.db", "proxy-before-aaa.db"])
        self.assertEqual(items[0], latest)
        self.assertEqual(items[1]["size_bytes"], 10)

    async def test_backups_items_capped_at_five(self) -> None:
        backups = Path(self.directory.name) / "backups"
        backups.mkdir()
        for index in range(7):
            path = backups / f"proxy-before-{index}.db"
            path.write_bytes(b"x" * (index + 1))
            os.utime(path, (1_700_000_000 + index, 1_700_000_000 + index))
        payload = server.build_system_payload()
        self.assertEqual(payload["backups"]["count"], 7)
        self.assertEqual(
            [item["name"] for item in payload["backups"]["items"]],
            [f"proxy-before-{index}.db" for index in (6, 5, 4, 3, 2)],
        )
        self.assertEqual(payload["backups"]["latest"]["name"], "proxy-before-6.db")

    async def test_backups_directory_present_but_empty(self) -> None:
        (Path(self.directory.name) / "backups").mkdir()
        payload = server.build_system_payload()
        self.assertEqual(
            payload["backups"],
            {"available": True, "count": 0, "total_bytes": 0, "latest": None, "items": []},
        )

    async def test_create_backup_requires_admin(self) -> None:
        with patch.object(server, "get_admin_password", return_value="admin-test"):
            response = await self.client.post("/api/system/backup")
        self.assertEqual(response.status_code, 401)
        self.assertFalse((Path(self.directory.name) / "backups").exists())

    async def test_create_backup_writes_integrity_checked_file(self) -> None:
        conn = server.db.get_conn()
        conn.execute("INSERT INTO tokens (service, token, name) VALUES ('tavily','tok-a','a')")
        conn.commit()
        with patch.object(server, "get_admin_password", return_value="admin-test"):
            response = await self.client.post(
                "/api/system/backup", headers={"X-Admin-Password": "admin-test"}
            )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(set(payload), {"ok", "backup"})
        self.assertTrue(payload["ok"])
        backup = payload["backup"]
        self.assertRegex(backup["name"], r"^proxy-manual-\d{8}-\d{6}\.db$")
        self.assertGreater(backup["size_bytes"], 0)
        self.assertRegex(backup["created_at"], r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}Z$")
        self.assertNotIn(self.directory.name, response.text, "filesystem paths must not leak")
        backup_path = Path(self.directory.name) / "backups" / backup["name"]
        self.assertTrue(backup_path.is_file())
        with sqlite3.connect(backup_path) as copy:
            self.assertEqual(copy.execute("PRAGMA integrity_check").fetchone()[0], "ok")
            self.assertEqual(copy.execute("SELECT name FROM tokens").fetchall(), [("a",)])
        system = server.build_system_payload()
        self.assertEqual(system["backups"]["available"], True)
        self.assertEqual(system["backups"]["count"], 1)
        self.assertEqual(system["backups"]["latest"]["name"], backup["name"])

    async def test_create_backup_same_second_gets_unique_suffix(self) -> None:
        class FixedDateTime(datetime):
            @classmethod
            def now(cls, tz=None):
                return datetime(2026, 12, 28, 22, 30, 0, tzinfo=timezone.utc)

        with patch.object(server.db, "datetime", FixedDateTime):
            first = server.db.create_db_backup()
            second = server.db.create_db_backup()
        self.assertEqual(first["name"], "proxy-manual-20261228-223000.db")
        self.assertEqual(second["name"], "proxy-manual-20261228-223000-2.db")
        backups = Path(self.directory.name) / "backups"
        self.assertEqual(sorted(p.name for p in backups.iterdir()), sorted([first["name"], second["name"]]))
        self.assertEqual(server.build_system_payload()["backups"]["count"], 2)

    async def test_backups_total_bytes(self) -> None:
        backups = Path(self.directory.name) / "backups"
        backups.mkdir()
        for index, size in enumerate((10, 20, 30)):
            path = backups / f"proxy-before-{index}.db"
            path.write_bytes(b"x" * size)
            os.utime(path, (1_700_000_000 + index, 1_700_000_000 + index))
        (backups / "notes.txt").write_text("ignored")
        payload = server.build_system_payload()
        self.assertEqual(payload["backups"]["total_bytes"], 60)

    async def _post(self, path: str, body, headers=None):
        with patch.object(server, "get_admin_password", return_value="admin-test"):
            return await self.client.post(path, json=body, headers=headers)

    async def test_prune_requires_admin(self) -> None:
        backups = Path(self.directory.name) / "backups"
        backups.mkdir()
        (backups / "proxy-before-a.db").write_bytes(b"x")
        response = await self._post("/api/system/backups/prune", {"keep": 1})
        self.assertEqual(response.status_code, 401)
        self.assertTrue((backups / "proxy-before-a.db").exists())

    async def test_prune_keeps_newest_and_removes_sidecars(self) -> None:
        backups = Path(self.directory.name) / "backups"
        backups.mkdir()
        for index in range(5):
            path = backups / f"proxy-before-{index}.db"
            path.write_bytes(b"x" * (index + 1))
            os.utime(path, (1_700_000_000 + index, 1_700_000_000 + index))
        (backups / "proxy-before-0.db-wal").write_bytes(b"w")
        (backups / "proxy-before-0.db-shm").write_bytes(b"s")
        (backups / "notes.txt").write_text("keep me")
        response = await self._post(
            "/api/system/backups/prune", {"keep": 2}, {"X-Admin-Password": "admin-test"}
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(
            payload,
            {"ok": True, "removed": 3, "freed_bytes": 6, "kept": 2, "remaining": 2, "failed": 0},
        )
        self.assertEqual(
            sorted(p.name for p in backups.iterdir() if p.name.endswith(".db")),
            ["proxy-before-3.db", "proxy-before-4.db"],
        )
        self.assertFalse((backups / "proxy-before-0.db-wal").exists())
        self.assertFalse((backups / "proxy-before-0.db-shm").exists())
        self.assertTrue((backups / "notes.txt").exists())
        conn = server.db.get_conn()
        rows = conn.execute(
            "SELECT action, target, detail FROM admin_events WHERE action = 'system.backup_prune'"
        ).fetchall()
        self.assertEqual(
            [tuple(row) for row in rows],
            [("system.backup_prune", "keep=2", "removed=3 freed=6 failed=0")],
        )

    async def test_prune_defaults_to_keep_30(self) -> None:
        backups = Path(self.directory.name) / "backups"
        backups.mkdir()
        for index in range(35):
            path = backups / f"proxy-before-{index:02d}.db"
            path.write_bytes(b"x")
            os.utime(path, (1_700_000_000 + index, 1_700_000_000 + index))
        response = await self._post(
            "/api/system/backups/prune", {}, {"X-Admin-Password": "admin-test"}
        )
        self.assertEqual(response.status_code, 200)
        payload = response.json()
        self.assertEqual(payload["removed"], 5)
        self.assertEqual(payload["kept"], 30)
        self.assertEqual(payload["remaining"], 30)
        self.assertEqual(server.build_system_payload()["backups"]["count"], 30)

    async def test_prune_without_backups_directory(self) -> None:
        response = await self._post(
            "/api/system/backups/prune", {"keep": 5}, {"X-Admin-Password": "admin-test"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            {"ok": True, "removed": 0, "freed_bytes": 0, "kept": 0, "remaining": 0, "failed": 0},
        )
        self.assertFalse(
            (Path(self.directory.name) / "backups").exists(),
            "prune must not create the backups folder",
        )

    async def test_prune_rejects_invalid_keep(self) -> None:
        backups = Path(self.directory.name) / "backups"
        backups.mkdir()
        (backups / "proxy-before-a.db").write_bytes(b"x")
        for body in ({"keep": 0}, {"keep": -1}, {"keep": "10"}, {"keep": True}, {"keep": 1001}, {"keep": 1.5}):
            response = await self._post(
                "/api/system/backups/prune", body, {"X-Admin-Password": "admin-test"}
            )
            self.assertEqual(response.status_code, 400, body)
        with patch.object(server, "get_admin_password", return_value="admin-test"):
            response = await self.client.post(
                "/api/system/backups/prune",
                content=b"not json",
                headers={"X-Admin-Password": "admin-test", "Content-Type": "application/json"},
            )
        self.assertEqual(response.status_code, 400)
        self.assertTrue((backups / "proxy-before-a.db").exists(), "invalid requests must not delete anything")

    async def test_prune_db_backups_validates_keep(self) -> None:
        for keep in (0, -3, True, "5", 1.5):
            with self.assertRaises(ValueError, msg=repr(keep)):
                server.db.prune_db_backups(keep)

    async def test_runtime_revision_prefers_build_file_over_env(self) -> None:
        build_file = Path(self.directory.name) / "BUILD_REVISION"
        build_file.write_text("35ca409b3da71bc415f5d1df50e734ca16870f3e\n", encoding="utf-8")
        with patch.object(server, "BUILD_REVISION_PATH", str(build_file)), patch.dict(
            os.environ, {"MYSEARCH_REVISION": "07dd282stale-env"}
        ):
            payload = server.build_system_payload()
        self.assertEqual(
            payload["runtime"]["revision"],
            "35ca409b3da71bc415f5d1df50e734ca16870f3e",
            "baked BUILD_REVISION wins over a stale container env",
        )
        build_file.write_text("   \n", encoding="utf-8")
        with patch.object(server, "BUILD_REVISION_PATH", str(build_file)), patch.dict(
            os.environ, {"MYSEARCH_REVISION": "  envsha1234  "}
        ):
            payload = server.build_system_payload()
        self.assertEqual(payload["runtime"]["revision"], "envsha1234", "blank file falls back to env")
        with patch.object(server, "BUILD_REVISION_PATH", str(build_file)), patch.dict(
            os.environ, {"MYSEARCH_REVISION": "x" * 100}
        ):
            payload = server.build_system_payload()
        self.assertEqual(len(payload["runtime"]["revision"]), 64, "revision is capped at 64 chars")
        with patch.object(
            server, "BUILD_REVISION_PATH", str(Path(self.directory.name) / "missing")
        ), patch.dict(os.environ, {}, clear=False):
            os.environ.pop("MYSEARCH_REVISION", None)
            payload = server.build_system_payload()
        self.assertEqual(payload["runtime"]["revision"], "", "missing file and env yields empty string")


if __name__ == "__main__":
    unittest.main()
