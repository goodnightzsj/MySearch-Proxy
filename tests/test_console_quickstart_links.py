"""接入台 Provider Readiness 卡片链接到控制台工作台的回归测试。"""

from __future__ import annotations

import re
import shutil
import subprocess
import unittest
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
CONSOLE = ROOT / "proxy/static/js/console.js"
CSS = ROOT / "proxy/static/css/console.css"

HARNESS = r"""
const assert = require('node:assert/strict');
const SERVICE_META = { tavily: {label: 'Tavily'}, exa: {label: 'Exa'}, firecrawl: {label: 'Firecrawl'} };
const window = {EXA_ENABLED: true};
const fmtNum = value => String(value ?? 0);
const escapeHtml = value => String(value ?? '');
const getServiceDisplayLabel = value => SERVICE_META[value]?.label || value;
const getTavilyRuntimeState = () => ({effectiveMode: 'local'});
const getTavilyUpstreamSummary = () => ({});
const getSocialUpstreamState = () => ({canProxySearch: false});
const socialTokenSourceLabel = () => 'fixture';
const isSocialModelCoolingDown = () => false;
const tavilyModeSourceLabel = () => 'local';
"""


@unittest.skipUnless(shutil.which("node"), "Node.js is required for console behavior checks")
class QuickstartLinkTests(unittest.TestCase):
    def test_cards_map_to_workspace_targets(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        match = re.search(r"^function getQuickstartProviderCards\(", source, re.MULTILINE)
        self.assertIsNotNone(match)
        start = match.start()
        end = start + re.search(r"^}$", source[start:], re.MULTILINE).end()
        script = HARNESS + source[start:end] + """
const cards = getQuickstartProviderCards(
  {tavily: {keys_active: 1}, exa: {keys_active: 1, keys_total: 1}, firecrawl: {keys_active: 1, keys_total: 1}},
  {mode: 'local'},
);
assert.deepEqual(cards.map(card => [card.label, card.target]), [
  ['Tavily', 'tavily'], ['Exa', 'exa'], ['Firecrawl', 'firecrawl'], ['Social / X', 'social'],
]);
assert.ok(cards.every(card => card.tone && card.title && card.desc), 'card fields preserved');
"""
        result = subprocess.run(["node"], input=script, text=True, capture_output=True, timeout=15)
        self.assertEqual(result.returncode, 0, result.stderr)

    def test_readiness_cards_render_as_workspace_links(self) -> None:
        source = CONSOLE.read_text(encoding="utf-8")
        self.assertIn(
            '<a class="quickstart-route-card is-${card.tone}" href="/#/${escapeHtml(card.target)}" title="前往 ${escapeHtml(card.label)} 工作台">',
            source,
        )
        css = CSS.read_text(encoding="utf-8")
        self.assertIn(".quickstart-route-card:hover {", css)
        self.assertIn(".quickstart-route-card:focus-visible {", css)


if __name__ == "__main__":
    unittest.main()
