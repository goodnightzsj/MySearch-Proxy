"""Social 工作台状态面板回归测试：不再重复顶部概览卡已展示的字段。"""

from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path


REPO_ROOT = Path(__file__).resolve().parents[1]
CONSOLE = REPO_ROOT / "proxy/static/js/console.js"


HARNESS = r"""
const assert = require('node:assert/strict');
const board = { innerHTML: '' };
const document = {
  getElementById: id => (id === 'social-board' ? board : null),
};
const fmtNum = value => Number(value).toLocaleString('en-US');
const escapeHtml = value => String(value ?? '')
  .replaceAll('&', '&amp;').replaceAll('<', '&lt;').replaceAll('>', '&gt;')
  .replaceAll('"', '&quot;').replaceAll("'", '&#39;');
"""

FUNCTIONS = (
    "renderSocialBoard", "getSocialUpstreamState", "socialStatusLabel", "isSocialModelCoolingDown",
)


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class ConsoleSocialBoardTests(unittest.TestCase):
    def run_console(self, scenario: str) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        functions = []
        for name in FUNCTIONS:
            match = re.search(rf"^(?:async )?function {re.escape(name)}\(", source, re.MULTILINE)
            self.assertIsNotNone(match, name)
            start = match.start()
            end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
            functions.append(source[start:end])
        script = HARNESS + "\n".join(functions) + "\n" + scenario
        result = subprocess.run(["node"], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_non_full_board_drops_fields_already_in_top_cards(self) -> None:
        self.run_console(r"""
renderSocialBoard({mode: 'local', stats: {}});
const html = board.innerHTML;
assert.ok(html.includes('Social / X Router'));
assert.ok(!html.includes('social-board-grid'), 'duplicated metric grid is gone');
assert.ok(!html.includes('客户端 Token 数'), 'top card already shows client token count');
assert.ok(!html.includes('工作模式'), 'top card already shows mode');
assert.ok(!html.includes('Token 来源'), 'top card already shows token source');
assert.ok(html.includes('当前状态') && html.includes('等待配置'));
assert.ok(html.includes('搜索转发') && html.includes('待补鉴权'));
assert.ok(html.includes('客户端访问') && html.includes('还没有设置客户端 token'));
assert.ok(html.includes('后台状态') && html.includes('不参与'));
assert.ok(!html.includes('NaN') && !html.includes('undefined'));
""")

    def test_non_full_ready_state_and_error_line(self) -> None:
        self.run_console(r"""
renderSocialBoard({
  mode: 'local',
  upstream_key_configured: true,
  client_auth_configured: true,
  error: 'boom',
  stats: {},
});
const html = board.innerHTML;
assert.ok(html.includes('已可转发'));
assert.ok(html.includes('已允许客户端调用 /social/search'));
assert.ok(html.includes('本地模式已就绪'));
assert.ok(html.includes('最近错误：boom'));
""")

    def test_full_v3_board_summary_uses_unique_items(self) -> None:
        self.run_console(r"""
renderSocialBoard({
  mode: 'upstream',
  admin_connected: true,
  admin_api_version: 'v3',
  upstream_key_configured: true,
  client_auth_configured: true,
  stats: {
    schema: 'grok2api_v3_accounts', account_total: 5, account_available: 4,
    account_recovering: 1, account_attention: 0, requests_24h: 9, total_calls: 40,
  },
  upstream_visibility: {level: 'full', can_proxy_search: true, admin_connected: true},
});
const html = board.innerHTML;
assert.ok(html.includes('social-board-grid'), 'full mode keeps upstream metric grid');
assert.ok(html.includes('管理接口') && html.includes('grok2api v3'));
assert.ok(html.includes('当前状态') && html.includes('推理与管理均已接通'));
assert.ok(html.includes('搜索转发') && html.includes('已可转发'));
assert.ok(!html.includes('工作模式'), 'summary no longer repeats mode');
assert.ok(!html.includes('Token 来源'), 'summary no longer repeats token source');
assert.ok(!html.includes('NaN') && !html.includes('undefined'));
""")

    def test_full_legacy_board_reports_legacy_admin(self) -> None:
        self.run_console(r"""
renderSocialBoard({
  mode: 'upstream',
  admin_connected: true,
  upstream_key_configured: true,
  client_auth_configured: true,
  stats: {token_total: 3, token_normal: 2, token_limited: 1, token_invalid: 0, chat_remaining: 7, image_remaining: 1, video_remaining: null, total_calls: 12},
  upstream_visibility: {level: 'full', can_proxy_search: true, admin_connected: true},
});
const html = board.innerHTML;
assert.ok(html.includes('legacy v2'));
assert.ok(html.includes('无法统计'));
assert.ok(!html.includes('工作模式') && !html.includes('Token 来源'));
""")
