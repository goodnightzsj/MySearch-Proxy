
// Grok 默认模型字面量散落在本文件 5 处（model 默认值 / quickstart env / settings 回填），
// 必须与 mysearch/config.py:_BUILTIN_GROK_MODELS、proxy/server.py SOCIAL_GATEWAY_MODEL 系列保持同步。
// 退役模型再次出现时优先改 _BUILTIN_GROK_MODELS（registry），proxy/server.py 已经派生；
// 本文件因仅作为客户端兜底显示，仍保留字面量但**必须与 registry 首/次项一致**。

// r5 P2-14: 高频文案抽到字典，便于后续接入 i18n 框架时一次性替换。
// 当前仅抽最高频的鉴权 / 加载 / 复制反馈，未引入 i18next 等 runtime。
const COPY = {
  loginBusy: '登录中...',
  loginEnter: '进入控制台',
  copySuccess: '已复制',
  copySuccessToast: '已复制到剪贴板',
  copyFailed: '复制失败',
};

// r5 P0-1: 全局 password reveal toggle（事件委托，6 个输入框共用）
const REVEAL_ICON_EYE = '<svg class="icon" viewBox="0 0 24 24" width="16" height="16" focusable="false"><path d="M2 12s3.6-7 10-7 10 7 10 7-3.6 7-10 7S2 12 2 12Z"/><circle cx="12" cy="12" r="3"/></svg>';
const REVEAL_ICON_EYE_OFF = '<svg class="icon" viewBox="0 0 24 24" width="16" height="16" focusable="false"><path d="M3 3l18 18"/><path d="M10.6 5.1A10.9 10.9 0 0 1 12 5c6.4 0 10 7 10 7a18.5 18.5 0 0 1-3.2 4.1"/><path d="M6.6 6.6C4 8.3 2 12 2 12s3.6 7 10 7a9.8 9.8 0 0 0 4.4-1.1"/><path d="M9.9 9.9a3 3 0 0 0 4.2 4.2"/></svg>';
document.addEventListener('click', (e) => {
  const btn = e.target.closest('.input-reveal-btn');
  if (!btn) return;
  e.preventDefault();
  const targetId = btn.getAttribute('data-reveal-target');
  if (!targetId) return;
  const input = document.getElementById(targetId);
  if (!input) return;
  const currentlyHidden = input.type === 'password';
  input.type = currentlyHidden ? 'text' : 'password';
  btn.setAttribute('aria-pressed', String(currentlyHidden));
  btn.setAttribute('aria-label', currentlyHidden ? '隐藏密码' : '显示密码');
  const iconSpan = btn.querySelector('.reveal-icon');
  if (iconSpan) iconSpan.innerHTML = currentlyHidden ? REVEAL_ICON_EYE_OFF : REVEAL_ICON_EYE;
});

function showToast(message, type = 'info') {
  const root = document.getElementById('toast-root');
  if (!root) return;
  const toast = document.createElement('div');
  toast.className = `toast toast-${type}`;
  // r7 U4: 外层 #toast-root 容器已 role=status + aria-live=polite，子 toast
  // 不再重复声明，避免 AT 把同一条消息读两次。
  toast.textContent = message;
  root.appendChild(toast);
  setTimeout(() => {
    toast.classList.add('toast-fade-out');
    setTimeout(() => toast.remove(), 300);
  }, 3000);
}
const STORAGE_KEY = 'multi_service_proxy_pwd';
const LEGACY_STORAGE_KEY = 'tavily_proxy_pwd';
const ACTIVE_SERVICE_KEY = 'multi_service_proxy_active_service';
const THEME_KEY = 'mysearch_proxy_console_theme';
const THEME_CYCLE = ['light', 'dark', 'auto'];
const AUTO_THEME_LIGHT_HOUR_START = 7;
const AUTO_THEME_DARK_HOUR_START = 19;
const API = '';
const PAGE_KIND = window.PAGE_KIND || 'console';
const BUTTON_MIN_BUSY_MS = 320;
const SERVICE_META = {
  tavily: {
    label: 'Tavily',
    emailPrefix: 'tavily-',
    tokenPrefix: 'tvly-',
    keyPlaceholder: 'tvly-xxxxxxxx',
    importPlaceholder: '支持粘贴 email,password,tvly-xxx,timestamp 或仅 tvly-xxx，每行一条',
    quotaSource: '真实额度来自 Tavily 官方 GET /usage',
    routeHint: '代理端点: POST /api/search, POST /api/extract',
    syncButton: '同步 Tavily 额度',
    syncSupported: true,
    panelIntro: '适合新闻、网页线索和基础搜索入口；现在既支持本地 API Key 池，也支持接上游 Tavily Gateway。',
    tokenPoolDesc: '给业务侧发放 Tavily 代理 Token，各 provider 独立创建、限流和统计。',
    keyPoolDesc: 'Tavily Key 独立存储，导入时只写入 Tavily 池，不与其他 provider 混用。',
    switcherRoute: '/api/search · /api/extract',
    switcherBadges: ['网页发现', '官方同步'],
    switcherFoot: 'API Key 池 + Gateway 双模式',
    spotlightDesc: 'Tavily 继续负责第一层网页发现，这一栏保留现有功能与额度同步逻辑。',
  },
  exa: {
    label: 'Exa',
    emailPrefix: 'exa-',
    tokenPrefix: 'exat-',
    keyPlaceholder: 'xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx',
    importPlaceholder: '支持粘贴 email,password,uuid,timestamp 或仅 UUID Key，每行一条',
    quotaSource: 'Exa 实时额度暂时无法查询，控制台当前只统计代理调用',
    routeHint: '代理端点: POST /exa/search',
    syncButton: '同步 Exa 额度',
    syncSupported: false,
    panelIntro: '适合补充网页发现入口，已经独立成 Exa 工作台、Exa Key 池和 Exa Token 池。',
    tokenPoolDesc: '给业务侧发放 Exa 代理 Token，和 Tavily / Firecrawl 完全分开创建、限流、统计。',
    keyPoolDesc: 'Exa Key 独立存储，支持直接导入 UUID key，不和别的服务共用池子。',
    switcherRoute: '/exa/search',
    switcherBadges: ['网页发现', '代理统计'],
    switcherFoot: '独立搜索池',
    spotlightDesc: 'Exa 已经收成单独工作台，现在可以单独导入 Key、签发 Token，并通过 /exa/search 直接代理搜索。',
  },
  firecrawl: {
    label: 'Firecrawl',
    emailPrefix: 'fc-',
    tokenPrefix: 'fctk-',
    keyPlaceholder: 'fc-xxxxxxxx',
    importPlaceholder: '支持粘贴 email,password,fc-xxx,timestamp 或仅 fc-xxx，每行一条',
    quotaSource: '真实额度来自 Firecrawl /v2/team/credit-usage',
    routeHint: '代理端点: /firecrawl/*，例如 POST /firecrawl/v2/scrape',
    syncButton: '同步 Firecrawl 额度',
    syncSupported: true,
    panelIntro: '适合正文抓取、文档页、PDF 和结构化抽取，继续保持独立 Firecrawl 工作台。',
    tokenPoolDesc: '给业务侧发放 Firecrawl 代理 Token，各 provider 独立创建、限流和统计。',
    keyPoolDesc: 'Firecrawl Key 独立存储，导入时只写入 Firecrawl 池，不会和其他服务混用。',
    switcherRoute: '/firecrawl/*',
    switcherBadges: ['正文抓取', '官方同步'],
    switcherFoot: '抽取与 credits',
    spotlightDesc: 'Firecrawl 继续负责正文抓取与页面抽取，额度同步仍按 Firecrawl credits 展示。',
  },
};

if (window.EXA_ENABLED !== true) delete SERVICE_META.exa;

const WORKSPACE_META = {
  overview: {
    label: '总览',
    emailPrefix: '—',
    tokenPrefix: '—',
    routeHint: '统一入口: MCP /mcp · /api/search · /exa/search · /firecrawl/* · /social/search',
    quotaSource: '全部工作台状态与近 30 天全站用量趋势',
    switcherRoute: '全部工作台',
    switcherBadges: ['状态汇总', '用量趋势'],
    switcherFoot: '全部工作台汇总',
    spotlightDesc: '跨工作台总览：状态提醒、各工作台指标、全站用量趋势与 MySearch 接入。',
  },
  ...SERVICE_META,
  social: {
    label: 'Social / X',
    emailPrefix: 'X search',
    tokenPrefix: 'shared auth',
    routeHint: '代理端点: POST /social/search',
    quotaSource: 'grok2api / xAI-compatible social router',
    switcherRoute: '/social/search',
    switcherBadges: ['X Search', 'g2a_ client key'],
    switcherFoot: '兼容路由 + 统一输出',
    spotlightDesc: 'Social / X 工作台负责舆情路由和 token 池映射，对外统一暴露 /social/search。',
  },
};

let PWD = localStorage.getItem(STORAGE_KEY) || localStorage.getItem(LEGACY_STORAGE_KEY) || '';
let activeService = localStorage.getItem(ACTIVE_SERVICE_KEY) || 'overview';
if (!WORKSPACE_META[activeService]) {
  activeService = 'tavily';
  localStorage.setItem(ACTIVE_SERVICE_KEY, activeService);
}
let latestServices = {};
let latestSocial = {};
let latestMySearch = {};
let latestOverview = {};
let latestSettings = {};
let settingsLoadGeneration = 0;
let latestStatsMeta = {};
let statsRefreshGeneration = 0;
let statsMetaGeneration = 0;
let lastStatsRefreshAt = 0;
const statsSectionRequests = {};
const pendingMutations = new Set();
let activeTheme = localStorage.getItem(THEME_KEY) || 'light';
let effectiveTheme = 'light';
let appDialogResolver = null;
let diagnosticsLoadGeneration = 0;
let autoThemeIntervalId = 0;
const tableControls = { tokens: {}, keys: {} };
const KEY_PAGE_SIZE = 20;
const MOBILE_KEY_PAGE_SIZE = 5;
const KEY_PAGE_SIZE_OPTIONS = [5, 10, 20, 50, 100];
let activeQuickstartTab = 'config';
const TREND_DAYS_KEY = 'mysearch_proxy_trend_days';
let usageTrendDays = (() => {
  const stored = Number(localStorage.getItem(TREND_DAYS_KEY));
  return [7, 14, 30].includes(stored) ? stored : 14;
})();
// 用量趋势卡视图：'daily' 看 7/14/30 天，'hourly' 看近 24 小时（后端 hourly 字段）。
const TREND_MODE_KEY = 'mysearch_proxy_trend_mode';
let usageTrendMode = (() => {
  try {
    return localStorage.getItem(TREND_MODE_KEY) === 'hourly' ? 'hourly' : 'daily';
  } catch (error) {
    return 'daily';
  }
})();
// 自动刷新：每 30 秒强制刷新一次；页面不可见或未登录时跳过本次 tick。
const AUTO_REFRESH_KEY = 'mysearch_proxy_auto_refresh';
const AUTO_REFRESH_INTERVAL_KEY = 'mysearch_proxy_auto_refresh_interval';
const AUTO_REFRESH_INTERVAL_OPTIONS = [30, 60, 300];
let autoRefreshIntervalSeconds = (() => {
  try {
    const stored = Number(localStorage.getItem(AUTO_REFRESH_INTERVAL_KEY));
    return AUTO_REFRESH_INTERVAL_OPTIONS.includes(stored) ? stored : 30;
  } catch (error) {
    return 30;
  }
})();
let autoRefreshEnabled = (() => {
  try {
    return localStorage.getItem(AUTO_REFRESH_KEY) === '1';
  } catch (error) {
    return false;
  }
})();
let autoRefreshTimerId = 0;
let autoRefreshInFlight = false;
// 总览「近 7 天调用构成」：bucket 由后端 get_usage_breakdown 归一（social 归 Social 搜索）。
const USAGE_MIX_META = {
  tavily: { label: 'Tavily', target: 'tavily' },
  firecrawl: { label: 'Firecrawl', target: 'firecrawl' },
  exa: { label: 'Exa', target: 'exa' },
  social: { label: 'Social / X', target: 'social' },
  mysearch: { label: 'MySearch', target: '' },
};
const USAGE_MIX_ORDER = ['tavily', 'firecrawl', 'exa', 'social', 'mysearch'];
const USAGE_MIX_MODE_KEY = 'mysearch_proxy_mix_mode';
let usageMixMode = (() => {
  try {
    const stored = localStorage.getItem(USAGE_MIX_MODE_KEY);
    return stored === 'endpoint' || stored === 'token' || stored === 'key' ? stored : 'service';
  } catch (error) {
    return 'service';
  }
})();
const USAGE_MIX_HOURS_KEY = 'mysearch_proxy_mix_hours';
const USAGE_MIX_HOURS_OPTIONS = [24, 168, 720];
let usageMixHours = (() => {
  try {
    const stored = Number(localStorage.getItem(USAGE_MIX_HOURS_KEY));
    return USAGE_MIX_HOURS_OPTIONS.includes(stored) ? stored : 168;
  } catch (error) {
    return 168;
  }
})();
let latestUsageMix = null;
let usageMixGeneration = 0;
let latestMysearchMix = null;
let mysearchMixGeneration = 0;
const overlayFocusMemory = {};
const OVERLAY_PRIORITY = ['command-palette', 'shortcut-help', 'app-dialog', 'usage-logs', 'detail-drawer', 'settings-modal'];

function isShellVisible(id) {
  const element = document.getElementById(id);
  return Boolean(element && !element.classList.contains('hidden'));
}

function syncOverlayState() {
  const topOverlayId = getTopOpenOverlayId();
  const overlayOpen = Boolean(topOverlayId);
  document.body.classList.toggle('modal-open', overlayOpen);
  const dashboard = document.getElementById('dashboard');
  if (dashboard && 'inert' in dashboard) {
    dashboard.inert = overlayOpen;
  }
  OVERLAY_PRIORITY.forEach((id) => {
    const shell = document.getElementById(id);
    if (!shell) return;
    const isOpen = isShellVisible(id);
    shell.setAttribute('aria-hidden', isOpen && id === topOverlayId ? 'false' : 'true');
    if ('inert' in shell) {
      shell.inert = isOpen && id !== topOverlayId;
    }
  });
}

function getFocusableElements(root) {
  if (!root) return [];
  return Array.from(root.querySelectorAll(
    'button:not([disabled]), [href], input:not([disabled]), select:not([disabled]), textarea:not([disabled]), [tabindex]:not([tabindex="-1"])',
  )).filter((item) => !item.matches(':disabled') && !item.classList.contains('hidden') && item.offsetParent !== null);
}

function rememberOverlayFocus(id) {
  if (document.activeElement instanceof HTMLElement) {
    overlayFocusMemory[id] = document.activeElement;
  }
}

function restoreOverlayFocus(id) {
  const target = overlayFocusMemory[id];
  delete overlayFocusMemory[id];
  if (target && target.isConnected) {
    target.focus({ preventScroll: true });
  }
}

function focusOverlay(id) {
  const shell = document.getElementById(id);
  if (!shell) return;
  requestAnimationFrame(() => {
    const candidates = getFocusableElements(shell);
    const target = candidates.find((item) => item.hasAttribute('data-overlay-autofocus')) || candidates[0];
    target?.focus({ preventScroll: true });
  });
}

function getTopOpenOverlayId() {
  return OVERLAY_PRIORITY.find((id) => isShellVisible(id)) || '';
}

function trapOverlayFocus(event) {
  if (event.key !== 'Tab') return false;
  const overlayId = getTopOpenOverlayId();
  if (!overlayId) return false;
  const shell = document.getElementById(overlayId);
  const focusable = getFocusableElements(shell);
  if (!focusable.length) return false;
  const first = focusable[0];
  const last = focusable[focusable.length - 1];
  const active = document.activeElement;
  if (event.shiftKey) {
    if (active === first || !shell.contains(active)) {
      event.preventDefault();
      last.focus({ preventScroll: true });
      return true;
    }
    return false;
  }
  if (active === last || !shell.contains(active)) {
    event.preventDefault();
    first.focus({ preventScroll: true });
    return true;
  }
  return false;
}

function handleSegmentedControlKey(event) {
  const trigger = event.target.closest('.mini-switch-btn, .mode-switch-btn, .settings-tab, .workspace-tab');
  if (!trigger) return false;
  const isPrev = ['ArrowLeft', 'ArrowUp'].includes(event.key);
  const isNext = ['ArrowRight', 'ArrowDown'].includes(event.key);
  const isHome = event.key === 'Home';
  const isEnd = event.key === 'End';
  if (!isPrev && !isNext && !isHome && !isEnd) return false;

  const container = trigger.closest('.mini-switch, .mode-switch, .settings-tabs, .workspace-tabs');
  if (!container) return false;
  const selector = trigger.classList.contains('workspace-tab')
    ? '.workspace-tab'
    : trigger.classList.contains('settings-tab')
    ? '.settings-tab'
    : trigger.classList.contains('mode-switch-btn')
      ? '.mode-switch-btn'
      : '.mini-switch-btn';
  const buttons = Array.from(container.querySelectorAll(selector)).filter((item) => !item.disabled);
  if (!buttons.length) return false;

  const currentIndex = Math.max(0, buttons.indexOf(trigger));
  let targetIndex = currentIndex;
  if (isHome) {
    targetIndex = 0;
  } else if (isEnd) {
    targetIndex = buttons.length - 1;
  } else if (isPrev) {
    targetIndex = (currentIndex - 1 + buttons.length) % buttons.length;
  } else if (isNext) {
    targetIndex = (currentIndex + 1) % buttons.length;
  }

  const next = buttons[targetIndex];
  if (!next) return false;
  event.preventDefault();
  next.focus({ preventScroll: true });
  if (next !== trigger) {
    next.click();
  }
  return true;
}

// 命令面板（Cmd/Ctrl+K）：工作台切换、当前工作台分区、通用动作与 Token 直达。
let commandPaletteItems = [];
let commandPaletteVisible = [];
let commandPaletteActiveIndex = 0;
// 命令面板「最近使用」：记住最近执行过的 5 个命令 id，空查询时排在最前。
const PALETTE_RECENT_KEY = 'mysearch_proxy_palette_recent';
const PALETTE_RECENT_LIMIT = 5;

function isMacPlatform() {
  if (typeof navigator === 'undefined') return true;
  const platform = navigator.platform || navigator.userAgent || '';
  return /Mac|iPhone|iPad|iPod/i.test(platform);
}

function utcDateString(offsetDays = 0) {
  return new Date(Date.now() + offsetDays * 86400000).toISOString().slice(0, 10);
}

function utcMonthString() {
  return utcDateString(0).slice(0, 7);
}

function getCommandPaletteItems() {
  const items = [];
  if (PAGE_KIND === 'console') {
    Object.entries(WORKSPACE_META).forEach(([service, meta]) => {
      items.push({
        id: `workspace-${service}`,
        group: '工作台',
        label: `切换到 ${meta.label} 工作台`,
        hint: meta.switcherFoot || '',
        keywords: `workspace switch ${service} 工作台 切换`,
        run: () => setActiveService(service),
      });
    });
    const currentService = activeService;
    if (currentService === 'social') {
      [['overview', '状态'], ['integration', '接线']].forEach(([tab, label]) => {
        items.push({
          id: `tab-social-${tab}`,
          group: '当前分区',
          label: `Social / X · ${label}`,
          hint: '',
          keywords: `tab ${tab} 分区 标签`,
          run: () => { setActiveService('social'); setWorkspaceTab('social', tab); },
        });
      });
    } else if (SERVICE_META[currentService]) {
      const serviceLabel = SERVICE_META[currentService].label;
      [['overview', '概览'], ['tokens', 'Token'], ['keys', 'API Key']].forEach(([tab, label]) => {
        items.push({
          id: `tab-${currentService}-${tab}`,
          group: '当前分区',
          label: `${serviceLabel} · ${label}`,
          hint: '',
          keywords: `tab ${tab} 分区 标签`,
          run: () => { setActiveService(currentService); setWorkspaceTab(currentService, tab); },
        });
      });
    }
  } else {
    [['config', '接入配置'], ['install', '安装命令'], ['tokens', '通用 Token']].forEach(([tab, label]) => {
      items.push({
        id: `quickstart-${tab}`,
        group: '接入台',
        label: `打开 ${label}`,
        hint: '',
        keywords: `tab quickstart ${tab} 接入台`,
        run: () => setQuickstartTab(tab),
      });
    });
  }
  items.push({
    id: 'action-refresh',
    group: '动作',
    label: '刷新控制台数据',
    hint: '强制重新读取全部状态',
    keywords: 'refresh reload 刷新 重载',
    run: () => forceRefreshConsole(),
  });
  items.push({
    id: 'action-auto-refresh',
    group: '动作',
    label: autoRefreshEnabled ? '关闭自动刷新' : `开启自动刷新（每 ${autoRefreshIntervalLabel()}）`,
    hint: autoRefreshEnabled ? `当前：每 ${autoRefreshIntervalLabel()}刷新一次` : '页面不可见时自动暂停',
    keywords: 'auto refresh live 自动刷新 定时 实时',
    run: () => toggleAutoRefresh(),
  });
  items.push({
    id: 'action-trend-mode',
    group: '动作',
    label: usageTrendMode === 'hourly' ? '切换用量趋势为按日' : '切换用量趋势为 24 小时',
    hint: usageTrendMode === 'hourly' ? '按日视图（7 / 14 / 30 天）' : '按本地时区小时查看',
    keywords: 'trend hourly daily 趋势 24小时 按日 切换',
    run: () => setUsageTrendMode(usageTrendMode === 'hourly' ? 'daily' : 'hourly'),
  });
  if (PAGE_KIND === 'console') {
    const mixModes = [['service', '按服务'], ['endpoint', '按端点'], ['token', '按 Token'], ['key', '按 Key']];
    const mixIndex = mixModes.findIndex(([value]) => value === usageMixMode);
    const currentMixIndex = mixIndex === -1 ? 0 : mixIndex;
    const [nextMixMode, nextMixLabel] = mixModes[(currentMixIndex + 1) % mixModes.length];
    items.push({
      id: 'action-mix-mode',
      group: '动作',
      label: `切换调用构成为${nextMixLabel}`,
      hint: `当前：${mixModes[currentMixIndex][1]}`,
      keywords: 'mix breakdown service endpoint token key 构成 维度 切换',
      run: () => setUsageMixMode(nextMixMode),
    });
  }
  items.push({
    id: 'action-scroll-top',
    group: '动作',
    label: '回到页面顶部',
    hint: '滚动到当前页面顶部',
    keywords: 'top scroll 回到顶部 顶部 返回顶部',
    run: () => scrollToTop(),
  });
  items.push({
    id: 'action-theme',
    group: '动作',
    label: '切换主题',
    hint: `当前：${getThemePreferenceLabel(activeTheme)}`,
    keywords: 'theme dark light 主题 夜间 浅色 自动',
    run: () => toggleTheme(),
  });
  items.push({
    id: 'action-diagnostics',
    group: '动作',
    label: '打开请求诊断',
    hint: '最近请求与上游状态',
    keywords: 'diagnostics request 诊断 请求',
    run: () => openRequestDiagnostics(),
  });
  items.push({
    id: 'action-admin-events',
    group: '动作',
    label: '打开操作记录',
    hint: '最近管理操作（Token / Key / 设置）',
    keywords: 'audit events history 操作记录 审计 历史 记录',
    run: () => openAdminEvents(),
  });
  items.push({
    id: 'action-usage-logs',
    group: '动作',
    label: '打开调用日志',
    hint: '分页筛选全部 usage_logs 明细',
    keywords: 'logs usage 日志 调用日志 明细 记录',
    run: () => openUsageLogs(),
  });
  items.push({
    id: 'action-usage-logs-failed',
    group: '动作',
    label: '打开失败日志',
    hint: '只看失败的调用日志',
    keywords: 'failed failures 失败 错误 日志 调用日志',
    run: () => openUsageLogs({ result: 'failed' }),
  });
  items.push({
    id: 'action-usage-logs-today',
    group: '动作',
    label: '打开今日调用日志',
    hint: `UTC ${utcDateString(0)}`,
    keywords: 'logs today 今日 今天 日志 调用日志',
    run: () => openUsageLogs({ date: utcDateString(0) }),
  });
  items.push({
    id: 'action-usage-logs-yesterday',
    group: '动作',
    label: '打开昨日调用日志',
    hint: `UTC ${utcDateString(-1)}`,
    keywords: 'logs yesterday 昨日 昨天 日志 调用日志',
    run: () => openUsageLogs({ date: utcDateString(-1) }),
  });
  items.push({
    id: 'action-usage-logs-slow',
    group: '动作',
    label: '打开慢调用日志',
    hint: '按耗时从慢到快',
    keywords: 'slow slowest latency 慢 耗时 日志 调用日志',
    run: () => openUsageLogs({ sort: 'slowest' }),
  });
  items.push({
    id: 'action-usage-logs-failed-first',
    group: '动作',
    label: '打开失败优先日志',
    hint: '失败记录在前，组内最新在前',
    keywords: 'failed first failures 失败 优先 日志 调用日志',
    run: () => openUsageLogs({ sort: 'failed' }),
  });
  items.push({
    id: 'action-usage-logs-today-failed',
    group: '动作',
    label: '打开今日失败日志',
    hint: `UTC ${utcDateString(0)}`,
    keywords: 'failed today 今日 今天 失败 错误 日志 调用日志',
    run: () => openUsageLogs({ date: utcDateString(0), result: 'failed' }),
  });
  items.push({
    id: 'action-usage-logs-month',
    group: '动作',
    label: '打开本月调用日志',
    hint: `UTC ${utcMonthString()}`,
    keywords: 'logs month 本月 月度 日志 调用日志',
    run: () => openUsageLogs({ month: utcMonthString() }),
  });
  items.push({
    id: 'action-usage-logs-month-failed',
    group: '动作',
    label: '打开本月失败日志',
    hint: `UTC ${utcMonthString()}`,
    keywords: 'failed month 本月 月度 失败 错误 日志 调用日志',
    run: () => openUsageLogs({ month: utcMonthString(), result: 'failed' }),
  });
  items.push({
    id: 'action-settings',
    group: '动作',
    label: '打开控制台设置',
    hint: '密码、Tavily、Social / X',
    keywords: 'settings config 设置 配置',
    run: () => openSettingsModal(),
  });
  items.push({
    id: 'action-settings-tavily',
    group: '动作',
    label: '打开 Tavily 设置',
    hint: '路由与上游 Gateway',
    keywords: 'settings tavily 设置 路由 上游 gateway',
    run: () => openSettingsModal('tavily'),
  });
  items.push({
    id: 'action-settings-social',
    group: '动作',
    label: '打开 Social / X 设置',
    hint: '模式、模型与 key 池',
    keywords: 'settings social x 设置 模型 key',
    run: () => openSettingsModal('social'),
  });
  items.push({
    id: 'action-shortcuts',
    group: '动作',
    label: '查看键盘快捷键',
    hint: '?',
    keywords: 'shortcuts keyboard help 快捷键 帮助 键盘',
    run: () => openShortcutHelp(),
  });
  if (PAGE_KIND === 'console') {
    items.push({
      id: 'action-copy-link',
      group: '动作',
      label: '复制当前视图链接',
      hint: '含工作台与分区',
      keywords: 'copy link url share 复制 链接 分享',
      run: () => copyCurrentViewLink(),
    });
    items.push({
      id: 'action-mysearch',
      group: '动作',
      label: '打开 MySearch 接入台',
      hint: '/mysearch',
      keywords: 'mysearch access mcp 接入',
      run: () => { window.location.href = '/mysearch'; },
    });
    const tokenSources = Object.keys(SERVICE_META).map((service) => [service, latestServices?.[service]]);
    tokenSources.push(['mysearch', latestMySearch]);
    tokenSources.forEach(([service, payload]) => {
      (payload?.tokens || []).forEach((token) => {
        items.push({
          id: `token-${service}-${token.id}`,
          group: 'Token',
          label: `${token.name || maskToken(token.token)} · ${getServiceDisplayLabel(service)}`,
          hint: '查看详情',
          keywords: `token ${service} ${token.name || ''}`,
          run: () => openTokenDetail(service, token.id),
        });
      });
      (payload?.keys || []).forEach((key) => {
        const keyLabel = key.email || key.key_masked || `Key #${key.id}`;
        items.push({
          id: `key-${service}-${key.id}`,
          group: 'Key',
          label: `${keyLabel} · ${getServiceDisplayLabel(service)}`,
          hint: '查看详情',
          keywords: `key ${service} ${key.email || ''} ${key.key_masked || ''}`,
          run: () => openKeyDetail(service, key.id),
        });
      });
    });
  } else {
    (latestMySearch?.tokens || []).forEach((token) => {
      items.push({
        id: `token-mysearch-${token.id}`,
        group: 'Token',
        label: `${token.name || maskToken(token.token)} · MySearch`,
        hint: '查看详情',
        keywords: `token mysearch ${token.name || ''}`,
        run: () => openTokenDetail('mysearch', token.id),
      });
    });
    items.push({
      id: 'action-console',
      group: '动作',
      label: '返回搜索控制台',
      hint: '/',
      keywords: 'console home 控制台 返回',
      run: () => { window.location.href = '/'; },
    });
    items.push({
      id: 'action-copy-env',
      group: '动作',
      label: '复制 MySearch .env 配置',
      hint: '包含通用 Token',
      keywords: 'copy env 复制 配置',
      run: () => copyMySearchEnv(null),
    });
  }
  return items;
}

function getRecentPaletteIds() {
  try {
    const parsed = JSON.parse(localStorage.getItem(PALETTE_RECENT_KEY) || '[]');
    if (!Array.isArray(parsed)) return [];
    return parsed.filter((id) => typeof id === 'string' && id).slice(0, PALETTE_RECENT_LIMIT);
  } catch (error) {
    return [];
  }
}

function rememberPaletteItem(id) {
  if (!id) return;
  const next = [id, ...getRecentPaletteIds().filter((entry) => entry !== id)].slice(0, PALETTE_RECENT_LIMIT);
  try {
    localStorage.setItem(PALETTE_RECENT_KEY, JSON.stringify(next));
  } catch (error) {
    // localStorage 不可用时放弃「最近使用」记忆。
  }
}

function withRecentPaletteItems(items) {
  const recentIds = getRecentPaletteIds();
  if (!recentIds.length) return items;
  const byId = new Map(items.map((item) => [item.id, item]));
  const recent = [];
  recentIds.forEach((id) => {
    const item = byId.get(id);
    if (item) recent.push({ ...item, group: '最近使用' });
  });
  if (!recent.length) return items;
  const recentIdsSet = new Set(recent.map((item) => item.id));
  return [...recent, ...items.filter((item) => !recentIdsSet.has(item.id))];
}

function filterCommandPaletteItems(items, query) {
  const needle = String(query || '').trim().toLowerCase();
  if (!needle) return withRecentPaletteItems(items);
  return items.filter((item) => `${item.label} ${item.hint || ''} ${item.group} ${item.keywords || ''}`.toLowerCase().includes(needle));
}

function renderCommandPalette(query) {
  const list = document.getElementById('command-palette-list');
  const input = document.getElementById('command-palette-input');
  if (!list) return;
  const visible = filterCommandPaletteItems(commandPaletteItems, query).slice(0, 12);
  commandPaletteVisible = visible;
  if (!visible.length) {
    commandPaletteActiveIndex = 0;
    list.innerHTML = '<div class="command-empty">没有匹配的命令</div>';
    input?.removeAttribute('aria-activedescendant');
    return;
  }
  if (commandPaletteActiveIndex >= visible.length) commandPaletteActiveIndex = 0;
  list.innerHTML = visible.map((item, index) => {
    const active = index === commandPaletteActiveIndex;
    return `<div role="option" id="command-option-${index}" class="command-option${active ? ' is-active' : ''}" aria-selected="${active ? 'true' : 'false'}" onclick="runCommandPaletteItem(${index})">
      <span class="command-option-main">
        <span class="command-option-group">${escapeHtml(item.group)}</span>
        <span class="command-option-label">${escapeHtml(item.label)}</span>
      </span>
      ${item.hint ? `<span class="command-option-hint">${escapeHtml(item.hint)}</span>` : ''}
    </div>`;
  }).join('');
  input?.setAttribute('aria-activedescendant', `command-option-${commandPaletteActiveIndex}`);
  const activeEl = typeof list.querySelector === 'function' ? list.querySelector('.command-option.is-active') : null;
  if (activeEl && typeof activeEl.scrollIntoView === 'function') {
    activeEl.scrollIntoView({ block: 'nearest' });
  }
}

function openCommandPalette() {
  if (!isShellVisible('dashboard')) return;
  const shell = document.getElementById('command-palette');
  if (!shell || !shell.classList.contains('hidden')) return;
  commandPaletteItems = getCommandPaletteItems();
  commandPaletteActiveIndex = 0;
  const input = document.getElementById('command-palette-input');
  if (input) input.value = '';
  renderCommandPalette('');
  rememberOverlayFocus('command-palette');
  shell.classList.remove('hidden');
  syncOverlayState();
  focusOverlay('command-palette');
}

function closeCommandPalette() {
  const shell = document.getElementById('command-palette');
  if (!shell || shell.classList.contains('hidden')) return;
  shell.classList.add('hidden');
  syncOverlayState();
  restoreOverlayFocus('command-palette');
  // 打开前焦点在 body（如 Cmd+K 直接唤起）时，隐藏输入框仍会持焦；回落到可见的触发按钮。
  if (typeof shell.contains === 'function' && shell.contains(document.activeElement)) {
    const trigger = document.querySelector('.palette-trigger, .palette-btn');
    if (trigger && typeof trigger.focus === 'function') trigger.focus({ preventScroll: true });
    else if (typeof document.activeElement?.blur === 'function') document.activeElement.blur();
  }
}

function toggleCommandPalette() {
  if (isShellVisible('command-palette')) closeCommandPalette();
  else openCommandPalette();
}

function onCommandPaletteInput(value) {
  commandPaletteActiveIndex = 0;
  renderCommandPalette(value);
}

function moveCommandPaletteActive(delta) {
  if (!commandPaletteVisible.length) return;
  const count = commandPaletteVisible.length;
  commandPaletteActiveIndex = (commandPaletteActiveIndex + delta + count) % count;
  const input = document.getElementById('command-palette-input');
  renderCommandPalette(input ? input.value : '');
}

function handleCommandPaletteKey(event) {
  if (event.key === 'ArrowDown') {
    event.preventDefault();
    moveCommandPaletteActive(1);
    return;
  }
  if (event.key === 'ArrowUp') {
    event.preventDefault();
    moveCommandPaletteActive(-1);
    return;
  }
  if (event.key === 'Enter') {
    event.preventDefault();
    runCommandPaletteItem(commandPaletteActiveIndex);
    return;
  }
  if (event.key === 'Escape') {
    event.preventDefault();
    closeCommandPalette();
  }
}

function runCommandPaletteItem(index) {
  const item = commandPaletteVisible[index];
  if (!item) return;
  rememberPaletteItem(item.id);
  closeCommandPalette();
  try {
    const result = item.run();
    if (result && typeof result.catch === 'function') {
      result.catch((error) => showToast(`命令执行失败：${error.message}`, 'error'));
    }
  } catch (error) {
    showToast(`命令执行失败：${error.message}`, 'error');
  }
}

// 键盘快捷键说明（? 或命令面板打开）。
function isEditableTarget(target) {
  if (!target || typeof target.closest !== 'function') return false;
  return Boolean(target.closest('input, textarea, select, [contenteditable="true"]'));
}

function openShortcutHelp() {
  if (!isShellVisible('dashboard')) return;
  const shell = document.getElementById('shortcut-help');
  if (!shell || !shell.classList.contains('hidden')) return;
  rememberOverlayFocus('shortcut-help');
  shell.classList.remove('hidden');
  syncOverlayState();
  focusOverlay('shortcut-help');
}

function closeShortcutHelp() {
  const shell = document.getElementById('shortcut-help');
  if (!shell || shell.classList.contains('hidden')) return;
  shell.classList.add('hidden');
  syncOverlayState();
  restoreOverlayFocus('shortcut-help');
}

function toggleShortcutHelp() {
  if (isShellVisible('shortcut-help')) closeShortcutHelp();
  else openShortcutHelp();
}

function getServiceDisplayLabel(service) {
  if (service === 'mysearch') return 'MySearch';
  return WORKSPACE_META[service]?.label || SERVICE_META[service]?.label || service;
}

// URL hash 深链：#/tavily/tokens、#/social/integration、#/overview（console）；#/install 等（/mysearch）。
function getWorkspaceTabNames(service) {
  if (service === 'social') return ['overview', 'integration'];
  if (SERVICE_META[service]) return ['overview', 'tokens', 'keys'];
  return ['overview'];
}

function parseWorkspaceHash(hash) {
  const parts = String(hash || '').replace(/^#\/?/, '').split('/').filter(Boolean);
  const service = parts[0] || '';
  if (!WORKSPACE_META[service]) return null;
  const allowed = getWorkspaceTabNames(service);
  const tab = allowed.includes(parts[1]) ? parts[1] : 'overview';
  const result = { service, tab };
  if ((tab === 'tokens' || tab === 'keys') && /^[1-9]\d*$/.test(parts[2] || '')) {
    result.detail = { kind: tab === 'tokens' ? 'token' : 'key', id: Number(parts[2]) };
  }
  return result;
}

function buildWorkspaceHash(service, tab, detail = null) {
  if (!WORKSPACE_META[service]) return '';
  if (service === 'overview') return '#/overview';
  const allowed = getWorkspaceTabNames(service);
  const safeTab = allowed.includes(tab) ? tab : 'overview';
  const base = safeTab === 'overview' ? `#/${service}` : `#/${service}/${safeTab}`;
  const id = detail ? Number(detail.id) : NaN;
  if ((safeTab === 'tokens' || safeTab === 'keys') && Number.isInteger(id) && id > 0) return `${base}/${id}`;
  return base;
}

function getActiveWorkspaceTab(service) {
  const panel = document.querySelector(`.service-panel[data-service="${service}"]`);
  const active = panel?.querySelector('.workspace-tab.is-active');
  return active?.dataset?.workspaceTab || 'overview';
}

function syncWorkspaceHash(service = activeService, options = {}) {
  if (PAGE_KIND !== 'console') return;
  const tab = getActiveWorkspaceTab(service);
  const current = typeof window !== 'undefined' && window.location ? parseWorkspaceHash(window.location.hash) : null;
  const detail = current?.detail && current.service === service && current.tab === tab ? current.detail : null;
  const nextHash = buildWorkspaceHash(service, tab, detail);
  if (!nextHash || window.location.hash === nextHash) return;
  if (options.push && typeof window.history?.pushState === 'function') {
    window.history.pushState(null, '', nextHash);
  } else if (typeof window.history?.replaceState === 'function') {
    window.history.replaceState(null, '', nextHash);
  }
}

function parseQuickstartHash(hash) {
  const parts = String(hash || '').replace(/^#\/?/, '').split('/').filter(Boolean);
  const tab = parts[0] || '';
  return ['config', 'install', 'tokens'].includes(tab) ? tab : '';
}

function parseQuickstartDetailHash(hash) {
  const parts = String(hash || '').replace(/^#\/?/, '').split('/').filter(Boolean);
  if (parts[0] !== 'tokens' || !/^[1-9]\d*$/.test(parts[1] || '')) return null;
  return { tab: 'tokens', detail: { kind: 'token', id: Number(parts[1]) } };
}

function buildQuickstartHash(tab, detail = null) {
  const safeTab = ['config', 'install', 'tokens'].includes(tab) ? tab : 'config';
  const id = detail ? Number(detail.id) : NaN;
  if (safeTab === 'tokens' && Number.isInteger(id) && id > 0) return `#/tokens/${id}`;
  return `#/${safeTab}`;
}

function syncQuickstartHash(tab) {
  if (PAGE_KIND !== 'mysearch') return;
  if (parseLogsHash(window.location.hash)) return;  // 深链加载时首轮渲染不得覆盖调用日志 hash
  if (parseDiagnosticsHash(window.location.hash)) return;
  const current = parseQuickstartDetailHash(window.location.hash);
  const detail = current?.detail && current.tab === tab ? current.detail : null;
  const nextHash = buildQuickstartHash(tab, detail);
  if (window.location.hash === nextHash) return;
  if (typeof window.history?.replaceState === 'function') {
    window.history.replaceState(null, '', nextHash);
  }
}

// 调用日志深链：#/logs?hours=168&service=all&result=failed&q=…&sort=slowest&page=2&token_id=…&endpoint=…
function parseLogsHash(hash) {
  const raw = String(hash || '').replace(/^#\/?/, '');
  if (raw !== 'logs' && !raw.startsWith('logs?')) return null;
  const options = {};
  const params = new URLSearchParams(raw.includes('?') ? raw.slice(raw.indexOf('?') + 1) : '');
  const hours = Number(params.get('hours'));
  if (USAGE_LOGS_HOURS_OPTIONS.includes(hours)) options.hours = hours;
  const service = params.get('service') || '';
  if (USAGE_LOGS_SERVICE_VALUES.includes(service)) options.service = service;
  const result = params.get('result') || '';
  if (result === 'failed' || result === 'success') options.result = result;
  const reason = (params.get('reason') || '').trim();
  if (reason) options.reason = reason;
  const q = (params.get('q') || '').trim();
  if (q) options.q = q;
  if (['slowest', 'oldest', 'failed'].includes(params.get('sort'))) options.sort = params.get('sort');
  const page = Number(params.get('page'));
  if (Number.isInteger(page) && page > 1) options.page = page;
  const pageSize = Number(params.get('page_size'));
  if (USAGE_LOGS_PAGE_SIZE_OPTIONS.includes(pageSize)) options.pageSize = pageSize;
  const tokenId = Number(params.get('token_id'));
  if (Number.isInteger(tokenId) && tokenId > 0) options.tokenId = tokenId;
  const keyId = Number(params.get('key_id'));
  if (Number.isInteger(keyId) && keyId > 0) options.keyId = keyId;
  const endpoint = (params.get('endpoint') || '').trim();
  if (endpoint) options.endpoint = endpoint;
  const minMs = Number(params.get('min_ms'));
  if (USAGE_LOGS_MIN_MS_OPTIONS.includes(minMs) && minMs > 0) options.minMs = minMs;
  const hour = (params.get('hour') || '').trim();
  const parsedHour = /^\d{4}-\d{2}-\d{2}T\d{2}$/.test(hour) ? new Date(`${hour}:00:00Z`) : null;
  if (parsedHour && !Number.isNaN(parsedHour.getTime()) && parsedHour.toISOString().slice(0, 13) === hour) {
    options.hour = hour;
  } else {
    const date = (params.get('date') || '').trim();
    const parsedDate = /^\d{4}-\d{2}-\d{2}$/.test(date) ? new Date(`${date}T00:00:00Z`) : null;
    if (parsedDate && !Number.isNaN(parsedDate.getTime()) && parsedDate.toISOString().slice(0, 10) === date) {
      options.date = date;
      const dateTo = (params.get('date_to') || '').trim();
      const parsedDateTo = /^\d{4}-\d{2}-\d{2}$/.test(dateTo) ? new Date(`${dateTo}T00:00:00Z`) : null;
      if (dateTo && parsedDateTo && !Number.isNaN(parsedDateTo.getTime()) && parsedDateTo.toISOString().slice(0, 10) === dateTo && dateTo >= date) {
        options.dateTo = dateTo;
      }
    } else {
      const month = (params.get('month') || '').trim();
      const parsedMonth = /^\d{4}-\d{2}$/.test(month) ? new Date(`${month}-01T00:00:00Z`) : null;
      if (parsedMonth && !Number.isNaN(parsedMonth.getTime()) && parsedMonth.toISOString().slice(0, 7) === month) options.month = month;
    }
  }
  return options;
}

function buildLogsHash() {
  const params = new URLSearchParams();
  params.set('hours', String(usageLogsState.hours || 168));
  params.set('service', usageLogsState.service || 'all');
  params.set('result', usageLogsState.result || 'all');
  if (usageLogsState.reason) params.set('reason', usageLogsState.reason);
  if (usageLogsState.q) params.set('q', usageLogsState.q);
  if (['slowest', 'oldest', 'failed'].includes(usageLogsState.sort)) params.set('sort', usageLogsState.sort);
  if (usageLogsState.page > 1) params.set('page', String(usageLogsState.page));
  if (usageLogsState.pageSize && usageLogsState.pageSize !== USAGE_LOGS_PAGE_SIZE) {
    params.set('page_size', String(usageLogsState.pageSize));
  }
  if (usageLogsState.tokenId !== null && usageLogsState.tokenId !== undefined) {
    params.set('token_id', String(usageLogsState.tokenId));
  }
  if (usageLogsState.keyId !== null && usageLogsState.keyId !== undefined) {
    params.set('key_id', String(usageLogsState.keyId));
  }
  if (usageLogsState.endpoint) params.set('endpoint', usageLogsState.endpoint);
  if (usageLogsState.date) params.set('date', usageLogsState.date);
  if (usageLogsState.dateTo) params.set('date_to', usageLogsState.dateTo);
  if (usageLogsState.hour) params.set('hour', usageLogsState.hour);
  if (usageLogsState.month) params.set('month', usageLogsState.month);
  if (usageLogsState.minMs > 0) params.set('min_ms', String(usageLogsState.minMs));
  return `#/logs?${params.toString()}`;
}

function syncLogsHash() {
  if (typeof window === 'undefined' || typeof window.history?.replaceState !== 'function') return;
  if (!isShellVisible('usage-logs')) return;
  const nextHash = buildLogsHash();
  if (window.location.hash === nextHash) return;
  if (!parseLogsHash(window.location.hash) && typeof window.history.pushState === 'function') {
    window.history.pushState(null, '', nextHash);  // 从工作台打开弹层留一条历史，浏览器后退即可关闭
  } else {
    window.history.replaceState(null, '', nextHash);
  }
}

function copyLogsLink() {
  syncLogsHash();
  return copyCurrentViewLink();
}

// 请求诊断深链：#/diagnostics?service=tavily&hours=24&outcome=error&q=rate_limited&limit=50
function parseDiagnosticsHash(hash) {
  const raw = String(hash || '').replace(/^#\/?/, '');
  if (raw !== 'diagnostics' && !raw.startsWith('diagnostics?')) return null;
  const options = {};
  const params = new URLSearchParams(raw.includes('?') ? raw.slice(raw.indexOf('?') + 1) : '');
  const service = params.get('service') || '';
  if (['mysearch', 'tavily', 'exa', 'firecrawl', 'social'].includes(service)) options.service = service;
  const hours = Number(params.get('hours'));
  if ([1, 24, 168, 720].includes(hours)) options.hours = hours;
  const outcome = params.get('outcome') || '';
  if (['success', 'empty', 'degraded', 'unavailable', 'error', 'deadline', 'cancelled'].includes(outcome)) options.outcome = outcome;
  const q = (params.get('q') || '').trim();
  if (q) options.q = q;
  const limit = Number(params.get('limit'));
  if ([20, 50, 100].includes(limit)) options.limit = limit;
  return options;
}

function buildDiagnosticsHash() {
  const params = new URLSearchParams();
  params.set('service', String(diagnosticsService || 'mysearch'));
  const hours = Number(document.getElementById('diagnostics-hours')?.value);
  params.set('hours', String([1, 24, 168, 720].includes(hours) ? hours : 24));
  const outcome = document.getElementById('diagnostics-outcome')?.value || '';
  if (outcome) params.set('outcome', outcome);
  const q = (document.getElementById('diagnostics-q')?.value || '').trim();
  if (q) params.set('q', q);
  const limit = Number(document.getElementById('diagnostics-limit')?.value);
  if ([50, 100].includes(limit)) params.set('limit', String(limit));
  return `#/diagnostics?${params.toString()}`;
}

function syncDiagnosticsHash() {
  if (typeof window === 'undefined' || typeof window.history?.replaceState !== 'function') return;
  const shell = document.getElementById('detail-drawer');
  if (!shell || shell.classList.contains('hidden') || shell.dataset.kind !== 'diagnostics') return;
  const nextHash = buildDiagnosticsHash();
  if (window.location?.hash === nextHash) return;
  if (!parseDiagnosticsHash(window.location?.hash) && typeof window.history.pushState === 'function') {
    window.history.pushState(null, '', nextHash);
  } else {
    window.history.replaceState(null, '', nextHash);
  }
}

function clearDiagnosticsHash() {
  if (typeof window === 'undefined' || !window.location) return;
  if (!parseDiagnosticsHash(window.location.hash)) return;
  if (PAGE_KIND === 'console') {
    syncWorkspaceHash(activeService);
    return;
  }
  const nextHash = `#/${activeQuickstartTab}`;
  if (typeof window.history?.replaceState === 'function' && window.location.hash !== nextHash) {
    window.history.replaceState(null, '', nextHash);
  }
}

function copyDiagnosticsLink() {
  syncDiagnosticsHash();
  return copyCurrentViewLink();
}

function restorePageHash() {
  if (typeof window === 'undefined' || !window.location) return;
  if (!parseLogsHash(window.location.hash)) return;
  if (PAGE_KIND === 'console') {
    syncWorkspaceHash(activeService);
    return;
  }
  const nextHash = `#/${activeQuickstartTab}`;
  if (typeof window.history?.replaceState === 'function' && window.location.hash !== nextHash) {
    window.history.replaceState(null, '', nextHash);
  }
}

function openLogsFromHash(options) {
  if (PAGE_KIND === 'mysearch') openUsageLogs({ ...options, service: 'mysearch' });
  else openUsageLogs(options);
}

function applyHash(hash) {
  const logsOptions = parseLogsHash(hash);
  if (logsOptions) {
    openLogsFromHash(logsOptions);
    return true;
  }
  const diagnosticsOptions = parseDiagnosticsHash(hash);
  if (diagnosticsOptions) {
    openRequestDiagnostics(diagnosticsOptions);
    return true;
  }
  if (isShellVisible('usage-logs')) closeUsageLogs();
  const detailShell = document.getElementById('detail-drawer');
  const workspaceParsed = PAGE_KIND === 'console' ? parseWorkspaceHash(hash) : null;
  const quickstartParsed = PAGE_KIND === 'mysearch' ? parseQuickstartDetailHash(hash) : null;
  if (isShellVisible('detail-drawer')) {
    const kind = detailShell?.dataset?.kind;
    if (kind === 'diagnostics') closeDetailDrawer({ preserveHash: true });
    else if (kind === 'token' || kind === 'key') {
      const sameConsole = workspaceParsed?.detail && workspaceParsed.detail.kind === kind
        && Number(workspaceParsed.detail.id) === Number(detailShell?.dataset?.resourceId);
      const sameQuickstart = quickstartParsed?.detail && kind === 'token'
        && Number(quickstartParsed.detail.id) === Number(detailShell?.dataset?.resourceId);
      if (!sameConsole && !sameQuickstart) closeDetailDrawer({ preserveHash: true });
    }
  }
  const applied = applyWorkspaceHash(hash);
  if (workspaceParsed?.detail) {
    openWorkspaceDetail(workspaceParsed.detail.kind, workspaceParsed.service, workspaceParsed.detail.id);
  } else if (quickstartParsed?.detail) {
    openWorkspaceDetail(quickstartParsed.detail.kind, 'mysearch', quickstartParsed.detail.id);
  }
  return applied;
}

function applyInitialLogsHash() {
  if (typeof window === 'undefined' || !window.location) return false;
  const diagnosticsOptions = parseDiagnosticsHash(window.location.hash);
  if (diagnosticsOptions) {
    openRequestDiagnostics(diagnosticsOptions);
    return true;
  }
  const options = parseLogsHash(window.location.hash);
  if (options) {
    openLogsFromHash(options);
    return true;
  }
  if (PAGE_KIND === 'console') {
    const parsed = parseWorkspaceHash(window.location.hash);
    if (parsed?.detail) {
      openWorkspaceDetail(parsed.detail.kind, parsed.service, parsed.detail.id);
      return true;
    }
  } else if (PAGE_KIND === 'mysearch') {
    const parsed = parseQuickstartDetailHash(window.location.hash);
    if (parsed?.detail) {
      openWorkspaceDetail(parsed.detail.kind, 'mysearch', parsed.detail.id);
      return true;
    }
  }
  return false;
}

function applyWorkspaceHash(hash) {
  if (PAGE_KIND === 'console') {
    const parsed = parseWorkspaceHash(hash);
    if (!parsed) return false;
    if (parsed.service !== activeService) {
      setActiveService(parsed.service, { fromHash: true });
    }
    setWorkspaceTab(parsed.service, parsed.tab);
    return true;
  }
  const tab = parseQuickstartHash(hash);
  if (!tab) return false;
  setQuickstartTab(tab, false);
  return true;
}

function initWorkspaceHash() {
  if (parseLogsHash(window.location.hash)) return;  // 调用日志深链在登录/首轮刷新后由 applyInitialLogsHash 打开
  if (parseDiagnosticsHash(window.location.hash)) return;
  if (PAGE_KIND === 'console') {
    const parsed = parseWorkspaceHash(window.location.hash);
    if (parsed) {
      activeService = parsed.service;
      try {
        localStorage.setItem(ACTIVE_SERVICE_KEY, activeService);
      } catch (error) {
        // localStorage 不可用时只保留本次会话状态。
      }
      applyActiveService();
      setWorkspaceTab(parsed.service, parsed.tab);
    }
    syncWorkspaceHash(activeService);
    return;
  }
  const tab = parseQuickstartHash(window.location.hash);
  if (tab) activeQuickstartTab = tab;
  syncQuickstartHash(activeQuickstartTab);
}

async function copyCurrentViewLink() {
  try {
    await writeClipboardText(window.location.href);
    showToast('已复制当前视图链接', 'success');
  } catch (error) {
    showToast(`复制失败：${error.message}`, 'error');
  }
}

function handleTrendChartKey(event) {
  if (event.key === 'Enter' || event.key === ' ') {
    const column = event.target;
    if (!column || typeof column.onclick !== 'function') return false;
    event.preventDefault();
    column.onclick();
    return true;
  }
  const isPrev = event.key === 'ArrowLeft' || event.key === 'ArrowUp';
  const isNext = event.key === 'ArrowRight' || event.key === 'ArrowDown';
  const isHome = event.key === 'Home';
  const isEnd = event.key === 'End';
  if (!isPrev && !isNext && !isHome && !isEnd) return false;
  const chart = event.target?.closest?.('.trend-chart');
  if (!chart) return false;
  const columns = Array.from(chart.querySelectorAll('.trend-col'));
  const index = columns.indexOf(event.target);
  if (index === -1) return false;
  event.preventDefault();
  let target = index;
  if (isHome) target = 0;
  else if (isEnd) target = columns.length - 1;
  else if (isPrev) target = (index - 1 + columns.length) % columns.length;
  else target = (index + 1) % columns.length;
  columns.forEach((column, columnIndex) => {
    column.tabIndex = columnIndex === target ? 0 : -1;
  });
  columns[target].focus();
  return true;
}

function getServicePayload(service) {
  if (service === 'mysearch') return latestMySearch || {};
  if (service === 'social') return latestSocial || {};
  return latestServices[service] || {};
}

function getTokenTableState(service) {
  if (!tableControls.tokens[service]) {
    tableControls.tokens[service] = { search: '', sort: 'risk' };
  }
  return tableControls.tokens[service];
}

function getKeyTableState(service) {
  if (!tableControls.keys[service]) {
    tableControls.keys[service] = { search: '', filter: 'all', sort: 'risk', page: 1, pageSize: null };
  }
  return tableControls.keys[service];
}

function defaultKeyPageSize() {
  return window.matchMedia('(max-width: 720px)').matches ? MOBILE_KEY_PAGE_SIZE : KEY_PAGE_SIZE;
}

function getKeyPageSize(service) {
  const state = service ? getKeyTableState(service) : null;
  if (state && KEY_PAGE_SIZE_OPTIONS.includes(state.pageSize)) return state.pageSize;
  return defaultKeyPageSize();
}

function setKeyPageSize(service, value) {
  const size = Number(value);
  if (!KEY_PAGE_SIZE_OPTIONS.includes(size)) return;
  const state = getKeyTableState(service);
  state.pageSize = size;
  state.page = 1;
  renderKeys(service, getServicePayload(service).keys || []);
}

const keySelections = {};

function getSelectedKeyIds(service) {
  if (!keySelections[service]) keySelections[service] = new Set();
  return keySelections[service];
}

function pruneKeySelection(service, keys) {
  const selected = getSelectedKeyIds(service);
  if (!selected.size) return;
  const existing = new Set((keys || []).map((key) => Number(key.id)));
  for (const id of [...selected]) {
    if (!existing.has(Number(id))) selected.delete(id);
  }
}

function syncKeyBulkBar(service, state) {
  const bar = document.getElementById(`key-bulk-bar-${service}`);
  if (bar) bar.classList.toggle('hidden', state.selectedCount === 0);
  const count = document.getElementById(`key-bulk-count-${service}`);
  if (count) count.textContent = `已选 ${fmtNum(state.selectedCount)} 个 Key`;
  const pageButton = document.getElementById(`key-bulk-page-${service}`);
  if (pageButton) pageButton.textContent = state.allVisibleSelected ? '取消本页' : '全选本页';
  const selectAll = document.getElementById(`key-select-all-${service}`);
  if (selectAll) {
    selectAll.checked = Boolean(state.hasVisible && state.allVisibleSelected);
    selectAll.indeterminate = Boolean(state.hasVisible && state.selectedOnPage > 0 && !state.allVisibleSelected);
  }
}

function toggleKeySelection(service, keyId, checked) {
  const selected = getSelectedKeyIds(service);
  const id = Number(keyId);
  if (checked) selected.add(id); else selected.delete(id);
  renderKeys(service, getServicePayload(service).keys || []);
}

function setVisibleKeysSelected(service, checked) {
  const selected = getSelectedKeyIds(service);
  document.querySelectorAll(`#keys-body-${service} input.key-select`).forEach((input) => {
    const id = Number(input.dataset?.keyId);
    if (!Number.isFinite(id)) return;
    if (checked) selected.add(id); else selected.delete(id);
  });
  renderKeys(service, getServicePayload(service).keys || []);
}

function toggleVisibleKeysSelection(service) {
  const inputs = [...document.querySelectorAll(`#keys-body-${service} input.key-select`)];
  const allSelected = inputs.length > 0 && inputs.every((input) => input.checked);
  setVisibleKeysSelected(service, !allSelected);
}

function toggleFilteredKeysSelection(service) {
  const selected = getSelectedKeyIds(service);
  const keys = getServicePayload(service).keys || [];
  const filtered = getFilteredKeys(service, keys);
  if (!filtered.length) return;
  const allSelected = filtered.every((key) => selected.has(Number(key.id)));
  filtered.forEach((key) => {
    const id = Number(key.id);
    if (!Number.isFinite(id)) return;
    if (allSelected) selected.delete(id); else selected.add(id);
  });
  renderKeys(service, keys);
}

function csvSafeCell(value) {
  let text = String(value ?? '');
  if (/^[=+\-@]/.test(text)) text = `'${text}`;
  if (/[",\n\r]/.test(text)) text = `"${text.replaceAll('"', '""')}"`;
  return text;
}

function buildKeysCsv(keys) {
  const header = [
    'id', 'service', 'email', 'key_masked', 'active', 'disabled_reason', 'remaining',
    'total_used', 'total_failed', 'success_rate', 'last_used_at', 'usage_synced_at',
    'usage_sync_error', 'created_at',
  ];
  const rows = (keys || []).map((key) => {
    const remaining = getKeyRemaining(key);
    return [
      key.id,
      key.service,
      key.email || '',
      key.key_masked || maskToken(key.key),
      Number(key.active) === 1 ? 1 : 0,
      key.disabled_reason || '',
      Number.isFinite(remaining) ? remaining : '',
      key.total_used || 0,
      key.total_failed || 0,
      formatSuccessRate(key.total_used, key.total_failed),
      key.last_used_at || '',
      key.usage_synced_at || '',
      key.usage_sync_error || '',
      key.created_at || '',
    ].map(csvSafeCell).join(',');
  });
  return [header.join(','), ...rows].join('\r\n') + '\r\n';
}

function exportFilteredKeys(service) {
  const keys = getServicePayload(service).keys || [];
  const filtered = getFilteredKeys(service, keys);
  if (!filtered.length) {
    showToast('当前筛选没有可导出的 Key', 'warn');
    return;
  }
  const csv = `\ufeff${buildKeysCsv(filtered)}`;
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `mysearch-keys-${service}-${utcDateString(0)}.csv`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
  showToast(`已导出 ${filtered.length} 个 Key`, 'success');
}

function buildTokensCsv(service, tokens) {
  const header = [
    'id', 'service', 'name', 'token_masked', 'today_success', 'today_failed', 'today_success_rate',
    'month_success', 'month_failed', 'month_success_rate', 'hour_count', 'created_at',
  ];
  const rows = (tokens || []).map((token) => {
    const stats = token.stats || {};
    return [
      token.id,
      token.service || service,
      token.name || '',
      token.token ? maskToken(token.token) : '',
      stats.today_success || 0,
      stats.today_failed || 0,
      formatSuccessRate(stats.today_success, stats.today_failed),
      stats.month_success || 0,
      stats.month_failed || 0,
      formatSuccessRate(stats.month_success, stats.month_failed),
      stats.hour_count || 0,
      token.created_at || '',
    ].map(csvSafeCell).join(',');
  });
  return [header.join(','), ...rows].join('\r\n') + '\r\n';
}

function exportFilteredTokens(service) {
  const tokens = getServicePayload(service).tokens || [];
  const filtered = getFilteredTokens(service, tokens);
  if (!filtered.length) {
    showToast('当前筛选没有可导出的 Token', 'warn');
    return;
  }
  const csv = `﻿${buildTokensCsv(service, filtered)}`;
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `mysearch-tokens-${service}-${utcDateString(0)}.csv`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
  showToast(`已导出 ${filtered.length} 个 Token`, 'success');
}

function syncKeyFilterSelectButton(service, filtered, selected) {
  const button = document.getElementById(`key-select-filtered-${service}`);
  if (!button) return;
  const count = filtered.length;
  const allSelected = count > 0 && filtered.every((key) => selected.has(Number(key.id)));
  button.disabled = count === 0;
  button.textContent = allSelected ? '取消筛选结果' : `全选筛选结果（${fmtNum(count)}）`;
}

function clearKeySelection(service) {
  getSelectedKeyIds(service).clear();
  renderKeys(service, getServicePayload(service).keys || []);
}

function parseTimeValue(value) {
  if (!value) return 0;
  const stamp = Date.parse(value);
  return Number.isFinite(stamp) ? stamp : 0;
}

function getTokenActivity(token) {
  const stats = token?.stats || {};
  return Number(stats.hour_count || 0) * 1000000
    + (Number(stats.today_success || 0) + Number(stats.today_failed || 0)) * 1000
    + Number(stats.month_success || 0)
    + Number(stats.month_failed || 0);
}

function getKeyRemaining(key) {
  if (key.usage_key_remaining !== null && key.usage_key_remaining !== undefined) {
    return Number(key.usage_key_remaining || 0);
  }
  if (key.usage_account_remaining !== null && key.usage_account_remaining !== undefined) {
    return Number(key.usage_account_remaining || 0);
  }
  return Number.POSITIVE_INFINITY;
}

function getTokenRiskScore(token) {
  const stats = token?.stats || {};
  const failed = Number(stats.today_failed || 0);
  const success = Number(stats.today_success || 0);
  const today = failed + success;
  const hour = Number(stats.hour_count || 0);
  let score = failed * 1000;
  if (failed > 0 && failed >= Math.max(success, 1)) {
    score += 300000;
  } else if (failed > 0) {
    score += 120000;
  }
  if (today >= 120 || hour >= 24) {
    score += 40000;
  }
  score += hour * 100 + today;
  return score;
}

function getKeyRiskScore(service, key) {
  let score = 0;
  const remaining = getKeyRemaining(key);
  const failed = Number(key.total_failed || 0);
  const used = Number(key.total_used || 0);
  if (String(key.usage_sync_error || '').trim()) {
    score += 500000;
  }
  const availability = getKeyAvailability(key);
  if (!availability.schedulable || availability.restricted) {
    score += 300000;
  }
  if (Number.isFinite(remaining)) {
    score += Math.max(0, 200000 - Math.min(200000, remaining));
  }
  if (failed > used && failed > 0) {
    score += 80000;
  }
  if (service === 'exa' && used >= 24) {
    score += 30000;
  }
  score += failed * 1000;
  score += Math.max(0, 200 - Math.min(200, used));
  return score;
}

function hasKeyIssue(service, key) {
  return Boolean(getKeyRowClass(service, key));
}

function getTokenRowClass(token) {
  const stats = token?.stats || {};
  const failed = Number(stats.today_failed || 0);
  const success = Number(stats.today_success || 0);
  const today = failed + success;
  const hour = Number(stats.hour_count || 0);
  if (failed > 0 && failed >= Math.max(success, 1)) {
    return 'is-danger';
  }
  if (today >= 120 || hour >= 24) {
    return 'is-busy';
  }
  if (failed > 0) {
    return 'is-warn';
  }
  return '';
}

function getKeyRowClass(service, key) {
  if (String(key.usage_sync_error || '').trim()) {
    return 'is-danger';
  }
  const availability = getKeyAvailability(key);
  if (!availability.active) {
    return 'is-off';
  }
  if (!availability.schedulable || availability.restricted) {
    return 'is-warn';
  }
  const remaining = getKeyRemaining(key);
  if (Number.isFinite(remaining) && remaining <= 100) {
    return 'is-warn';
  }
  if (Number(key.total_failed || 0) > Number(key.total_used || 0) && Number(key.total_failed || 0) > 0) {
    return 'is-warn';
  }
  if (service === 'exa' && Number(key.total_used || 0) >= 24) {
    return 'is-busy';
  }
  return '';
}

function getKeyAvailability(key) {
  const active = Number(key?.active) === 1;
  const reason = String(key?.disabled_reason || '').trim();
  const scheduleUntil = String(key?.schedule_until || '').trim();
  const untilMs = scheduleUntil ? Date.parse(scheduleUntil) : Number.NaN;
  const coolingDown = active && Number.isFinite(untilMs) && untilMs > Date.now();
  if (coolingDown) {
    return {
      active,
      schedulable: false,
      reason: reason || 'rate_limited',
      label: '限流冷却',
      detail: `恢复 ${formatTime(scheduleUntil)}`,
      actionLabel: '立即恢复',
    };
  }
  if (active) {
    const blocked = Object.keys(key.blocked_operations || {});
    if (blocked.length) {
      const schedulable = (key.available_operations || []).length > 0;
      return {
        active,
        schedulable,
        restricted: true,
        reason: 'team_blocked',
        label: schedulable ? '部分端点受限' : '端点受限',
        detail: `已隔离：${blocked.join(' / ')}`,
        actionLabel: schedulable ? '禁用' : '恢复端点',
      };
    }
    return {
      active,
      schedulable: true,
      reason: '',
      label: '可调度',
      detail: '调度资格不代表实时健康',
      actionLabel: '禁用',
    };
  }
  const labels = {
    quota_exhausted: '额度耗尽',
    auth_rejected: '凭证失效',
    sponsor_verification_expired: '赞助验证过期',
    unverified_credit_limit_reached: '未验证额度用尽',
    account_holder_blocked: '持有人已封禁',
    account_banned: '账户被封禁',
    pay_as_you_go_limit: '按量付费上限',
    api_key_budget_exceeded: 'Key 预算用尽',
    team_budget_exceeded: '团队预算用尽',
    manual: '手动禁用',
    repeated_failure: '连续失败',
    legacy_failure_threshold: '历史失败停用',
  };
  return {
    active,
    schedulable: false,
    reason,
    label: labels[reason] || '禁用',
    detail: key?.disabled_at ? `隔离 ${formatTime(key.disabled_at)}` : '不参与调度',
    actionLabel: '启用',
  };
}

function getFilteredTokens(service, tokens) {
  const state = getTokenTableState(service);
  const keyword = (state.search || '').trim().toLowerCase();
  let items = [...(tokens || [])];
  if (keyword) {
    items = items.filter((token) => {
      const haystack = [
        token.id,
        token.name,
        token.token,
        token.created_at,
      ].map((value) => String(value || '').toLowerCase()).join(' ');
      return haystack.includes(keyword);
    });
  }

  items.sort((left, right) => {
    if (state.sort === 'risk') {
      const riskDelta = getTokenRiskScore(right) - getTokenRiskScore(left);
      if (riskDelta !== 0) return riskDelta;
      const todayDelta = (Number(right?.stats?.today_failed || 0) + Number(right?.stats?.today_success || 0))
        - (Number(left?.stats?.today_failed || 0) + Number(left?.stats?.today_success || 0));
      if (todayDelta !== 0) return todayDelta;
      return parseTimeValue(right.created_at) - parseTimeValue(left.created_at);
    }
    if (state.sort === 'name') {
      return String(left.name || left.token || '').localeCompare(String(right.name || right.token || ''), 'zh-CN');
    }
    if (state.sort === 'rate') {
      const leftRate = successRateRatio(left?.stats?.month_success, left?.stats?.month_failed);
      const rightRate = successRateRatio(right?.stats?.month_success, right?.stats?.month_failed);
      if (leftRate === null && rightRate !== null) return 1;
      if (rightRate === null && leftRate !== null) return -1;
      if (leftRate !== null && rightRate !== null && rightRate !== leftRate) return leftRate - rightRate;
      const leftMonth = Number(left?.stats?.month_success || 0) + Number(left?.stats?.month_failed || 0);
      const rightMonth = Number(right?.stats?.month_success || 0) + Number(right?.stats?.month_failed || 0);
      if (rightMonth !== leftMonth) return rightMonth - leftMonth;
      return parseTimeValue(right.created_at) - parseTimeValue(left.created_at);
    }
    if (state.sort === 'today') {
      const leftToday = Number(left?.stats?.today_success || 0) + Number(left?.stats?.today_failed || 0);
      const rightToday = Number(right?.stats?.today_success || 0) + Number(right?.stats?.today_failed || 0);
      if (rightToday !== leftToday) return rightToday - leftToday;
      return parseTimeValue(right.created_at) - parseTimeValue(left.created_at);
    }
    if (state.sort === 'month') {
      const leftMonth = Number(left?.stats?.month_success || 0) + Number(left?.stats?.month_failed || 0);
      const rightMonth = Number(right?.stats?.month_success || 0) + Number(right?.stats?.month_failed || 0);
      if (rightMonth !== leftMonth) return rightMonth - leftMonth;
      return parseTimeValue(right.created_at) - parseTimeValue(left.created_at);
    }
    const delta = getTokenActivity(right) - getTokenActivity(left);
    if (delta !== 0) return delta;
    return parseTimeValue(right.created_at) - parseTimeValue(left.created_at);
  });
  return items;
}

function getFilteredKeys(service, keys) {
  const state = getKeyTableState(service);
  const keyword = (state.search || '').trim().toLowerCase();
  let items = [...(keys || [])];

  if (keyword) {
    items = items.filter((key) => {
      const haystack = [
        key.id,
        key.key,
        key.key_masked,
        key.email,
        key.last_used_at,
      ].map((value) => String(value || '').toLowerCase()).join(' ');
      return haystack.includes(keyword);
    });
  }

  if (state.filter === 'active') {
    items = items.filter((key) => {
      const availability = getKeyAvailability(key);
      return availability.schedulable && !availability.restricted;
    });
  } else if (state.filter === 'disabled') {
    items = items.filter((key) => Number(key.active) !== 1);
  } else if (state.filter === 'error') {
    items = items.filter((key) => Boolean((key.usage_sync_error || '').trim()));
  } else if (state.filter === 'low') {
    items = items.filter((key) => {
      const remaining = getKeyRemaining(key);
      return Number.isFinite(remaining) && remaining <= 100;
    });
  } else if (state.filter === 'issue') {
    items = items.filter((key) => hasKeyIssue(service, key));
  }

  items.sort((left, right) => {
    if (state.sort === 'risk') {
      const riskDelta = getKeyRiskScore(service, right) - getKeyRiskScore(service, left);
      if (riskDelta !== 0) return riskDelta;
      return parseTimeValue(right.last_used_at) - parseTimeValue(left.last_used_at);
    }
    if (state.sort === 'usage') {
      const usageDelta = Number(right.total_used || 0) - Number(left.total_used || 0);
      if (usageDelta !== 0) return usageDelta;
      return parseTimeValue(right.last_used_at) - parseTimeValue(left.last_used_at);
    }
    if (state.sort === 'rate') {
      const leftRate = successRateRatio(left.total_used, left.total_failed);
      const rightRate = successRateRatio(right.total_used, right.total_failed);
      if (leftRate === null && rightRate !== null) return 1;
      if (rightRate === null && leftRate !== null) return -1;
      if (leftRate !== null && rightRate !== null && rightRate !== leftRate) return leftRate - rightRate;
      const usageDelta = Number(right.total_used || 0) - Number(left.total_used || 0);
      if (usageDelta !== 0) return usageDelta;
      return parseTimeValue(right.last_used_at) - parseTimeValue(left.last_used_at);
    }
    if (state.sort === 'quota') {
      const quotaDelta = getKeyRemaining(left) - getKeyRemaining(right);
      if (quotaDelta !== 0) return quotaDelta;
      return parseTimeValue(right.last_used_at) - parseTimeValue(left.last_used_at);
    }
    return parseTimeValue(right.last_used_at) - parseTimeValue(left.last_used_at);
  });
  return items;
}

function closeAppDialog(result = false) {
  const shell = document.getElementById('app-dialog');
  if (!shell) return;
  shell.classList.add('hidden');
  syncOverlayState();
  restoreOverlayFocus('app-dialog');
  if (appDialogResolver) {
    const resolve = appDialogResolver;
    appDialogResolver = null;
    resolve(result);
  }
}

function showConfirmDialog({
  title = '请确认操作',
  message = '确认后会继续执行当前操作。',
  confirmText = '确认',
  cancelText = '取消',
  tone = 'info',
  kicker = 'Action Required',
} = {}) {
  const shell = document.getElementById('app-dialog');
  if (!shell) return Promise.resolve(false);
  const preferCancelFocus = tone === 'danger' && Boolean(cancelText);
  rememberOverlayFocus('app-dialog');
  document.getElementById('app-dialog-kicker').textContent = kicker;
  document.getElementById('app-dialog-title').textContent = title;
  document.getElementById('app-dialog-message').textContent = message;
  shell.dataset.tone = tone;
  document.getElementById('app-dialog-actions').innerHTML = `
    ${cancelText ? `<button class="btn btn-soft" type="button"${preferCancelFocus ? ' data-overlay-autofocus="true"' : ''} onclick="closeAppDialog(false)">${escapeHtml(cancelText)}</button>` : ''}
    <button class="btn ${tone === 'danger' ? 'btn-danger' : 'btn-primary'}" type="button"${preferCancelFocus ? '' : ' data-overlay-autofocus="true"'} onclick="closeAppDialog(true)">${escapeHtml(confirmText)}</button>
  `;
  shell.classList.remove('hidden');
  syncOverlayState();
  focusOverlay('app-dialog');
  return new Promise((resolve) => {
    appDialogResolver = resolve;
  });
}

function openDetailDrawer({
  kicker = 'Detail',
  title = '查看详情',
  subtitle = '',
  tone = 'info',
  summaryHtml = '',
  bodyHtml = '',
  actionsHtml = '',
  kind = '',
  resourceId = '',
} = {}) {
  const shell = document.getElementById('detail-drawer');
  if (!shell) return;
  diagnosticsLoadGeneration += 1;
  rememberOverlayFocus('detail-drawer');
  shell.dataset.tone = tone;
  shell.dataset.kind = kind;
  shell.dataset.resourceId = resourceId ? String(resourceId) : '';
  document.getElementById('detail-drawer-kicker').textContent = kicker;
  document.getElementById('detail-drawer-title').textContent = title;
  document.getElementById('detail-drawer-subtitle').textContent = subtitle;
  document.getElementById('detail-drawer-summary').innerHTML = summaryHtml;
  document.getElementById('detail-drawer-body').innerHTML = bodyHtml;
  document.getElementById('detail-drawer-actions').innerHTML = actionsHtml;
  shell.classList.remove('hidden');
  syncOverlayState();
  // r7 U3: 焦点落到标题（programmatic focus）而非关闭按钮，避免 Tab 立即跳到末尾。
  // 标题节点加 tabindex=-1 才能 .focus()，但不出现在 Tab 序列里。
  const titleEl = document.getElementById('detail-drawer-title');
  if (titleEl) {
    titleEl.setAttribute('tabindex', '-1');
    titleEl.focus();
  } else {
    focusOverlay('detail-drawer');
  }
}

function closeDetailDrawer(options = {}) {
  const shell = document.getElementById('detail-drawer');
  if (!shell) return;
  const wasDiagnostics = shell.dataset.kind === 'diagnostics';
  const wasResource = shell.dataset.kind === 'token' || shell.dataset.kind === 'key';
  diagnosticsLoadGeneration += 1;
  shell.classList.add('hidden');
  shell.dataset.kind = '';
  shell.dataset.resourceId = '';
  document.getElementById('detail-drawer-summary').innerHTML = '';
  document.getElementById('detail-drawer-body').innerHTML = '';
  document.getElementById('detail-drawer-actions').innerHTML = '';
  syncOverlayState();
  restoreOverlayFocus('detail-drawer');
  if (wasDiagnostics) clearDiagnosticsHash();
  else if (wasResource && !options.preserveHash) clearResourceHash();
}

function ensureResourceWorkspace(service, tab) {
  if (PAGE_KIND === 'mysearch') {
    if (service === 'mysearch' && tab === 'tokens' && activeQuickstartTab !== 'tokens') setQuickstartTab('tokens', false);
    return;
  }
  if (PAGE_KIND !== 'console' || !WORKSPACE_META[service] || service === 'overview') return;
  if (activeService !== service) setActiveService(service);
  if (getActiveWorkspaceTab(service) !== tab) setWorkspaceTab(service, tab);
}

function syncResourceHash(service, kind, id) {
  const numericId = Number(id);
  if (!Number.isInteger(numericId) || numericId <= 0) return;
  if (PAGE_KIND === 'mysearch') {
    if (service !== 'mysearch' || kind !== 'token') return;
    if (typeof window === 'undefined' || typeof window.history?.pushState !== 'function') return;
    const nextHash = buildQuickstartHash('tokens', { id: numericId });
    if (!nextHash || window.location?.hash === nextHash) return;
    if (parseQuickstartDetailHash(window.location?.hash)) {
      window.history.replaceState(null, '', nextHash);
    } else {
      window.history.pushState(null, '', nextHash);
    }
    return;
  }
  if (PAGE_KIND !== 'console' || !WORKSPACE_META[service] || service === 'overview') return;
  if (typeof window === 'undefined' || typeof window.history?.pushState !== 'function') return;
  const tab = kind === 'token' ? 'tokens' : 'keys';
  const nextHash = buildWorkspaceHash(service, tab, { id: numericId });
  if (!nextHash || window.location?.hash === nextHash) return;
  const parsed = parseWorkspaceHash(window.location?.hash);
  if (parsed?.detail) {
    window.history.replaceState(null, '', nextHash);
  } else {
    window.history.pushState(null, '', nextHash);
  }
}

function clearResourceHash() {
  if (typeof window === 'undefined' || !window.location) return;
  if (PAGE_KIND === 'mysearch') {
    const parsed = parseQuickstartDetailHash(window.location.hash);
    if (!parsed?.detail) return;
    const nextHash = buildQuickstartHash(parsed.tab);
    if (typeof window.history?.replaceState === 'function' && window.location.hash !== nextHash) {
      window.history.replaceState(null, '', nextHash);
    }
    return;
  }
  if (PAGE_KIND !== 'console') return;
  const parsed = parseWorkspaceHash(window.location.hash);
  if (!parsed?.detail) return;
  const nextHash = buildWorkspaceHash(parsed.service, parsed.tab);
  if (!nextHash) return;
  if (typeof window.history?.replaceState === 'function' && window.location.hash !== nextHash) {
    window.history.replaceState(null, '', nextHash);
  }
}

function openWorkspaceDetail(kind, service, id) {
  if (kind === 'token') return openTokenDetail(service, id);
  if (kind === 'key') return openKeyDetail(service, id);
  return false;
}

function summaryCard(label, value, hint = '', options = {}) {
  const valueClass = options.valueClass ? ` ${options.valueClass}` : '';
  const hintClass = options.hintClass ? ` ${options.hintClass}` : '';
  return `
    <div class="settings-summary-card">
      <div class="label">${escapeHtml(label)}</div>
      <div class="value${valueClass}">${escapeHtml(value)}</div>
      <div class="hint${hintClass}">${escapeHtml(hint)}</div>
    </div>
  `;
}

function drawerMetric(label, value, hint = '') {
  return `
    <div class="drawer-metric">
      <div class="label">${escapeHtml(label)}</div>
      <div class="value">${escapeHtml(value)}</div>
      <div class="hint">${escapeHtml(hint)}</div>
    </div>
  `;
}

function drawerSection(title, body) {
  return `
    <section class="drawer-section">
      <h4>${escapeHtml(title)}</h4>
      <div class="drawer-section-body">${body}</div>
    </section>
  `;
}

function diagnosticDuration(value) {
  return typeof value === 'number' && Number.isFinite(value) ? `${fmtNum(value)} ms` : '未知';
}

function renderDiagnosticDistribution(values, emptyText, options = {}) {
  const entries = Object.entries(values || {});
  if (!entries.length) return `<span class="hint">${escapeHtml(emptyText)}</span>`;
  return entries.map(([name, count]) => {
    const content = `${escapeHtml(name)} · ${escapeHtml(fmtNum(count))}`;
    const active = options.active !== undefined && options.active !== null && String(options.active) !== ''
      && String(options.active) === String(name);
    const buttonClass = `tag tag-button${active ? ' is-active' : ''}`;
    const pressed = active ? 'true' : 'false';
    if (options.kind === 'outcome') {
      return `<button type="button" class="${buttonClass}" aria-pressed="${pressed}" title="按此结果筛选逻辑请求" onclick="applyDiagnosticOutcome(${escapeHtml(JSON.stringify(String(name)))})">${content}</button>`;
    }
    if (options.kind === 'reason') {
      return `<button type="button" class="${buttonClass}" aria-pressed="${pressed}" title="按此失败原因筛选逻辑请求" onclick="applyDiagnosticReason(${escapeHtml(JSON.stringify(String(name)))})">${content}</button>`;
    }
    return `<span class="tag">${content}</span>`;
  }).join(' ');
}

function renderDiagnosticSummary(title, summary, hint, options = {}) {
  const providerEntries = Object.entries(summary.providers || {});
  const showProviders = providerEntries.length > 0 && (!options.service || options.service === 'mysearch');
  const providerBlock = showProviders
    ? `<div><strong>按 Provider 分布</strong><p>${providerEntries.map(([provider, data]) => {
      const normalized = provider === 'xai' ? 'social' : provider;
      const label = getServiceDisplayLabel(normalized);
      const active = options.service === normalized;
      const rate = formatSuccessRate(data.success_count, data.failure_count);
      const degraded = Number(data.degraded_count || 0) > 0 ? ` · 降级 ${escapeHtml(fmtNum(data.degraded_count))}` : '';
      const content = `${escapeHtml(label)} · ${escapeHtml(fmtNum(data.count))}${rate ? ` · 成功率 ${rate}` : ''}${degraded}`;
      const detailTitle = `成功 ${fmtNum(data.success_count || 0)} · 失败 ${fmtNum(data.failure_count || 0)} · 降级 ${fmtNum(data.degraded_count || 0)} · 按此 Provider 筛选诊断`;
      if (['tavily', 'firecrawl', 'exa', 'social'].includes(normalized)) {
        return `<button type="button" class="tag tag-button${active ? ' is-active' : ''}" aria-pressed="${active ? 'true' : 'false'}" title="${escapeHtml(detailTitle)}" onclick="applyDiagnosticService(${escapeHtml(JSON.stringify(String(normalized)))})">${content}</button>`;
      }
      return `<span class="tag" title="${escapeHtml(detailTitle)}">${content}</span>`;
    }).join(' ')}</p></div>`
    : '';
  return drawerSection(title, `
    <p class="hint">${escapeHtml(hint)}</p>
    <div class="drawer-grid drawer-grid-compact">
      ${drawerMetric('数量', fmtNum(summary.count))}
      ${drawerMetric('成功 / 失败 / 降级', `${fmtNum(summary.success_count)} / ${fmtNum(summary.failure_count)} / ${fmtNum(summary.degraded_count)}`)}
      ${drawerMetric('p50', diagnosticDuration(summary.p50_ms))}
      ${drawerMetric('p95', diagnosticDuration(summary.p95_ms))}
    </div>
    ${providerBlock}
    <div><strong>结果分布</strong><p>${renderDiagnosticDistribution(summary.outcomes, '暂无样本', {kind: 'outcome', active: options.outcome})}</p></div>
    <div><strong>失败原因</strong><p>${renderDiagnosticDistribution(summary.failure_reasons, '暂无已记录的失败原因', {kind: 'reason', active: options.q})}</p></div>
  `);
}

function renderDiagnosticUsage(usage, provider = '') {
  if (!usage?.length) return '<p class="hint">用量未知（未上报），不按 0 计。</p>';
  return `<ul>${usage.map((item) => {
    const value = typeof item.value === 'number' && Number.isFinite(item.value)
      ? item.value.toLocaleString(undefined, { maximumFractionDigits: 12 })
      : '未知';
    return `<li>${escapeHtml(item.provider || provider)} · ${escapeHtml(item.name)}：${escapeHtml(value)} ${escapeHtml(item.unit)}</li>`;
  }).join('')}</ul>`;
}

function renderDiagnosticAttempt(attempt) {
  const requestCopy = attempt.request_id
    ? ` <button type="button" class="btn btn-soft btn-sm diagnostics-copy-id" title="复制 Request ID" onclick="copyText(${escapeHtml(JSON.stringify(String(attempt.request_id)))}, this)">复制</button>`
    : '';
  const callCopy = attempt.call_id
    ? ` <button type="button" class="btn btn-soft btn-sm diagnostics-copy-id" title="复制 Call ID" onclick="copyText(${escapeHtml(JSON.stringify(String(attempt.call_id)))}, this)">复制</button>`
    : '';
  return `<li class="drawer-inline-card">
    <strong>${escapeHtml(attempt.provider)} · ${escapeHtml(attempt.operation)} · ${escapeHtml(attempt.outcome)}</strong>
    <p>${escapeHtml(diagnosticDuration(attempt.elapsed_ms))} · HTTP ${escapeHtml(attempt.status_code ?? '未知')} · 阶段 ${escapeHtml(attempt.phase)}</p>
    ${attempt.failure_reason ? `<p>失败：${escapeHtml(attempt.failure_reason)}</p>` : ''}
    <p class="inline-meta-base-url mono">Request ${escapeHtml(attempt.request_id || '未关联')}${requestCopy}<br>Call ${escapeHtml(attempt.call_id || '未关联')}${callCopy}</p>
    ${renderDiagnosticUsage(attempt.usage, attempt.provider)}
  </li>`;
}

function renderDiagnosticRequest(request) {
  const details = request.diagnostics || {};
  const calls = details.calls || [];
  const attempts = request.attempts || [];
  const truncated = request.attempts_truncated || attempts.length > 20;
  const slowest = (details.phases || [])
    .filter((item) => item.name !== request.tool && item.name !== 'request' && Number.isFinite(item.elapsed_ms))
    .reduce((largest, item) => !largest || item.elapsed_ms > largest.elapsed_ms ? item : largest, null);
  return `<details class="settings-advanced">
    <summary>${escapeHtml(request.tool)} · ${escapeHtml(request.outcome)} · ${escapeHtml(diagnosticDuration(request.elapsed_ms))} · ${escapeHtml(formatTime(request.started_at))}<br><span class="hint">最慢已记录阶段：${slowest ? `${escapeHtml(slowest.name)} · ${escapeHtml(diagnosticDuration(slowest.elapsed_ms))}` : '未知'}${details.phases_truncated ? '（记录有截断）' : ''}</span></summary>
    <div class="drawer-section-body">
      <p class="inline-meta-base-url mono">Request ${escapeHtml(request.request_id)}${request.request_id ? ` <button type="button" class="btn btn-soft btn-sm diagnostics-copy-id" title="复制 Request ID" onclick="copyText(${escapeHtml(JSON.stringify(String(request.request_id)))}, this)">复制</button>` : ''}</p>
      <p>缓存：${request.cache_hit === true ? '命中' : request.cache_hit === false ? '未命中' : '未知'} · 运行时调用 ${escapeHtml(fmtNum(details.call_count))} 次</p>
      ${request.failure_reason ? `<p>失败：${escapeHtml(request.failure_reason)}</p>` : ''}
      ${details.warning ? '<p class="hint">诊断上报存在缺失。</p>' : ''}
      <strong>运行时已报告用量</strong>
      ${renderDiagnosticUsage(details.usage)}
      ${calls.length ? `<strong>运行时调用</strong><ul>${calls.slice(0, 20).map((call) => `<li>${escapeHtml(call.provider)} · ${escapeHtml(call.operation)} · ${escapeHtml(call.outcome)} · ${escapeHtml(diagnosticDuration(call.elapsed_ms))}<p class="inline-meta-base-url mono">Call ${escapeHtml(call.call_id)}${call.call_id ? ` <button type="button" class="btn btn-soft btn-sm diagnostics-copy-id" title="复制 Call ID" onclick="copyText(${escapeHtml(JSON.stringify(String(call.call_id)))}, this)">复制</button>` : ''}</p></li>`).join('')}</ul>` : ''}
      <strong>关联的物理尝试</strong>
      <p class="hint">列出本请求关联的所有 Provider；运行时与代理层记录不相加，重试可能使一个 Call 对应多次物理尝试。</p>
      ${attempts.length ? `<ol class="drawer-section-body">${attempts.slice(0, 20).map(renderDiagnosticAttempt).join('')}</ol>` : '<p class="hint">暂无关联的代理尝试；可能为缓存命中、直连调用或尚未上报。</p>'}
      ${truncated ? '<p class="hint">关联尝试较多，此处仅显示前 20 条；不代表完整明细。</p>' : ''}
      ${details.calls_truncated || calls.length > 20 ? '<p class="hint">运行时调用明细已截断，调用总数仍保留。</p>' : ''}
    </div>
  </details>`;
}

function renderRequestDiagnostics(payload) {
  const requests = payload.recent_requests || [];
  const attempts = payload.recent_attempts || [];
  const hasActiveFilters = Boolean(payload.outcome || payload.q);
  const emptyRequests = hasActiveFilters
    ? '<p class="hint">当前筛选暂无记录。<button type="button" class="btn btn-soft btn-sm diagnostics-clear-filters" onclick="resetDiagnosticFilters()">清除筛选</button></p>'
    : '<p class="hint">当前范围暂无记录。</p>';
  const activeFilterClear = hasActiveFilters && requests.length
    ? ' <button type="button" class="btn btn-soft btn-sm diagnostics-clear-filters" onclick="resetDiagnosticFilters()">清除筛选</button>'
    : '';
  return [
    `<p class="hint">近 ${escapeHtml(fmtNum(payload.hours))} 小时 · 汇总从 ${escapeHtml(payload.since)}（UTC）起。明细最多 ${escapeHtml(fmtNum(payload.limit || 20))} 条；用量仅展示各条已报告值，不估算窗口总额。${activeFilterClear}</p>`,
    drawerSection('最近逻辑请求', `<p class="hint">结果与关键字筛选仅影响此列表，汇总和物理尝试按时间范围统计。</p>${requests.length ? requests.map(renderDiagnosticRequest).join('') : emptyRequests}`),
    renderDiagnosticSummary('逻辑请求', payload.logical_requests, '一次 MCP 工具调用计一次；成功包含空结果，降级单列。Provider 筛选保留请求整体耗时。', {outcome: payload.outcome || '', q: payload.q || ''}),
    renderDiagnosticSummary('物理尝试', payload.physical_attempts, '代理每次实际发送计一次，包括重试与回退；仅统计当前 Provider 范围。', {outcome: payload.outcome || '', q: payload.q || '', service: payload.service === 'xai' ? 'social' : (payload.service || 'mysearch')}),
    drawerSection('最近物理尝试', attempts.length ? `<ol class="drawer-section-body">${attempts.map(renderDiagnosticAttempt).join('')}</ol>` : '<p class="hint">当前范围暂无已记录的物理尝试。</p>'),
  ].join('');
}

let diagnosticsService = 'mysearch';
let lastDiagnosticsPayload = null;

function diagnosticsTitleFor(service) {
  if (PAGE_KIND === 'console' && activeService === 'overview' && service === 'mysearch') return '全站请求诊断';
  return `${getServiceDisplayLabel(service)} 请求诊断`;
}

function diagnosticsLogScope(service = diagnosticsService) {
  if (PAGE_KIND === 'mysearch' && service === 'mysearch') return 'mysearch';
  if (PAGE_KIND === 'console' && activeService === 'overview' && service === 'mysearch') return 'all';
  return service || 'mysearch';
}

function applyDiagnosticService(service) {
  const normalized = ['mysearch', 'tavily', 'firecrawl', 'exa', 'social'].includes(String(service || '')) ? String(service) : 'mysearch';
  const select = document.getElementById('diagnostics-service');
  if (select) select.value = normalized;
  const title = document.getElementById('detail-drawer-title');
  if (title) title.textContent = diagnosticsTitleFor(normalized);
  loadRequestDiagnostics(normalized);
}

function applyDiagnosticOutcome(outcome) {
  const select = document.getElementById('diagnostics-outcome');
  if (!select) return;
  select.value = String(outcome || '');
  loadRequestDiagnostics(diagnosticsService);
}

function applyDiagnosticReason(reason) {
  const input = document.getElementById('diagnostics-q');
  if (!input) return;
  input.value = String(reason || '');
  loadRequestDiagnostics(diagnosticsService);
}

function resetDiagnosticFilters() {
  const outcome = document.getElementById('diagnostics-outcome');
  const input = document.getElementById('diagnostics-q');
  if (outcome) outcome.value = '';
  if (input) input.value = '';
  loadRequestDiagnostics(diagnosticsService);
}

function diagnosticsSummaryText(payload = {}) {
  const service = payload.service === 'xai' ? 'social' : payload.service;
  const providerLabel = !service || service === 'mysearch' ? '全部 provider' : getServiceDisplayLabel(service);
  const summarize = (summary = {}) => {
    const pieces = [
      `共 ${fmtNum(summary.count || 0)}`,
      `成功 ${fmtNum(summary.success_count || 0)}`,
      `失败 ${fmtNum(summary.failure_count || 0)}`,
    ];
    const rate = formatSuccessRate(summary.success_count, summary.failure_count);
    if (rate) pieces.push(`成功率 ${rate}`);
    if (Number(summary.degraded_count || 0) > 0) pieces.push(`降级 ${fmtNum(summary.degraded_count)}`);
    pieces.push(`p50 ${diagnosticDuration(summary.p50_ms)}`, `p95 ${diagnosticDuration(summary.p95_ms)}`);
    return pieces.join(' · ');
  };
  const reasonsText = (reasons) => Object.entries(reasons || {})
    .filter(([reason]) => reason)
    .sort((left, right) => Number(right[1]) - Number(left[1]) || String(left[0]).localeCompare(String(right[0])))
    .slice(0, 5)
    .map(([reason, count]) => `${reason}×${fmtNum(count)}`)
    .join('、');
  const lines = [
    `请求诊断 · ${providerLabel} · 近 ${fmtNum(payload.hours || 0)} 小时（UTC 自 ${payload.since || '未知'}）`,
    `逻辑请求：${summarize(payload.logical_requests)}`,
    `物理尝试：${summarize(payload.physical_attempts)}`,
  ];
  const allProviders = !payload.service || payload.service === 'mysearch';
  const providerParts = allProviders ? Object.entries(payload.physical_attempts?.providers || {}).map(([provider, data]) => {
    const normalized = provider === 'xai' ? 'social' : provider;
    const details = [];
    const rate = formatSuccessRate(data.success_count, data.failure_count);
    if (rate) details.push(`成功率 ${rate}`);
    if (Number(data.failure_count || 0) > 0) details.push(`失败 ${fmtNum(data.failure_count)}`);
    const suffix = details.length ? `（${details.join(' · ')}）` : '';
    return `${getServiceDisplayLabel(normalized)} ${fmtNum(data.count)}${suffix}`;
  }) : [];
  if (providerParts.length) lines.push(`物理尝试按 Provider：${providerParts.join('、')}`);
  const logicalReasons = reasonsText(payload.logical_requests?.failure_reasons);
  if (logicalReasons) lines.push(`逻辑请求失败原因：${logicalReasons}`);
  const physicalReasons = reasonsText(payload.physical_attempts?.failure_reasons);
  if (physicalReasons) lines.push(`物理尝试失败原因：${physicalReasons}`);
  return lines.join('\n');
}

function copyDiagnosticsSummary(button) {
  if (!lastDiagnosticsPayload) {
    showToast('诊断数据尚未加载。', 'warn');
    return;
  }
  copyText(diagnosticsSummaryText(lastDiagnosticsPayload), button);
}

async function loadRequestDiagnostics(service) {
  diagnosticsService = service;
  const generation = ++diagnosticsLoadGeneration;
  const content = document.getElementById('diagnostics-content');
  const button = document.getElementById('diagnostics-refresh');
  content.setAttribute('aria-busy', 'true');
  button.disabled = true;
  setStatus('diagnostics-status', '正在读取请求诊断...');
  try {
    const hours = document.getElementById('diagnostics-hours').value || '24';
    const requestedLimit = Number(document.getElementById('diagnostics-limit')?.value);
    const limit = [20, 50, 100].includes(requestedLimit) ? requestedLimit : 20;
    const outcome = document.getElementById('diagnostics-outcome').value || '';
    const keyword = (document.getElementById('diagnostics-q')?.value || '').trim();
    const payload = await api('GET', `/api/diagnostics?service=${encodeURIComponent(service)}&hours=${encodeURIComponent(hours)}&limit=${limit}${outcome ? `&outcome=${encodeURIComponent(outcome)}` : ''}${keyword ? `&q=${encodeURIComponent(keyword)}` : ''}`);
    if (generation !== diagnosticsLoadGeneration) return;
    lastDiagnosticsPayload = payload;
    content.innerHTML = renderRequestDiagnostics(payload);
    setStatus('diagnostics-status', '诊断已更新。');
    button.textContent = '刷新诊断';
    syncDiagnosticsHash();
  } catch (error) {
    if (generation !== diagnosticsLoadGeneration || error.message === 'Unauthorized') return;
    setStatus('diagnostics-status', '读取请求诊断失败，请重试。已有内容可能不是最新状态。', true);
    button.textContent = '重试读取诊断';
  } finally {
    if (generation === diagnosticsLoadGeneration) {
      content.setAttribute('aria-busy', 'false');
      button.disabled = false;
    }
  }
}

function openDiagnosticsFailedLogs(service) {
  const hours = Number(document.getElementById('diagnostics-hours')?.value);
  const scope = service === undefined ? diagnosticsLogScope() : (service || 'all');
  const options = { service: scope, result: 'failed' };
  if (USAGE_LOGS_HOURS_OPTIONS.includes(hours)) options.hours = hours;
  openUsageLogs(options);
}

function openDiagnosticsUsageLogs(service) {
  const hours = Number(document.getElementById('diagnostics-hours')?.value);
  const scope = service === undefined ? diagnosticsLogScope() : (service || 'all');
  const options = { service: scope };
  if (USAGE_LOGS_HOURS_OPTIONS.includes(hours)) options.hours = hours;
  openUsageLogs(options);
}

async function openRequestDiagnostics(options = {}) {
  const requestedService = String(options?.service || '').trim();
  const service = ['mysearch', 'tavily', 'exa', 'firecrawl', 'social'].includes(requestedService)
    ? requestedService
    : (PAGE_KIND === 'mysearch' ? 'mysearch'
      : ['tavily', 'exa', 'firecrawl', 'social'].includes(activeService) ? activeService : 'mysearch');
  const title = diagnosticsTitleFor(service);
  const requestedHours = Number(options?.hours);
  const hours = [1, 24, 168, 720].includes(requestedHours) ? requestedHours : 24;
  const requestedOutcome = String(options?.outcome || '').trim();
  const outcome = ['success', 'empty', 'degraded', 'unavailable', 'error', 'deadline', 'cancelled'].includes(requestedOutcome) ? requestedOutcome : '';
  const q = String(options?.q || '').trim();
  const requestedLimit = Number(options?.limit);
  const limit = [20, 50, 100].includes(requestedLimit) ? requestedLimit : 20;
  const selected = (current, value) => (current === value ? ' selected' : '');
  openDetailDrawer({
    kicker: 'Request Diagnostics',
    title,
    subtitle: '区分工具调用与上游尝试；不展示搜索词、页面地址或凭证。',
    kind: 'diagnostics',
    bodyHtml: `<div class="drawer-grid drawer-form-grid">
      <label for="diagnostics-hours">时间范围<select id="diagnostics-hours" onchange="loadRequestDiagnostics(diagnosticsService)">
        <option value="1"${selected(hours, 1)}>近 1 小时</option><option value="24"${selected(hours, 24)}>近 24 小时</option><option value="168"${selected(hours, 168)}>近 7 天</option><option value="720"${selected(hours, 720)}>近 30 天</option>
      </select></label>
      <label for="diagnostics-service">Provider 范围<select id="diagnostics-service" onchange="applyDiagnosticService(this.value)">
        <option value="mysearch"${selected(service, 'mysearch')}>全部 provider</option><option value="tavily"${selected(service, 'tavily')}>Tavily</option><option value="firecrawl"${selected(service, 'firecrawl')}>Firecrawl</option><option value="exa"${selected(service, 'exa')}>Exa</option><option value="social"${selected(service, 'social')}>Social / X</option>
      </select></label>
      <label for="diagnostics-outcome">逻辑请求结果<select id="diagnostics-outcome" onchange="loadRequestDiagnostics(diagnosticsService)">
        <option value="">全部结果</option><option value="success"${selected(outcome, 'success')}>成功 · success</option><option value="empty"${selected(outcome, 'empty')}>空结果 · empty</option><option value="degraded"${selected(outcome, 'degraded')}>降级 · degraded</option><option value="unavailable"${selected(outcome, 'unavailable')}>不可用 · unavailable</option><option value="error"${selected(outcome, 'error')}>失败 · error</option><option value="deadline"${selected(outcome, 'deadline')}>超时 · deadline</option><option value="cancelled"${selected(outcome, 'cancelled')}>取消 · cancelled</option>
      </select></label>
      <label for="diagnostics-limit">显示条数<select id="diagnostics-limit" onchange="loadRequestDiagnostics(diagnosticsService)">
        <option value="20"${selected(limit, 20)}>20 条</option><option value="50"${selected(limit, 50)}>50 条</option><option value="100"${selected(limit, 100)}>100 条</option>
      </select></label>
      <label class="drawer-field-wide" for="diagnostics-q">关键字（tool / request_id / 失败原因）<input id="diagnostics-q" type="search" placeholder="回车筛选，如 search / rate_limited" value="${escapeHtml(q)}" autocomplete="off" spellcheck="false" onkeydown="if (event.key === 'Enter') { event.preventDefault(); loadRequestDiagnostics(diagnosticsService); }"></label>
    </div><div id="diagnostics-status" class="settings-status" role="status" aria-live="polite" aria-atomic="true"></div><div id="diagnostics-content" class="drawer-section-body"></div>`,
    actionsHtml: `<button id="diagnostics-copy-link" class="btn btn-soft" type="button" onclick="copyDiagnosticsLink()">复制链接</button><button id="diagnostics-copy-summary" class="btn btn-soft" type="button" onclick="copyDiagnosticsSummary(this)">复制摘要</button><button id="diagnostics-all-logs" class="btn btn-soft" type="button" onclick="openDiagnosticsUsageLogs()">调用日志</button><button id="diagnostics-failed-logs" class="btn btn-soft" type="button" onclick="openDiagnosticsFailedLogs()">失败日志</button><button id="diagnostics-refresh" class="btn btn-soft" type="button" onclick="loadRequestDiagnostics(diagnosticsService)">刷新诊断</button>`,
  });
  await loadRequestDiagnostics(service);
}

const ADMIN_EVENT_LABELS = {
  'key.add': '添加 Key',
  'key.import': '批量导入 Key',
  'key.delete': '删除 Key',
  'key.enable': '启用 Key',
  'key.disable': '禁用 Key',
  'key.email': '修改 Key 邮箱',
  'key.bulk.enable': '批量启用 Key',
  'key.bulk.disable': '批量禁用 Key',
  'key.bulk.delete': '批量删除 Key',
  'token.create': '创建 Token',
  'token.rename': '修改 Token 名称',
  'token.delete': '删除 Token',
  'token.bootstrap': '签发 MySearch Token',
  'settings.tavily': '保存 Tavily 设置',
  'settings.social': '保存 Social 设置',
  'social.key.resume': '恢复 Social Key',
  'system.backup': '创建备份',
  'system.backup_prune': '清理旧备份',
  'system.password': '修改管理密码',
  'usage.sync': '同步额度',
};

function adminEventLabel(action) {
  return ADMIN_EVENT_LABELS[action] || action || '未知操作';
}

function adminEventTone(action) {
  const value = String(action || '');
  if (value.includes('delete') || value.includes('password')) return 'danger';
  if (value.includes('disable')) return 'warn';
  if (value.includes('enable') || value.includes('create') || value.includes('backup') || value.includes('bootstrap')) return 'ok';
  return 'neutral';
}

function adminEventCategory(action) {
  const value = String(action || '');
  if (value.startsWith('key.')) return 'key';
  if (value.startsWith('token.')) return 'token';
  if (value.startsWith('settings.')) return 'settings';
  return 'system';
}

function setAdminEventFilter(value) {
  adminEventFilter = ['all', 'key', 'token', 'settings', 'system'].includes(value) ? value : 'all';
  loadAdminEvents();
}

function parseAuditTarget(action, target) {
  const value = String(target || '');
  const match = value.match(/^([a-z]+)#(\d+)$/);
  if (!match) return null;
  const service = match[1];
  const id = Number(match[2]);
  if (!Number.isInteger(id) || id <= 0) return null;
  const actionValue = String(action || '');
  if (actionValue.startsWith('key.') && SERVICE_META[service]) return { kind: 'key', service, id };
  if (actionValue.startsWith('token.') && (SERVICE_META[service] || service === 'mysearch')) {
    return { kind: 'token', service, id };
  }
  return null;
}

function openAuditEventTarget(kind, service, id) {
  if (kind === 'key') openKeyDetail(service, Number(id));
  else openTokenDetail(service, Number(id));
}

function renderAdminEventRow(event) {
  const action = String(event.action || '');
  const tone = adminEventTone(action);
  const tagClass = tone === 'danger' ? 'tag-off' : (tone === 'ok' ? 'tag-ok' : 'tag-neutral');
  const targetLink = parseAuditTarget(action, event.target);
  const targetHtml = targetLink
    ? `<button type="button" class="mono admin-event-target admin-event-target-link" title="打开 ${targetLink.kind === 'key' ? 'Key' : 'Token'} 详情" onclick="openAuditEventTarget('${targetLink.kind}', '${targetLink.service}', ${targetLink.id})">${escapeHtml(event.target)}</button>`
    : `<span class="mono admin-event-target">${escapeHtml(event.target || '—')}</span>`;
  return `<div class="admin-event-row">
    <time class="mono admin-event-time" datetime="${escapeHtml(event.created_at || '')}">${escapeHtml(formatTime(event.created_at))}</time>
    <span class="tag ${tagClass}" title="${escapeHtml(action)}">${escapeHtml(adminEventLabel(action))}</span>
    ${targetHtml}
    <span class="admin-event-detail">${escapeHtml(event.detail || '—')}</span>
  </div>`;
}

function filterAdminEvents(events) {
  const list = Array.isArray(events) ? events : [];
  const query = String(document.getElementById('admin-events-search')?.value || '').trim().toLowerCase();
  return list.filter((event) => {
    if (adminEventFilter !== 'all' && adminEventCategory(event.action) !== adminEventFilter) return false;
    if (!query) return true;
    const haystack = [event.action, adminEventLabel(event.action), event.target, event.detail]
      .map((value) => String(value || '').toLowerCase())
      .join(' ');
    return haystack.includes(query);
  });
}

function exportAdminEventsCsv() {
  const filtered = filterAdminEvents(lastAdminEvents);
  if (!filtered.length) {
    showToast('当前筛选没有可导出的操作记录', 'warn');
    return;
  }
  const header = ['id', 'created_at', 'action', 'label', 'target', 'detail'];
  const rows = filtered.map((event) => [
    event.id,
    event.created_at || '',
    event.action || '',
    adminEventLabel(event.action),
    event.target || '',
    event.detail || '',
  ].map(csvSafeCell).join(','));
  const csv = `\ufeff${[header.join(','), ...rows].join('\r\n')}\r\n`;
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.download = `mysearch-admin-events-${utcDateString(0)}.csv`;
  document.body.appendChild(link);
  link.click();
  link.remove();
  URL.revokeObjectURL(url);
  showToast(`已导出 ${filtered.length} 条操作记录`, 'success');
}

function renderAdminEvents(events, total = null) {
  const container = document.getElementById('admin-events-list');
  if (!container) return;
  const countEl = document.getElementById('admin-events-count');
  lastAdminEvents = Array.isArray(events) ? events : [];
  const requestedTotal = Number(total);
  const totalCount = Number.isFinite(requestedTotal) && requestedTotal >= lastAdminEvents.length
    ? requestedTotal
    : Math.max(adminEventsTotal, lastAdminEvents.length);
  adminEventsTotal = totalCount;
  const filtered = filterAdminEvents(lastAdminEvents);
  const loaded = lastAdminEvents.length;
  if (countEl) {
    countEl.textContent = loaded
      ? `显示 ${fmtNum(filtered.length)} / 共 ${fmtNum(totalCount)} 条${totalCount > loaded ? `（已载入 ${fmtNum(loaded)}）` : ''}`
      : '';
  }
  const moreHtml = totalCount > loaded
    ? `<div class="admin-events-more"><button class="btn btn-soft btn-sm" type="button" onclick="loadAdminEvents({append: true})">加载更多（已载入 ${fmtNum(loaded)} / 共 ${fmtNum(totalCount)}）</button></div>`
    : '';
  if (!lastAdminEvents.length) {
    container.innerHTML = adminEventsHours > 0
      ? '<p class="hint">当前时间范围内没有操作记录。</p>'
      : (adminEventFilter !== 'all'
        ? '<p class="hint">当前类别没有操作记录。</p>'
        : '<p class="hint">还没有管理操作记录。创建 Token、编辑 Key、保存设置或备份后会记录在这里。</p>');
    return;
  }
  if (!filtered.length) {
    container.innerHTML = `<p class="hint">没有符合当前筛选条件的操作记录。</p>${moreHtml}`;
    return;
  }
  container.innerHTML = `<div class="admin-events-list">${filtered.map(renderAdminEventRow).join('')}</div>${moreHtml}`;
}

async function loadAdminEvents(options = {}) {
  const container = document.getElementById('admin-events-list');
  if (!container) return;
  const append = options?.append === true;
  const offset = append ? lastAdminEvents.length : 0;
  const generation = ++adminEventsGeneration;
  if (!append) container.innerHTML = '<p class="hint">正在读取操作记录…</p>';
  try {
    const hoursQuery = adminEventsHours > 0 ? `&hours=${adminEventsHours}` : '';
    const categoryQuery = adminEventFilter !== 'all' ? `&category=${adminEventFilter}` : '';
    const payload = await api('GET', `/api/admin/events?limit=${adminEventsLimit}&offset=${offset}${hoursQuery}${categoryQuery}`);
    if (generation !== adminEventsGeneration) return;
    const events = Array.isArray(payload?.events) ? payload.events : [];
    if (append) {
      renderAdminEvents([...lastAdminEvents, ...events], events.length ? payload?.total : lastAdminEvents.length);
    } else {
      renderAdminEvents(events, payload?.total);
    }
  } catch (error) {
    if (generation !== adminEventsGeneration || error.message === 'Unauthorized') return;
    if (append) {
      showToast('加载更多操作记录失败，请重试', 'error');
      return;
    }
    container.innerHTML = '<p class="hint danger">读取操作记录失败，请重试。</p>';
  }
}

function setAdminEventsLimit(value) {
  const parsed = Number(value);
  adminEventsLimit = ADMIN_EVENTS_PAGE_SIZES.includes(parsed) ? parsed : 50;
  loadAdminEvents();
}

function setAdminEventsHours(value) {
  const parsed = Number(value);
  adminEventsHours = ADMIN_EVENTS_HOURS_OPTIONS.includes(parsed) ? parsed : 0;
  loadAdminEvents();
}

const ADMIN_EVENTS_PAGE_SIZES = [50, 100, 200];
const ADMIN_EVENTS_HOURS_OPTIONS = [0, 24, 168, 720];
let adminEventsGeneration = 0;
let adminEventFilter = 'all';
let adminEventsLimit = 50;
let adminEventsHours = 0;
let adminEventsTotal = 0;
let lastAdminEvents = [];
let targetEventsGeneration = 0;

async function loadTargetAdminEvents(kind, service, id) {
  const containerId = kind === 'key' ? 'key-recent-events' : 'token-recent-events';
  const generation = ++targetEventsGeneration;
  const container = document.getElementById(containerId);
  if (container) container.innerHTML = '<p class="hint">正在读取最近操作…</p>';
  try {
    const target = `${service}#${id}`;
    const payload = await api('GET', `/api/admin/events?limit=5&target=${encodeURIComponent(target)}`);
    if (generation !== targetEventsGeneration) return;
    const targetContainer = document.getElementById(containerId);
    if (!targetContainer) return;
    const events = Array.isArray(payload?.events) ? payload.events : [];
    targetContainer.innerHTML = events.length
      ? `<div class="admin-events-list">${events.map(renderAdminEventRow).join('')}</div>`
      : '<p class="hint">暂无该对象的操作记录。</p>';
  } catch (error) {
    if (generation !== targetEventsGeneration || error.message === 'Unauthorized') return;
    const targetContainer = document.getElementById(containerId);
    if (targetContainer) targetContainer.innerHTML = '<p class="hint danger">读取最近操作失败，请重试。</p>';
  }
}

function openAdminEvents() {
  adminEventFilter = 'all';
  adminEventsLimit = 50;
  adminEventsHours = 0;
  openDetailDrawer({
    kicker: 'Admin Events',
    title: '操作记录',
    subtitle: '管理操作记录（Token / Key / 设置 / 备份，最多保留最近 1000 条），只记录动作与目标，不含密钥或 Token 明文。',
    kind: 'admin-events',
    bodyHtml: `<div class="drawer-grid drawer-form-grid">
      <label for="admin-event-filter">类别<select id="admin-event-filter" onchange="setAdminEventFilter(this.value)">
        <option value="all">全部类别</option><option value="key">Key</option><option value="token">Token</option><option value="settings">设置</option><option value="system">系统</option>
      </select></label>
      <label for="admin-events-hours">时间范围<select id="admin-events-hours" onchange="setAdminEventsHours(this.value)">
        <option value="0">全部时间</option><option value="24">近 24 小时</option><option value="168">近 7 天</option><option value="720">近 30 天</option>
      </select></label>
      <label for="admin-events-limit">每页条数<select id="admin-events-limit" onchange="setAdminEventsLimit(this.value)">
        <option value="50">50 条</option><option value="100">100 条</option><option value="200">200 条</option>
      </select></label>
      <label for="admin-events-search">搜索<input id="admin-events-search" type="search" placeholder="动作 / 目标 / 摘要" autocomplete="off" spellcheck="false" oninput="renderAdminEvents(lastAdminEvents)"></label>
    </div><div id="admin-events-count" class="table-note"></div><div id="admin-events-list" aria-live="polite"><p class="hint">正在读取操作记录…</p></div>`,
    actionsHtml: '<button class="btn btn-soft" type="button" onclick="exportAdminEventsCsv()">导出 CSV</button><button class="btn btn-soft" type="button" onclick="loadAdminEvents()">刷新</button>',
  });
  loadAdminEvents();
  return true;
}

function socialAdminVersionLabel(version) {
  const normalized = String(version || '?').trim().replace(/^v/i, '');
  return `v${normalized || '?'}`;
}

function renderSettingsSummaries(settings = latestSettings) {
  const tavily = settings?.tavily || {};
  const social = settings?.social || {};
  const consoleSummary = document.getElementById('settings-console-summary');
  if (consoleSummary) {
    consoleSummary.innerHTML = [
      summaryCard('当前主题', getThemePreferenceLabel(), getThemeSummaryHint()),
      summaryCard('当前工作台', getServiceDisplayLabel(activeService), '保存设置后会回到这个工作台'),
      summaryCard('会话身份', 'admin', '当前控制面使用单管理员入口'),
    ].join('');
  }

  const tavilySummary = document.getElementById('settings-tavily-summary');
  if (tavilySummary) {
    tavilySummary.innerHTML = [
      summaryCard('配置模式', tavilyModeLabel(tavily.mode || 'auto'), tavilyModeSourceLabel(tavily.mode_source || 'auto_pending')),
      summaryCard('当前实际', tavilyModeLabel(tavily.effective_mode || tavily.mode || 'auto'), tavily.effective_mode === 'upstream' ? '当前请求直接转发到上游' : '当前请求从 API Key 池轮询'),
      summaryCard(
        '上游地址',
        tavily.upstream_base_url || '未配置',
        tavily.upstream_search_path || '/search',
        { valueClass: 'mono is-address', hintClass: 'mono is-address-hint' },
      ),
      summaryCard('凭证状态', tavily.upstream_api_key_configured ? '已配置' : '未配置', tavily.upstream_api_key_masked || `本地活跃 Key ${fmtNum(tavily.local_key_count || 0)}`),
    ].join('');
  }

  const socialSummary = document.getElementById('settings-social-summary');
  if (socialSummary) {
    const adminLabel = social.admin_connected
      ? `已连接 ${socialAdminVersionLabel(social.admin_api_version)}`
      : (social.admin_auth_mode === 'v3_credentials' ? 'v3 待验证' : '未连接');
    const mode = social.mode || 'local';
    socialSummary.innerHTML = [
      summaryCard('工作模式', socialModeLabel(mode), mode === 'local' ? '只使用本地 Social/X Key 池' : '只使用上游连接凭证'),
      summaryCard('Key 来源', mode === 'local' ? `${fmtNum(social.local_keys?.length || 0)} 个本地 Key` : socialTokenSourceLabel(social.token_source || ''), social.admin_connected ? '上游管理后台已连通' : '按当前模式独立运行'),
      summaryCard('默认模型', social.model || 'grok-4.20-0309', social.fallback_model ? `Fallback ${social.fallback_model}` : '未配置 fallback'),
      summaryCard('上游管理', mode === 'local' ? '未参与当前路由' : adminLabel, mode === 'local' ? '切换上游模式后才会读取' : (social.admin_username || '未配置管理员用户名')),
    ].join('');
  }
}

function getLocalThemeClock() {
  const now = new Date();
  let timeZone = '';
  try {
    timeZone = Intl.DateTimeFormat().resolvedOptions().timeZone || '';
  } catch (error) {
    timeZone = '';
  }
  return {
    hour: Number.isFinite(now.getHours()) ? now.getHours() : 12,
    timeZone: timeZone || 'browser-local',
  };
}

function resolveEffectiveTheme(theme = activeTheme) {
  if (theme === 'dark') return 'dark';
  if (theme === 'auto') {
    const { hour } = getLocalThemeClock();
    return hour >= AUTO_THEME_LIGHT_HOUR_START && hour < AUTO_THEME_DARK_HOUR_START ? 'light' : 'dark';
  }
  return 'light';
}

function getThemePreferenceLabel(theme = activeTheme) {
  if (theme === 'auto') return '自动模式';
  return theme === 'dark' ? '夜间模式' : '浅色模式';
}

function getThemeEffectiveLabel(theme = activeTheme) {
  return resolveEffectiveTheme(theme) === 'dark' ? '夜间模式' : '浅色模式';
}

function getThemeSummaryHint(theme = activeTheme) {
  if (theme === 'auto') {
    const { hour, timeZone } = getLocalThemeClock();
    return `按浏览器本地时间自动切换 · ${timeZone} ${String(hour).padStart(2, '0')}:00 当前${getThemeEffectiveLabel(theme)}`;
  }
  return '控制台会记住你的偏好';
}

function getNextTheme(theme = activeTheme) {
  const index = THEME_CYCLE.indexOf(theme);
  if (index < 0) return THEME_CYCLE[0];
  return THEME_CYCLE[(index + 1) % THEME_CYCLE.length];
}

function syncAutoThemeWatcher() {
  if (autoThemeIntervalId) {
    window.clearInterval(autoThemeIntervalId);
    autoThemeIntervalId = 0;
  }
  if (activeTheme === 'auto') {
    autoThemeIntervalId = window.setInterval(() => {
      refreshAutoThemeFromClock();
    }, 60_000);
  }
}

function applyTheme(theme, options = {}) {
  const normalized = THEME_CYCLE.includes(theme) ? theme : 'light';
  const persist = options.persist !== false;
  activeTheme = normalized;
  effectiveTheme = resolveEffectiveTheme(activeTheme);
  document.body.classList.toggle('theme-dark', effectiveTheme === 'dark');
  document.body.dataset.themePreference = activeTheme;
  document.body.dataset.themeEffective = effectiveTheme;
  if (persist) {
    localStorage.setItem(THEME_KEY, activeTheme);
  }
  syncAutoThemeWatcher();
  syncThemeToggle();
  renderSettingsSummaries();
}

function refreshAutoThemeFromClock(force = false) {
  if (activeTheme !== 'auto') return;
  const nextEffective = resolveEffectiveTheme('auto');
  if (!force && nextEffective === effectiveTheme) return;
  effectiveTheme = nextEffective;
  document.body.classList.toggle('theme-dark', effectiveTheme === 'dark');
  document.body.dataset.themePreference = activeTheme;
  document.body.dataset.themeEffective = effectiveTheme;
  syncThemeToggle();
  renderSettingsSummaries();
}

function syncThemeToggle() {
  const label = document.getElementById('theme-toggle-label');
  const button = document.getElementById('theme-toggle');
  if (label) {
    label.textContent = getThemePreferenceLabel();
  }
  if (button) {
    button.dataset.theme = activeTheme;
    button.dataset.effectiveTheme = effectiveTheme;
    const nextLabel = getThemePreferenceLabel(getNextTheme());
    button.title = activeTheme === 'auto'
      ? getThemeSummaryHint()
      : `点击切换到${nextLabel}`;
    button.setAttribute('aria-label', `当前${getThemePreferenceLabel()}，切换到${nextLabel}`);
  }
}

function toggleTheme() {
  applyTheme(getNextTheme());
}

function scrollToQuickstart() {
  if (PAGE_KIND !== 'mysearch') {
    window.location.href = '/mysearch';
    return;
  }
  const shell = document.getElementById('mysearch-quickstart');
  if (shell) {
    const behavior = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth';
    shell.scrollIntoView({ behavior, block: 'start' });
  }
}

function clearStoredPasswords() {
  localStorage.removeItem(STORAGE_KEY);
  localStorage.removeItem(LEGACY_STORAGE_KEY);
}

function setLoginBusy(isBusy) {
  const input = document.getElementById('pwd-input');
  const button = document.getElementById('login-submit');
  if (input) input.disabled = isBusy;
  if (button) {
    button.disabled = isBusy;
    button.classList.toggle('is-busy', isBusy);
    if (isBusy) {
      button.classList.remove('is-success', 'is-error');
    }
    button.textContent = isBusy ? COPY.loginBusy : (PAGE_KIND === 'mysearch' ? '进入接入台' : COPY.loginEnter);
  }
}

function setDashboardError(message = '') {
  const shell = document.getElementById('dashboard-error');
  const messageNode = document.getElementById('dashboard-error-message');
  if (!shell || !messageNode) return;
  messageNode.textContent = message;
  shell.classList.toggle('hidden', !message);
}

async function retryConsoleRefresh() {
  const shell = document.getElementById('dashboard-error');
  const button = shell?.querySelector('button');
  if (button) {
    button.disabled = true;
    button.textContent = '重试中...';
  }
  setDashboardError('正在重新读取控制台状态...');
  try {
    await refresh({ force: true });
    setDashboardError('');
  } catch (error) {
    if (error.message === 'Unauthorized') return;
    setDashboardError(`控制台加载失败：${error.message}`);
  } finally {
    if (button) {
      button.disabled = false;
      button.textContent = '重试';
    }
  }
}

function showDashboard(options = {}) {
  const animate = Boolean(options.animate);
  document.getElementById('login-err').classList.add('hidden');
  setDashboardError('');
  const loginBox = document.getElementById('login-box');
  const dashboard = document.getElementById('dashboard');
  loginBox.classList.add('hidden');
  dashboard.classList.remove('hidden');
  dashboard.classList.remove('is-entering');
  if (animate) {
    dashboard.classList.add('is-entering');
    setTimeout(() => {
      dashboard.classList.remove('is-entering');
    }, 760);
  }
  renderSettingsSummaries();
}

function updateDocumentTitleBadge(alertCount) {
  if (PAGE_KIND !== 'console') return;
  const count = Math.max(0, Number(alertCount) || 0);
  document.title = count > 0 ? `(${count}) MySearch Proxy Console` : 'MySearch Proxy Console';
}

function showLogin() {
  const dashboard = document.getElementById('dashboard');
  const loginBox = document.getElementById('login-box');
  dashboard.classList.remove('is-entering');
  dashboard.classList.add('hidden');
  setDashboardError('');
  loginBox.classList.remove('hidden');
  closeSettingsModal();
  closeDetailDrawer();
  closeAppDialog(false);
  setLoginBusy(false);
  updateDocumentTitleBadge(0);
}

async function fetchSession(method, path, body) {
  const options = {
    method,
    credentials: 'same-origin',
    headers: {
      'Content-Type': 'application/json',
    },
  };
  if (body !== undefined) {
    options.body = JSON.stringify(body);
  }
  const response = await fetch(API + path, options);
  const text = await response.text();
  let payload = {};
  try {
    payload = text ? JSON.parse(text) : {};
  } catch {
    payload = text ? { detail: text } : {};
  }
  if (!response.ok) {
    throw new Error(payload.detail || `HTTP ${response.status}`);
  }
  return payload;
}

async function loginWithPassword(password) {
  await fetchSession('POST', '/api/session/login', { password });
}

async function hasServerSession() {
  try {
    await fetchSession('GET', '/api/session');
    return true;
  } catch {
    return false;
  }
}

async function migrateStoredPasswordIfNeeded() {
  if (!PWD) return false;
  try {
    await loginWithPassword(PWD);
    PWD = '';
    clearStoredPasswords();
    return true;
  } catch {
    PWD = '';
    clearStoredPasswords();
    return false;
  }
}

function socialModeLabel(mode) {
  return mode === 'upstream' ? '上游模式' : '本地模式';
}

function tavilyModeLabel(mode) {
  if (mode === 'upstream') return '上游 Gateway';
  if (mode === 'pool') return 'API Key 池';
  return '自动识别';
}

function tavilyModeSourceLabel(source) {
  if (source === 'manual_upstream') return '手动固定上游';
  if (source === 'manual_pool') return '手动固定本地池';
  if (source === 'auto_upstream') return '自动识别到上游凭证';
  if (source === 'auto_pool') return '自动识别到本地可用 Key';
  return '等待识别';
}

function socialTokenSourceLabel(source) {
  if (source === 'grok2api app.api_key') return '后台自动继承';
  if (source === 'SOCIAL_GATEWAY_LOCAL_API_KEY') return '本地 Social/X Key 池';
  if (source === 'SOCIAL_GATEWAY_UPSTREAM_API_KEY') return '手动上游 API key';
  if (source === 'manual SOCIAL_GATEWAY_TOKEN') return '手动客户端 token';
  return '尚未配置';
}

function socialStatusLabel(social) {
  const state = getSocialUpstreamState(social || {});
  if (social?.mode === 'local' && state.canProxySearch) return '本地模式已就绪';
  if (state.canProxySearch && state.adminConnected) return '推理与管理均已接通';
  if (state.canProxySearch) return '已可转发搜索';
  if (isSocialModelCoolingDown(state)) return '上游模型额度冷却中';
  if (state.adminConnected) return '管理已接通，推理待配置';
  return '等待配置';
}

// 冷却与隔离是两回事：冷却期 key 仍可调度，只是模型路由暂时没额度。
function isSocialModelCoolingDown(state) {
  return Number(state?.modelRecovery?.retry_after_seconds || 0) > 0;
}

function getTavilyRuntimeState(payload) {
  const routing = payload?.routing || {};
  const settings = latestSettings?.tavily || {};
  return {
    configuredMode: routing.mode || settings.mode || 'auto',
    effectiveMode: routing.effective_mode || settings.effective_mode || settings.mode || 'auto',
    modeSource: routing.mode_source || settings.mode_source || 'auto_pending',
    upstreamConfigured: Boolean(
      (routing.upstream_api_key_configured ?? settings.upstream_api_key_configured) || false,
    ),
    localKeyCount: Number(
      routing.local_key_count
      ?? settings.local_key_count
      ?? payload?.keys_active
      ?? 0,
    ),
  };
}

function getTavilyUpstreamSummary(payload) {
  const summary = payload?.upstream_summary || {};
  const activeKeys = Number(summary.active_keys || 0);
  const exhaustedKeys = Number(summary.exhausted_keys || 0);
  const quarantinedKeys = Number(summary.quarantined_keys || 0);
  const totalKeys = Number(summary.total_keys || (activeKeys + exhaustedKeys + quarantinedKeys));
  return {
    available: Boolean(summary.available),
    detail: summary.detail || '',
    sourceLabel: summary.source_label || '',
    capabilityLevel: summary.capability_level || 'unavailable',
    keyDetailSupported: Boolean(summary.key_detail_supported),
    requestTarget: summary.request_target || '',
    adminConfigured: Boolean(summary.admin_configured),
    adminConnected: Boolean(summary.admin_connected),
    adminDetail: summary.admin_detail || '',
    adminRequestTarget: summary.admin_request_target || '',
    activeKeys,
    exhaustedKeys,
    quarantinedKeys,
    totalKeys,
    totalRequests: Number(summary.total_requests || 0),
    successCount: Number(summary.success_count || 0),
    errorCount: Number(summary.error_count || 0),
    quotaExhaustedCount: Number(summary.quota_exhausted_count || 0),
    totalQuotaLimit: Number(summary.total_quota_limit || 0),
    totalQuotaRemaining: Number(summary.total_quota_remaining || 0),
    lastActivity: summary.last_activity || null,
  };
}

function getSocialUpstreamState(social) {
  const visibility = social?.upstream_visibility || {};
  const upstreamApiKeyCount = Number(
    visibility.upstream_api_key_count
    ?? social?.upstream_api_key_count
    ?? 0,
  );
  const acceptedTokenCount = Number(
    visibility.accepted_token_count
    ?? social?.accepted_token_count
    ?? 0,
  );
  const upstreamAvailableKeyCount = Number(
    visibility.upstream_available_key_count
    ?? social?.upstream_available_key_count
    ?? upstreamApiKeyCount,
  );
  const upstreamUnavailableKeyCount = Number(
    visibility.upstream_unavailable_key_count
    ?? social?.upstream_unavailable_key_count
    ?? Math.max(0, upstreamApiKeyCount - upstreamAvailableKeyCount),
  );
  const level = visibility.level
    || (social?.admin_connected
      ? 'full'
      : ((upstreamApiKeyCount > 0 || acceptedTokenCount > 0)
        ? 'basic'
        : 'none'));
  return {
    level,
    detail: visibility.detail || '',
    canProxySearch: Boolean(
      visibility.can_proxy_search
      ?? (social?.upstream_key_configured && social?.client_auth_configured),
    ),
    upstreamApiKeyCount,
    upstreamAvailableKeyCount,
    upstreamUnavailableKeyCount,
    upstreamUnavailableReasons: visibility.upstream_unavailable_reasons
      ?? social?.upstream_unavailable_reasons
      ?? [],
    acceptedTokenCount,
    adminConnected: Boolean(visibility.admin_connected ?? social?.admin_connected),
    tokenSource: visibility.token_source || social?.token_source || 'not_configured',
    // 上游模型额度冷却：key 仍然有效，只是该模型路由暂时没额度。
    // 与 key 被隔离区分开，否则会误报成“推理待配置”。
    modelRecovery: visibility.model_recovery || social?.model_recovery || {},
  };
}

function getBlankServicePayload() {
  return {
    tokens: [],
    keys: [],
    overview: {},
    trend: [],
    recent_usage: {hours: 168, rows: []},
    real_quota: {},
    usage_sync: {},
    keys_total: 0,
    keys_active: 0,
  };
}

function normalizeRefreshScope(scope) {
  if (!scope) {
    return {
      core: true,
      mysearch: true,
      social: true,
      services: Object.keys(SERVICE_META),
    };
  }
  const services = new Set(Array.isArray(scope.services) ? scope.services : []);
  if (scope.service) {
    services.add(scope.service);
  }
  return {
    core: scope.core !== false,
    mysearch: Boolean(scope.mysearch),
    social: Boolean(scope.social),
    services: [...services].filter((service) => SERVICE_META[service]),
  };
}

function getRefreshScopeForService(service, options = {}) {
  const scope = {
    core: options.core !== false,
    mysearch: options.mysearch !== false,
    social: false,
    services: [],
  };
  if (service === 'mysearch') {
    scope.mysearch = true;
    return scope;
  }
  if (service === 'social') {
    scope.social = true;
    return scope;
  }
  if (SERVICE_META[service]) {
    scope.services.push(service);
  }
  return scope;
}

function getQuickstartProviderCards(services = latestServices, social = latestSocial) {
  const tavilyPayload = services?.tavily || {};
  const tavilyState = getTavilyRuntimeState(tavilyPayload);
  const tavilyUpstream = getTavilyUpstreamSummary(tavilyPayload);
  const tavilyKeysActive = Number(tavilyPayload.keys_active || 0);
  const tavilyKeysTotal = Number(tavilyPayload.keys_total || 0);
  const socialState = getSocialUpstreamState(social || {});
  const cards = [];

  if (tavilyState.effectiveMode === 'upstream') {
    cards.push({
      label: 'Tavily',
      tone: tavilyState.upstreamConfigured ? 'ok' : 'danger',
      title: tavilyState.upstreamConfigured ? '上游 Gateway' : '待配置上游',
      desc: tavilyState.upstreamConfigured
        ? (tavilyUpstream.available
          ? `上游活跃 ${fmtNum(tavilyUpstream.activeKeys)} / 总 ${fmtNum(tavilyUpstream.totalKeys)} · 剩余 ${fmtNum(tavilyUpstream.totalQuotaRemaining)}${tavilyUpstream.keyDetailSupported ? ' · 已接通 admin 明细' : ' · 当前为公共摘要'}`
          : `${tavilyModeSourceLabel(tavilyState.modeSource)} · 当前直接转发 /api/search，也可回退本地池`)
        : '当前已切上游模式，但还没有可用的上游凭证',
    });
  } else if (tavilyKeysActive > 0) {
    cards.push({
      label: 'Tavily',
      tone: 'ok',
      title: `API Key 池 · ${fmtNum(tavilyKeysActive)} Key`,
      desc: tavilyKeysTotal > tavilyKeysActive
        ? `活跃 ${fmtNum(tavilyKeysActive)} / 总数 ${fmtNum(tavilyKeysTotal)}`
        : `${tavilyModeSourceLabel(tavilyState.modeSource)} · 默认从本地池轮询，也可切上游 Gateway`,
    });
  } else if (tavilyKeysTotal > 0) {
    cards.push({
      label: 'Tavily',
      tone: 'warn',
      title: 'Key 全部停用',
      desc: `已导入 ${fmtNum(tavilyKeysTotal)} 个 Key，但当前没有活跃 Key；也可以直接改走上游 Gateway`,
    });
  } else {
    cards.push({
      label: 'Tavily',
      tone: 'danger',
      title: '待配置上游 / 待导入 Key',
      desc: 'Tavily 现在既可配置上游 Gateway，也可直接导入 API Key；auto 会优先识别上游',
    });
  }

  ['exa', 'firecrawl'].forEach((service) => {
    if (!SERVICE_META[service]) return;
    const payload = services?.[service] || {};
    const active = Number(payload.keys_active || 0);
    const total = Number(payload.keys_total || 0);
    const remaining = service === 'exa'
      ? null
      : Number(payload.real_quota?.total_remaining ?? Number.NaN);
    if (total <= 0) {
      cards.push({
        label: getServiceDisplayLabel(service),
        tone: 'danger',
        title: '待导入 Key',
        desc: service === 'exa'
          ? '导入后即可启用独立网页发现路由'
          : '导入后即可启用正文抓取与抽取链路',
      });
      return;
    }
    if (active <= 0) {
      cards.push({
        label: getServiceDisplayLabel(service),
        tone: 'warn',
        title: 'Key 全部停用',
        desc: `已导入 ${fmtNum(total)} 个 Key，但当前没有活跃 Key`,
      });
      return;
    }
    if (Number.isFinite(remaining) && remaining <= 100) {
      cards.push({
        label: getServiceDisplayLabel(service),
        tone: 'warn',
        title: `额度偏低 · ${fmtNum(remaining)}`,
        desc: `活跃 ${fmtNum(active)} / 总数 ${fmtNum(total)}`,
      });
      return;
    }
    cards.push({
      label: getServiceDisplayLabel(service),
      tone: 'ok',
      title: service === 'exa' ? '独立搜索池' : '抽取线路就绪',
      desc: `活跃 ${fmtNum(active)} / 总数 ${fmtNum(total)}`,
    });
  });

  if (socialState.canProxySearch && (social?.mode === 'local' || social?.admin_connected)) {
    cards.push({
      label: 'Social / X',
      tone: 'ok',
      title: social?.mode === 'local'
        ? '本地 Key 池已就绪'
        : (social?.admin_api_version === 'v3' ? 'v3 管理统计已连接' : 'v2 上游已连接'),
      desc: `${socialTokenSourceLabel(social?.token_source || '')} · /social/search 已就绪`,
    });
  } else if (socialState.canProxySearch) {
    cards.push({
      label: 'Social / X',
      tone: 'warn',
      title: '已可转发搜索',
      desc: `上游 key ${fmtNum(socialState.upstreamApiKeyCount)} · 客户端 token ${fmtNum(socialState.acceptedTokenCount)} · 后台统计未接通`,
    });
  } else if (isSocialModelCoolingDown(socialState)) {
    cards.push({
      label: 'Social / X',
      tone: 'warn',
      title: '上游模型额度冷却中',
      desc: `连接 Key 仍然有效；${socialState.modelRecovery.cooldowns.map((item) => item.model).join('、')} 路由额度暂不可用，冷却结束后自动探测恢复`,
    });
  } else if (social?.admin_connected) {
    cards.push({
      label: 'Social / X',
      tone: 'danger',
      title: '管理已连接，推理待配置',
      desc: '补充 grok2api v3 g2a_ client key 后，/social/search 才会就绪',
    });
  } else {
    cards.push({
      label: 'Social / X',
      tone: 'danger',
      title: '待配置上游',
      desc: '补 grok2api v3 client key 或兼容上游 key 后，统一 token 会自动复用',
    });
  }

  const targetByLabel = { Tavily: 'tavily', Exa: 'exa', Firecrawl: 'firecrawl', 'Social / X': 'social' };
  return cards.map((card) => ({...card, target: targetByLabel[card.label] || ''}));
}

function getQuickstartInstallHint(tokenCount, routeCards) {
  const readyProviders = routeCards.filter((card) => card.tone === 'ok').map((card) => card.label);
  const pendingProviders = routeCards.filter((card) => card.tone !== 'ok').map((card) => card.label);
  if (!tokenCount) {
    return {
      title: '先创建通用 token',
      detail: '创建后控制台会立刻刷新可复制的 .env，并把当前 provider 接线结果一起写进去。',
    };
  }
  if (pendingProviders.length) {
    return {
      title: `先接入 ${readyProviders.join(' / ') || '已就绪路由'}`,
      detail: `${pendingProviders.join(' / ')} 还没完全接通，但后续补线后会自动复用同一个通用 token。`,
    };
  }
  return {
    title: '复制 .env → 执行 ./install.sh → 验收 mysearch_health',
    detail: '当前统一 token 已可覆盖控制台里的全部路由，按最短路径安装即可完成接入。',
  };
}

function getOverviewSummary(services, social) {
  const names = Object.keys(WORKSPACE_META).filter((name) => name !== 'overview');
  const signals = names.map((name) => {
    const signal = workspaceSignal(name, services, social);
    return {
      name,
      label: WORKSPACE_META[name].label,
      tone: signal.tone,
      status: signal.label,
      summary: signal.summary,
      snapshot: signal.snapshot || {},
    };
  });
  const danger = signals.filter((item) => item.tone === 'danger');
  const warn = signals.filter((item) => item.tone === 'warn');
  const snapshots = signals.map((item) => item.snapshot);
  const sum = (pick) => snapshots.reduce((total, item) => total + Number(pick(item) || 0), 0);
  return {
    signals,
    danger,
    warn,
    connected: signals.length - danger.length,
    total: signals.length,
    keysTotal: sum((item) => item.keysTotal),
    keysActive: sum((item) => item.keysActive),
    tokensCount: sum((item) => item.tokensCount),
    todayCount: sum((item) => item.todayCount),
  };
}

function getWorkspaceSnapshot(service, services, social) {
  if (service === 'overview') {
    const summary = getOverviewSummary(services, social);
    return {
      keysTotal: summary.keysTotal,
      keysActive: summary.keysActive,
      tokensCount: summary.tokensCount,
      todayCount: summary.todayCount,
      remaining: null,
      remainingLabel: '—',
      primaryMetricLabel: '已接通',
      primaryMetricValue: summary.connected,
      modeLabel: '聚合视图',
    };
  }
  if (service === 'social') {
    const stats = social?.stats || {};
    const socialState = getSocialUpstreamState(social || {});
    const hasFullStats = socialState.level === 'full';
    const isV3Admin = social?.admin_api_version === 'v3' || stats.schema === 'grok2api_v3_accounts';
    if (hasFullStats && isV3Admin) {
      return {
        keysTotal: Number(stats.account_total || 0),
        keysActive: Number(stats.account_available || 0),
        tokensCount: socialState.acceptedTokenCount,
        todayCount: Number(stats.requests_24h || 0),
        remaining: null,
        remainingLabel: '24h 请求',
        primaryMetricLabel: '可用账号',
        primaryMetricValue: Number(stats.account_available || 0),
        quaternaryMetricLabel: '24h 请求',
        quaternaryMetricValue: Number(stats.requests_24h || 0),
        modeLabel: socialModeLabel(social?.mode || 'local'),
      };
    }
    return {
      keysTotal: hasFullStats ? Number(stats.token_total || 0) : socialState.acceptedTokenCount,
      keysActive: hasFullStats ? Number(stats.token_normal || 0) : socialState.upstreamApiKeyCount,
      tokensCount: hasFullStats ? Number(stats.token_total || 0) : socialState.acceptedTokenCount,
      todayCount: hasFullStats ? Number(stats.total_calls || 0) : 0,
      remaining: hasFullStats ? Number(stats.chat_remaining || 0) : null,
      remainingLabel: hasFullStats ? 'Chat 剩余' : '客户端 Token',
      primaryMetricLabel: hasFullStats ? '正常 Token' : '上游 Key',
      primaryMetricValue: hasFullStats ? Number(stats.token_normal || 0) : socialState.upstreamApiKeyCount,
      quaternaryMetricLabel: hasFullStats ? 'Chat 剩余' : '客户端 Token',
      quaternaryMetricValue: hasFullStats ? Number(stats.chat_remaining || 0) : socialState.acceptedTokenCount,
      modeLabel: socialModeLabel(social?.mode || 'local'),
    };
  }

  const payload = services?.[service] || {};
  const quota = payload.real_quota || {};
  const tavilyState = service === 'tavily' ? getTavilyRuntimeState(payload) : null;
  const tavilyUpstream = service === 'tavily' ? getTavilyUpstreamSummary(payload) : null;
  const tavilyUsingUpstream = tavilyState?.effectiveMode === 'upstream';
  return {
    keysTotal: tavilyUsingUpstream
      ? (tavilyUpstream?.available ? tavilyUpstream.totalKeys : (tavilyState.upstreamConfigured ? 1 : 0))
      : Number(payload.keys_total || 0),
    keysActive: tavilyUsingUpstream
      ? (tavilyUpstream?.available ? tavilyUpstream.activeKeys : (tavilyState.upstreamConfigured ? 1 : 0))
      : Number(payload.keys_active || 0),
    tokensCount: Number((payload.tokens || []).length),
    todayCount: Number(payload.overview?.today_count || 0),
    remaining: service === 'exa' || tavilyUsingUpstream
      ? (tavilyUsingUpstream && tavilyUpstream?.available ? tavilyUpstream.totalQuotaRemaining : null)
      : (quota.total_remaining ?? null),
    remainingLabel: tavilyUsingUpstream
      ? '上游剩余'
      : (service === 'exa' ? '实时额度' : '真实剩余'),
    primaryMetricLabel: tavilyUsingUpstream ? '上游活跃 Key' : '活跃 Key',
    primaryMetricValue: tavilyUsingUpstream
      ? (tavilyUpstream?.available ? tavilyUpstream.activeKeys : (tavilyState.upstreamConfigured ? 1 : 0))
      : Number(payload.keys_active || 0),
    quaternaryMetricLabel: tavilyUsingUpstream
      ? (tavilyUpstream?.available ? '上游剩余' : '本地 Key')
      : (service === 'exa' ? '实时额度' : '真实剩余'),
    quaternaryMetricValue: tavilyUsingUpstream
      ? (tavilyUpstream?.available ? tavilyUpstream.totalQuotaRemaining : tavilyState.localKeyCount)
      : (service === 'exa' ? null : (quota.total_remaining ?? null)),
    modeLabel: service === 'tavily'
      ? tavilyModeLabel(tavilyState.effectiveMode)
      : '独立池',
  };
}

function workspaceSignal(service, services, social) {
  const snapshot = getWorkspaceSnapshot(service, services, social);
  const meta = WORKSPACE_META[service] || {};

  if (service === 'overview') {
    const summary = getOverviewSummary(services, social);
    if (summary.danger.length) {
      return {
        tone: 'danger',
        label: `${summary.danger.length} 项待接通`,
        summary: `${summary.danger.map((item) => item.label).join(' / ')} 尚未接通，需要先完成配置。`,
        snapshot,
      };
    }
    if (summary.warn.length) {
      return {
        tone: 'warn',
        label: `${summary.warn.length} 项需关注`,
        summary: `${summary.warn.map((item) => item.label).join(' / ')} 需要关注，其余工作台运行正常。`,
        snapshot,
      };
    }
    return {
      tone: 'ok',
      label: '全部正常',
      summary: '所有已启用工作台都已接通并运行正常。',
      snapshot,
    };
  }

  if (service === 'social') {
    const socialState = getSocialUpstreamState(social || {});
    if (!socialState.canProxySearch) {
      if (isSocialModelCoolingDown(socialState)) {
        return {
          tone: 'warn',
          label: '模型额度冷却中',
          summary: `${meta.label} 连接 Key 仍然有效，是上游模型路由额度暂不可用；冷却结束后自动探测恢复。`,
          snapshot,
        };
      }
      return {
        tone: 'danger',
        label: socialState.adminConnected ? '推理待配置' : '待配置',
        summary: socialState.adminConnected
          ? `${meta.label} 管理统计已连接，但还缺少可用推理凭据。`
          : `${meta.label} 还没有接通上游兼容路由。`,
        snapshot,
      };
    }
    if (snapshot.keysActive <= 0) {
      return {
        tone: 'warn',
        label: '需要关注',
        summary: `${meta.label} 已接通，但当前没有正常 token。`,
        snapshot,
      };
    }
    return {
      tone: 'ok',
      label: '运行中',
      summary: `${meta.label} 已接通，可直接向外转发 /social/search。`,
      snapshot,
    };
  }

  if (service === 'tavily') {
    const tavilyState = getTavilyRuntimeState(services?.[service] || {});
    if (tavilyState.effectiveMode === 'upstream') {
      if (!tavilyState.upstreamConfigured) {
        return {
          tone: 'danger',
          label: '待配置上游',
          summary: `${meta.label} 当前切到了上游模式，但还没有可用的上游凭证。`,
          snapshot,
        };
      }
      return {
        tone: 'ok',
        label: '上游转发中',
        summary: `${meta.label} 当前通过上游 Gateway 转发；本地 API Key 池只作为备用库存。`,
        snapshot,
      };
    }
  }

  if (snapshot.keysTotal <= 0) {
    return {
      tone: 'danger',
      label: '待导入 Key',
        summary: service === 'tavily'
          ? `${meta.label} 还没有接通；你可以配置上游 Gateway，也可以直接导入 API Key 池。`
          : `${meta.label} 还没有导入可用 Key。`,
        snapshot,
      };
  }

  if (snapshot.keysActive <= 0) {
    return {
      tone: 'warn',
      label: 'Key 全部停用',
      summary: `${meta.label} 当前没有活跃 Key，请先启用或重新导入。`,
      snapshot,
    };
  }

  if (snapshot.remaining !== null && Number.isFinite(Number(snapshot.remaining)) && Number(snapshot.remaining) <= 100) {
    return {
      tone: 'warn',
      label: '额度偏低',
      summary: `${meta.label} 剩余额度较低，建议尽快同步或补充 Key。`,
      snapshot,
    };
  }

  return {
    tone: 'ok',
    label: '运行中',
    summary: `${meta.label} 当前工作台状态稳定，可以继续签发 Token 或同步额度。`,
    snapshot,
  };
}

function renderHeroFocus(services, social) {
  const root = document.getElementById('hero-focus');
  if (!root) return;

  const signal = workspaceSignal(activeService, services, social);
  const snapshot = signal.snapshot;
  const meta = WORKSPACE_META[activeService] || {};
  const focusName = root.querySelector('.hero-focus-name');
  const focusStatus = root.querySelector('.hero-focus-status');
  const focusDesc = root.querySelector('.hero-focus-desc');
  const focusStamp = document.getElementById('hero-focus-stamp');
  const signalDot = document.getElementById('hero-focus-signal');

  if (focusName) focusName.textContent = meta.label || '未知工作台';
  if (focusStatus) {
    focusStatus.textContent = signal.label;
    focusStatus.className = `hero-focus-status is-${signal.tone}`;
  }
  if (focusDesc) {
    focusDesc.textContent = activeService === 'overview'
      ? signal.summary
      : `${signal.summary} 当前模式：${snapshot.modeLabel}。`;
  }
  if (focusStamp) {
    focusStamp.textContent = latestStatsMeta.generated_at
      ? `最近刷新 ${formatTime(latestStatsMeta.generated_at)}`
      : '等待刷新';
  }
  if (signalDot) {
    signalDot.className = `hero-focus-signal is-${signal.tone}`;
  }
}

function buildSocialProxyEnv(social) {
  const mode = social?.mode || 'local';
  const baseUrl = mode === 'local'
    ? (social.local_base_url || 'https://api.x.ai/v1')
    : (social.upstream_base_url || 'https://media.example.com/v1');
  const adminBaseUrl = social.admin_base_url || (social.upstream_base_url || baseUrl).replace(/\/v1$/, '');
  const adminUsername = social.admin_username || 'admin';
  const model = social.model || 'grok-4.20-0309';
  const fallbackModel = social.fallback_model || 'grok-4.3';
  if (mode === 'local') {
    return `# 本地模式：只使用本地 Social/X API key 池
SOCIAL_GATEWAY_LOCAL_BASE_URL=${baseUrl}
SOCIAL_GATEWAY_LOCAL_RESPONSES_PATH=${social.local_responses_path || '/responses'}
SOCIAL_GATEWAY_LOCAL_API_KEY=YOUR_XAI_API_KEY
SOCIAL_GATEWAY_MODEL=${model}
SOCIAL_GATEWAY_FALLBACK_MODEL=${fallbackModel}

# 可选：单独保护 /social/search；留空时复用 Proxy 通用 token
# SOCIAL_GATEWAY_TOKEN=`;
  }
  return `# 上游模式：在上游客户端密钥页面创建 g2a_ key
SOCIAL_GATEWAY_UPSTREAM_BASE_URL=${baseUrl}
SOCIAL_GATEWAY_UPSTREAM_API_KEY=YOUR_GROK2API_G2A_CLIENT_KEY
SOCIAL_GATEWAY_MODEL=${model}
SOCIAL_GATEWAY_FALLBACK_MODEL=${fallbackModel}

# 可选：接通 grok2api v3 管理统计
SOCIAL_GATEWAY_ADMIN_BASE_URL=${adminBaseUrl}
SOCIAL_GATEWAY_ADMIN_USERNAME=${adminUsername}
SOCIAL_GATEWAY_ADMIN_PASSWORD=YOUR_GROK2API_ADMIN_PASSWORD

# 仅 grok2api v2-compatible legacy 部署需要后台 app_key 自动继承
# SOCIAL_GATEWAY_ADMIN_APP_KEY=YOUR_GROK2API_V2_APP_KEY
# 可选：单独保护 /social/search；留空时复用 Proxy 通用 token
# SOCIAL_GATEWAY_TOKEN=`;
}

function buildSocialMySearchEnv(social) {
  const baseUrl = location.origin;
  const socialReady = getSocialUpstreamState(social || {}).canProxySearch;
  return `# 推荐：直接用 MySearch 通用 token，一次接上 Tavily / Firecrawl / Social
MYSEARCH_PROXY_BASE_URL=${baseUrl}
MYSEARCH_PROXY_API_KEY=YOUR_MYSEARCH_PROXY_TOKEN
MYSEARCH_EXA_ENABLED=${window.EXA_ENABLED === true}

# 当前 Social / X ${socialReady ? '已经接通，可直接复用上面的通用 token。' : '还没完全接通；上面的通用 token 先可用于 Tavily / Firecrawl。'}

# 如果你只想单独接 Social / X，也可以显式写 compatible 模式：
MYSEARCH_XAI_SEARCH_MODE=compatible
MYSEARCH_XAI_SOCIAL_BASE_URL=${baseUrl}
MYSEARCH_XAI_SOCIAL_SEARCH_PATH=/social/search
MYSEARCH_XAI_API_KEY=YOUR_MYSEARCH_PROXY_TOKEN`;
}

function buildMySearchEnv(mysearch, social, { includeSecret = false } = {}) {
  const baseUrl = location.origin;
  const token = includeSecret && mysearch?.tokens?.[0]?.token
    ? mysearch.tokens[0].token
    : 'YOUR_MYSEARCH_PROXY_TOKEN';
  const routeCards = getQuickstartProviderCards(latestServices, social || {});
  const readyProviders = routeCards.filter((card) => card.tone === 'ok').map((card) => card.label);
  const pendingProviders = routeCards.filter((card) => card.tone !== 'ok').map((card) => `${card.label}: ${card.title}`);
  const socialReady = getSocialUpstreamState(social || {}).canProxySearch;
  return `# 最省事的接法：只填这两项，MySearch 会默认走当前 proxy
MYSEARCH_PROXY_BASE_URL=${baseUrl}
MYSEARCH_PROXY_API_KEY=${token}
MYSEARCH_EXA_ENABLED=${window.EXA_ENABLED === true}

# 当前路由状态：
${routeCards.map((card) => `# - ${card.label}: ${card.title}${card.desc ? ` · ${card.desc}` : ''}`).join('\n')}

# 说明：
# - 当前已就绪 provider：${readyProviders.length ? readyProviders.join(' / ') : '暂无，先在控制台接线'}
# - Social / X ${socialReady ? '当前已接通，会默认复用同一个 token' : '当前还没完全接通，后续接好后也会自动复用同一个 token'}
# - ${pendingProviders.length ? `仍需关注：${pendingProviders.join('；')}` : '当前统一 token 已可覆盖控制台里的所有路由'}

# 可选：如果你想把 MCP 额外暴露成远程 HTTP，再补这一段
# MYSEARCH_MCP_HOST=0.0.0.0
# MYSEARCH_MCP_PORT=8000
# MYSEARCH_MCP_STREAMABLE_HTTP_PATH=/mcp`;
}

function buildMySearchInstall() {
  return `git clone https://github.com/skernelx/MySearch-Proxy.git
cd MySearch-Proxy
cp mysearch/.env.example mysearch/.env

# 把上面的 MYSEARCH_PROXY_* 粘进去后执行
./install.sh

# 如果你想作为远程 MCP 提供给别的客户端：
./venv/bin/python -m mysearch \\
  --transport streamable-http \\
  --host 0.0.0.0 \\
  --port 8000 \\
  --streamable-http-path /mcp`;
}

function renderSocialBoard(social) {
  const stats = social?.stats || {};
  const isV3Admin = social?.admin_api_version === 'v3' || stats.schema === 'grok2api_v3_accounts';
  const socialState = getSocialUpstreamState(social || {});
  const localMode = social?.mode === 'local';
  const statusText = socialStatusLabel(social);
  const authText = social?.client_auth_configured ? '已允许客户端调用 /social/search' : '还没有设置客户端 token';
  const videoValue = stats.video_remaining === null
    ? '<div class="value muted is-text">无法统计</div>'
    : `<div class="value muted">${fmtNum(stats.video_remaining)}</div>`;
  let foot = localMode
    ? '本地模式仅使用本地 Social/X Key 池，不连接上游管理后台。'
    : '上游模式尚未接通。请补齐上游 client key；如需管理统计，再填写后台管理员账号。';
  if (localMode && social?.upstream_key_configured) {
    foot = '本地模式已接通；请求只从本地 Social/X Key 池轮询。';
  } else if (social?.admin_connected) {
    foot = isV3Admin
      ? '当前通过 grok2api v3 管理 API 同步账号状态与请求统计；推理仍独立使用 g2a_ client key。'
      : '当前通过 legacy v2 后台同步 token 状态和剩余额度。对外仍统一提供 /social/search 结果结构。';
  } else if (social?.upstream_key_configured) {
    foot = '当前已经能转发 Social 搜索，但还没有管理统计。v3 请补管理员用户名和密码；v2-compatible 才使用 app key。';
  }
  const errorLine = social?.error
    ? `<div class="social-board-foot is-error">最近错误：${escapeHtml(social.error)}</div>`
    : '';

  if (socialState.level !== 'full') {
    document.getElementById('social-board').innerHTML = `
      <div class="social-board-top">
        <div>
          <div class="social-board-kicker">Social / X 状态</div>
          <div class="social-board-title">Social / X Router</div>
        </div>
      </div>
      <div class="social-board-desc">
        ${localMode ? '当前明确使用本地 Key 池，只展示本地调度和客户端鉴权状态。' : '当前还没有拿到完整后台 token 面板，所以这里只展示基础接线状态。'}
      </div>
      <div class="social-board-summary">
        <div class="social-board-summary-item">
          <div class="label">当前状态</div>
          <div class="value">${escapeHtml(statusText)}</div>
        </div>
        <div class="social-board-summary-item">
          <div class="label">搜索转发</div>
          <div class="value">${socialState.canProxySearch ? '已可转发' : '待补鉴权'}</div>
        </div>
        <div class="social-board-summary-item">
          <div class="label">客户端访问</div>
          <div class="value">${escapeHtml(authText)}</div>
        </div>
        <div class="social-board-summary-item">
          <div class="label">后台状态</div>
          <div class="value">${localMode ? '不参与' : (socialState.adminConnected ? '已接通' : '未接通')}</div>
        </div>
      </div>
      <div class="social-board-foot">
        <strong>${statusText}</strong> ${socialState.detail || foot}
      </div>
      ${errorLine}
    `;
    return;
  }

  const metricGrid = isV3Admin ? `
      <div class="social-metric">
        <div class="label">账号总数</div>
        <div class="value">${fmtNum(stats.account_total || 0)}</div>
      </div>
      <div class="social-metric">
        <div class="label">账号可用</div>
        <div class="value ok">${fmtNum(stats.account_available || 0)}</div>
      </div>
      <div class="social-metric">
        <div class="label">恢复中</div>
        <div class="value warn">${fmtNum(stats.account_recovering || 0)}</div>
      </div>
      <div class="social-metric">
        <div class="label">需要处理</div>
        <div class="value danger">${fmtNum(stats.account_attention || 0)}</div>
      </div>
      <div class="social-metric">
        <div class="label">24h 请求</div>
        <div class="value info">${fmtNum(stats.requests_24h || 0)}</div>
      </div>
      <div class="social-metric">
        <div class="label">历史请求</div>
        <div class="value">${fmtNum(stats.total_calls || 0)}</div>
      </div>
    ` : `
      <div class="social-metric">
        <div class="label">Token 总数</div>
        <div class="value">${fmtNum(stats.token_total || 0)}</div>
      </div>
      <div class="social-metric">
        <div class="label">Token 正常</div>
        <div class="value ok">${fmtNum(stats.token_normal || 0)}</div>
      </div>
      <div class="social-metric">
        <div class="label">Token 限流</div>
        <div class="value warn">${fmtNum(stats.token_limited || 0)}</div>
      </div>
      <div class="social-metric">
        <div class="label">Token 失效</div>
        <div class="value danger">${fmtNum(stats.token_invalid || 0)}</div>
      </div>
      <div class="social-metric">
        <div class="label">Chat 剩余</div>
        <div class="value">${fmtNum(stats.chat_remaining || 0)}</div>
      </div>
      <div class="social-metric">
        <div class="label">Image 剩余</div>
        <div class="value info">${fmtNum(stats.image_remaining || 0)}</div>
      </div>
      <div class="social-metric">
        <div class="label">Video 剩余</div>
        ${videoValue}
      </div>
      <div class="social-metric">
        <div class="label">总调用次数</div>
        <div class="value">${fmtNum(stats.total_calls || 0)}</div>
      </div>
    `;

  document.getElementById('social-board').innerHTML = `
    <div class="social-board-top">
      <div>
        <div class="social-board-kicker">Social / X 状态</div>
        <div class="social-board-title">Social / X Router</div>
      </div>
    </div>
    <div class="social-board-desc">
      ${isV3Admin ? '这里展示 grok2api v3 账号可用性和请求统计；额度口径由上游账号类型决定，不再套用旧 token quota 字段。' : '这里展示 legacy token 池状态；对外仍是一套统一的 Social / X 结果结构。'}
    </div>
    <div class="social-board-grid">
      ${metricGrid}
    </div>
    <div class="social-board-summary">
      <div class="social-board-summary-item">
        <div class="label">当前状态</div>
        <div class="value">${escapeHtml(statusText)}</div>
      </div>
      <div class="social-board-summary-item">
        <div class="label">客户端访问</div>
        <div class="value">${escapeHtml(authText)}</div>
      </div>
      <div class="social-board-summary-item">
        <div class="label">管理接口</div>
        <div class="value">${isV3Admin ? 'grok2api v3' : 'legacy v2'}</div>
      </div>
      <div class="social-board-summary-item">
        <div class="label">搜索转发</div>
        <div class="value">${socialState.canProxySearch ? '已可转发' : '待补鉴权'}</div>
      </div>
    </div>
    <div class="social-board-foot">
      <strong>${statusText}</strong> ${foot}
    </div>
    ${errorLine}
  `;
}

function renderSocialIntegration(social) {
  const socialState = getSocialUpstreamState(social || {});
  const localMode = social?.mode === 'local';
  const mode = socialModeLabel(social?.mode || 'local');
  const source = socialTokenSourceLabel(social?.token_source || '');
  const proxyConfigured = Boolean(social?.upstream_key_configured);
  const clientConfigured = Boolean(social?.client_auth_configured);
  const authLabel = clientConfigured ? '已就绪' : '未配置';
  const statusLabel = socialStatusLabel(social);
  const upstreamBase = localMode
    ? (social?.local_base_url || 'https://api.x.ai/v1')
    : (social?.upstream_base_url || 'https://media.example.com/v1');
  const adminBase = localMode ? '当前模式不参与' : (social?.admin_base_url || '未设置');
  let note = localMode
    ? '本地模式使用本地 Key 池，所有上游 Admin 配置均不参与当前请求。'
    : '上游模式请填写网关地址和可用于推理的 client key。';
  if (localMode && social?.upstream_key_configured) {
    note = '本地 Key 池已配置，当前请求不会读取上游管理后台。';
  } else if (social?.admin_connected) {
    note = social?.admin_api_version === 'v3'
      ? 'v3 管理统计已连通；推理继续使用独立 g2a_ client key，不复用管理员会话。'
      : '当前 legacy v2 后台自动继承已连通；推理凭据来自旧 app key 合同。';
  } else if (social?.upstream_key_configured) {
    note = '当前上游调用凭据已配置，可以直接使用 /social/search。';
  }
  const noteClass = social?.error ? 'integration-note is-error' : 'integration-note';

  document.getElementById('social-integration').innerHTML = `
    <div class="social-integration-head">
      <div>
        <div class="service-brief-note">Compatibility Layer</div>
        <h3>Social / X 接入</h3>
      </div>
      <span class="detail-pill">摘要优先</span>
    </div>
    <p class="desc">${localMode ? '本地模式直接维护 Social/X Key 池；上游模式连接 grok2api 或兼容网关。两套来源互斥，不会合并调度。' : '上游模式使用独立 client key 调用 /responses，并可通过 Admin API 读取账号和请求统计。'}</p>
    <div class="integration-summary integration-summary-compact">
      <div class="integration-summary-item">
        <div class="label">当前状态</div>
        <div class="value">${escapeHtml(statusLabel)}</div>
      </div>
      <div class="integration-summary-item">
        <div class="label">工作模式</div>
        <div class="value">${escapeHtml(mode)}</div>
      </div>
      <div class="integration-summary-item">
        <div class="label">Token 来源</div>
        <div class="value is-tight">${escapeHtml(source)}</div>
      </div>
      <div class="integration-summary-item">
        <div class="label">客户端鉴权</div>
        <div class="value">${escapeHtml(authLabel)}</div>
      </div>
    </div>
    <details class="integration-fold" open>
      <summary>接线详情</summary>
      <div class="integration-summary integration-summary-detail">
        <div class="integration-summary-item integration-summary-item-wide">
          <div class="label">${localMode ? '本地接口' : '上游接口'}</div>
          <div class="value mono">${escapeHtml(upstreamBase)}</div>
        </div>
        <div class="integration-summary-item integration-summary-item-wide">
          <div class="label">后台地址</div>
          <div class="value mono">${escapeHtml(adminBase)}</div>
        </div>
        <div class="integration-summary-item">
          <div class="label">接入结果</div>
          <div class="value">${proxyConfigured ? `已拿到可用${localMode ? '本地' : '上游'} key` : `尚未拿到${localMode ? '本地' : '上游'} key`}</div>
        </div>
        <div class="integration-summary-item">
          <div class="label">可调度 / 隔离 Key</div>
          <div class="value">${fmtNum(socialState.upstreamAvailableKeyCount)} / ${fmtNum(socialState.upstreamUnavailableKeyCount)}</div>
        </div>
        <div class="integration-summary-item">
          <div class="label">客户端 Token 数</div>
          <div class="value">${fmtNum(socialState.acceptedTokenCount)}</div>
        </div>
        <div class="integration-summary-item">
          <div class="label">兼容形态</div>
          <div class="value is-tight">X Search Router</div>
          <div class="value-meta">compatible route</div>
        </div>
      </div>
    </details>
    <div class="${noteClass}">
      <div class="integration-note-copy">
        <strong>${escapeHtml(statusLabel)}</strong>
        <span>${escapeHtml(note)}</span>
        ${social?.error ? `<span class="integration-note-error">最近错误：${escapeHtml(social.error)}</span>` : ''}
      </div>
    </div>
    <div class="code-toolbar">
      <div class="endpoint">Proxy 端环境变量。先补 g2a_ client key；需要管理统计时再补管理员密码。</div>
      <button class="btn btn-sm" type="button" onclick="copyCode('social-proxy-env', this)">复制 Proxy 配置</button>
    </div>
    <pre class="code-block mono" id="social-proxy-env" tabindex="0"></pre>
    <div class="code-toolbar" style="margin-top:12px">
      <div class="endpoint">MySearch / MCP / Skill 端环境变量。现在更推荐直接使用 MySearch 通用 token，一次接上全部路由。</div>
      <button class="btn btn-sm" type="button" onclick="copyCode('social-mysearch-env', this)">复制 MySearch 配置</button>
    </div>
    <pre class="code-block mono" id="social-mysearch-env" tabindex="0"></pre>
  `;

  document.getElementById('social-proxy-env').textContent = buildSocialProxyEnv(social || {});
  document.getElementById('social-mysearch-env').textContent = buildSocialMySearchEnv(social || {});
}

function renderMySearchQuickstart(mysearch, social) {
  const root = document.getElementById('mysearch-quickstart');
  if (!root) return;

  const tokens = mysearch?.tokens || [];
  const tokenCount = tokens.length;
  const todayCount = mysearch?.overview?.today_count || 0;
  const monthCount = mysearch?.overview?.month_count || 0;
  const routeCards = getQuickstartProviderCards(latestServices, social || {});
  const readyProviders = routeCards.filter((card) => card.tone === 'ok');
  const pendingProviders = routeCards.filter((card) => card.tone !== 'ok');
  const installHint = getQuickstartInstallHint(tokenCount, routeCards);
  const noteClass = tokenCount > 0 ? 'integration-note' : 'integration-note is-error';
  const note = tokenCount > 0
    ? pendingProviders.length
      ? `这里创建的是 MySearch 通用 token。它已经能被当前已接通的 provider 直接复用；${pendingProviders.map((card) => card.label).join(' / ')} 还没完全接通，后续补齐后也会自动纳入统一入口。`
      : '这里创建的是 MySearch 通用 token。它会同时被 Tavily / Firecrawl / Exa / Social 路由接受。'
    : '先创建一个 MySearch 通用 token。创建后控制台会自动生成可直接复制的 .env 配置。';
  const noteAction = tokenCount > 0
    ? ''
    : '<button class="btn btn-primary btn-sm" type="button" onclick="createMySearchBootstrapToken(this)">立即创建并生成 .env</button>';

  root.innerHTML = `
    <div class="service-head">
      <div class="service-head-copy">
        <span class="service-chip" data-service="mysearch">Unified Client Entry</span>
        <h2>统一接入配置</h2>
        <p>这块不是 provider 池，而是给 Codex / Claude Code / 其他 MCP 客户端准备的统一接入层。目标是把连接方式、安装命令和通用 token 收成一条稳定入口，减少手动区分底层服务。</p>
        <div class="service-head-route">
          <span class="service-head-route-label">Route</span>
          <span class="mono">统一入口: MYSEARCH_PROXY_BASE_URL + MYSEARCH_PROXY_API_KEY</span>
        </div>
      </div>
      <div class="service-tools">
        <div class="service-tool-kicker">Client Ready · ${fmtNum(readyProviders.length)}/${fmtNum(routeCards.length)}</div>
        <div class="service-sync-meta">推荐直接复制下面的 <span class="mono">MYSEARCH_PROXY_*</span> 配置，不再手写一堆 provider 地址。</div>
        <div class="service-sync-meta">当前已就绪：${escapeHtml(readyProviders.map((card) => card.label).join(' / ') || '暂无')}</div>
        <div class="service-sync-meta">通用 Token 前缀：<span class="mono">${escapeHtml(mysearch?.token_prefix || 'mysp-')}</span></div>
        <div class="service-tool-actions">${autoRefreshButtonHtml()}</div>
      </div>
    </div>
    <div class="service-body">
      <div class="quickstart-tabs workspace-tabs" role="tablist" aria-label="MySearch 接入任务">
        <button type="button" class="workspace-tab quickstart-tab is-active" id="quickstart-tab-config" role="tab" aria-selected="true" aria-controls="quickstart-panel-config" tabindex="0" data-quickstart-tab="config" onclick="setQuickstartTab('config')">配置</button>
        <button type="button" class="workspace-tab quickstart-tab" id="quickstart-tab-install" role="tab" aria-selected="false" aria-controls="quickstart-panel-install" tabindex="-1" data-quickstart-tab="install" onclick="setQuickstartTab('install')">安装</button>
        <button type="button" class="workspace-tab quickstart-tab" id="quickstart-tab-tokens" role="tab" aria-selected="false" aria-controls="quickstart-panel-tokens" tabindex="-1" data-quickstart-tab="tokens" onclick="setQuickstartTab('tokens')">Token</button>
      </div>
      <div class="quickstart-grid">
        <section class="subcard api-shell quickstart-card quickstart-primary-card" id="quickstart-panel-config" role="tabpanel" aria-labelledby="quickstart-tab-config" aria-hidden="false" data-quickstart-panel="config">
          <div class="quickstart-card-head">
            <div class="quickstart-card-copy">
              <div class="service-brief-note">Access Config</div>
              <h3>一键配置</h3>
              <p class="desc">推荐把 MySearch 统一接到当前 proxy。这样客户端只认一个 base URL 和一个通用 token，底层 Tavily / Firecrawl / Exa / Social 都由 proxy 负责收口。</p>
            </div>
            <span class="detail-pill">统一入口</span>
          </div>
          <div class="quickstart-primary-layout">
            <div class="quickstart-visual-col">
              <div class="quickstart-visual-head">
                <div class="label">Provider Readiness</div>
                <strong>${fmtNum(readyProviders.length)} / ${fmtNum(routeCards.length)} 已接通</strong>
                <span>${pendingProviders.length ? `待补：${pendingProviders.map((card) => card.label).join(' / ')}` : '四条路由都已接通，可直接复制统一接入配置。'}</span>
              </div>
              <div class="quickstart-route-strip">
                ${routeCards.map((card) => `
                  <a class="quickstart-route-card is-${card.tone}" href="/#/${escapeHtml(card.target)}" title="前往 ${escapeHtml(card.label)} 工作台">
                    <div class="label">${escapeHtml(card.label)}</div>
                    <strong>${escapeHtml(card.title)}</strong>
                    <span>${escapeHtml(card.desc)}</span>
                  </a>
                `).join('')}
              </div>
              <div class="integration-summary">
                <div class="integration-summary-item integration-summary-item-wide">
                  <div class="label">Proxy Base URL</div>
                  <div class="value mono">${escapeHtml(location.origin)}</div>
                </div>
                <div class="integration-summary-item">
                  <div class="label">通用 Token</div>
                  <div class="value">${fmtNum(tokenCount)}</div>
                </div>
                <div class="integration-summary-item">
                  <div class="label">今日 / 本月调用</div>
                  <div class="value">${fmtNum(todayCount)} <span class="muted">/ ${fmtNum(monthCount)}</span></div>
                </div>
                <div class="integration-summary-item">
                  <div class="label">Provider Ready</div>
                  <div class="value">${fmtNum(readyProviders.length)} / ${fmtNum(routeCards.length)}</div>
                </div>
              </div>
            </div>
            <div class="quickstart-config-col">
              <div class="${noteClass}">
                <div class="integration-note-copy">
                  <strong>${tokenCount > 0 ? '可以直接复制配置了' : '还差一个通用 token'}</strong>
                  <span>${escapeHtml(note)}</span>
                </div>
                ${noteAction}
              </div>
              <div class="code-toolbar">
                <div class="endpoint">复制到 <span class="mono">mysearch/.env</span> 就能用。默认已经包含统一 proxy 接法。</div>
                <button class="btn btn-sm" type="button" onclick="copyMySearchEnv(this)">复制含 Token 的 .env</button>
              </div>
              <pre class="code-block mono" id="mysearch-proxy-env" tabindex="0"></pre>
            </div>
          </div>
          <div id="trend-mysearch" class="usage-trend-shell"></div>
          <div id="heatmap-mysearch" class="usage-heatmap-shell"></div>
          <div id="breakdown-mysearch" class="usage-mix-shell"></div>
          <div id="failures-mysearch" class="overview-failures"></div>
          <div id="recent-usage-mysearch" class="recent-usage-shell"></div>
        </section>
        <section class="subcard api-shell quickstart-card hidden" id="quickstart-panel-install" role="tabpanel" aria-labelledby="quickstart-tab-install" aria-hidden="true" data-quickstart-panel="install">
          <div class="quickstart-card-head">
            <div class="quickstart-card-copy">
              <div class="service-brief-note">Install Path</div>
              <h3>安装路径</h3>
              <p class="desc">把接入配置和安装命令分开看。先确认 token 与 <span class="mono">.env</span>，再决定走本机安装还是远程 streamable-http。</p>
            </div>
            <span class="detail-pill">Shortest Path</span>
          </div>
          <div class="quickstart-install-layout">
            <div class="quickstart-install-strip">
              <div class="label">最短安装路径</div>
              <strong>${escapeHtml(installHint.title)}</strong>
              <span>${escapeHtml(installHint.detail)}</span>
              <div class="quickstart-install-meta">
                <div class="quickstart-install-meta-item">
                  <div class="label">默认形态</div>
                  <strong>stdio</strong>
                </div>
                <div class="quickstart-install-meta-item">
                  <div class="label">远程备选</div>
                  <strong>streamable-http</strong>
                </div>
              </div>
              <div class="quickstart-install-steps">
                <span class="quickstart-install-step ${tokenCount > 0 ? 'is-done' : 'is-active'}">1. ${tokenCount > 0 ? '已具备通用 token' : '创建通用 token'}</span>
                <span class="quickstart-install-step ${tokenCount > 0 ? 'is-active' : ''}">2. 复制 .env</span>
                <span class="quickstart-install-step">3. 执行 ./install.sh</span>
              </div>
              <div class="quickstart-install-actions">
                <button class="btn btn-soft btn-sm" type="button" onclick="copyEnvAndRevealInstall(this)">复制 .env 并定位命令</button>
              </div>
            </div>
            <div class="quickstart-command-col">
              <div class="quickstart-command-shell">
                <div class="code-toolbar">
                  <div class="endpoint">本地安装 / 远程启动命令，按仓库默认流程直接走。</div>
                  <button class="btn btn-sm" type="button" onclick="copyCode('mysearch-install-cmd', this)">复制命令</button>
                </div>
                <pre class="code-block mono" id="mysearch-install-cmd" tabindex="0"></pre>
              </div>
            </div>
          </div>
        </section>
        <section class="subcard detail-card detail-card-static hidden" id="quickstart-panel-tokens" role="tabpanel" aria-labelledby="quickstart-tab-tokens" aria-hidden="true" data-quickstart-panel="tokens">
          <div class="detail-card-static-head">
            <div>
              <h3>MySearch 通用 Token</h3>
              <p>这个 token 专门给上层 MCP / Skill 用。和 Tavily / Firecrawl / Exa 各自的服务 token 分开管理，但调用时会被三条 provider 路由一起接受。</p>
            </div>
            <span class="detail-pill">统一入口</span>
          </div>
          <div class="detail-body">
            <div class="form-row token-create-row">
              <input class="input-grow" type="text" id="token-name-mysearch" aria-label="MySearch Token 备注" placeholder="可选备注，例如 Codex / Claude Code / Team Demo">
              <button class="btn btn-primary" type="button" onclick="createToken('mysearch', this)">创建通用 Token</button>
            </div>
            <div class="detail-glance" id="token-glance-mysearch"></div>
            <div class="detail-caption key-caption-row">
              <span>表格只保留摘要。点击任一行，可在右侧查看掩码、调用统计和维护动作；完整值仅通过复制获取。</span>
              <div class="key-caption-actions">
                <button class="btn btn-soft btn-sm" type="button" onclick="exportFilteredTokens('mysearch')">导出 CSV</button>
              </div>
            </div>
            ${renderTableLegend('token')}
            <div class="table-tools">
              <div class="table-tools-row">
                <input class="input-grow" type="text" id="token-search-mysearch" aria-label="搜索 MySearch Token" placeholder="搜索 token / 名称 / 创建时间" oninput="setTokenSearch('mysearch', this.value)">
              </div>
              <div class="table-tools-row">
                <div class="mini-switch" role="group" aria-label="MySearch Token 排序">
                  <button class="mini-switch-btn is-active" type="button" data-token-sort="risk" data-service="mysearch" aria-pressed="true" onclick="setTokenSort('mysearch', 'risk')">失败优先</button>
                  <button class="mini-switch-btn" type="button" data-token-sort="rate" data-service="mysearch" aria-pressed="false" title="按本月成功率从低到高（无样本排后）" onclick="setTokenSort('mysearch', 'rate')">成功率低</button>
                  <button class="mini-switch-btn" type="button" data-token-sort="activity" data-service="mysearch" aria-pressed="false" onclick="setTokenSort('mysearch', 'activity')">按活跃度</button>
                  <button class="mini-switch-btn" type="button" data-token-sort="today" data-service="mysearch" aria-pressed="false" onclick="setTokenSort('mysearch', 'today')">按今日调用</button>
                  <button class="mini-switch-btn" type="button" data-token-sort="month" data-service="mysearch" aria-pressed="false" onclick="setTokenSort('mysearch', 'month')">按本月调用</button>
                  <button class="mini-switch-btn" type="button" data-token-sort="name" data-service="mysearch" aria-pressed="false" onclick="setTokenSort('mysearch', 'name')">按名称</button>
                </div>
              </div>
            </div>
            <div class="table-wrap">
              <table>
                <thead>
                  <tr>
                    <th scope="col">Token</th>
                    <th scope="col">名称</th>
                    <th scope="col">运行摘要</th>
                    <th scope="col">操作</th>
                  </tr>
                </thead>
                <tbody id="tokens-body-mysearch"></tbody>
              </table>
            </div>
          </div>
        </section>
      </div>
    </div>
  `;

  document.getElementById('mysearch-proxy-env').textContent = buildMySearchEnv(mysearch || {}, social || {});
  document.getElementById('mysearch-install-cmd').textContent = buildMySearchInstall();
  renderTokens('mysearch', tokens);
  renderPoolGlance('mysearch', mysearch || {});
  renderUsageTrend('mysearch', mysearch || {});
  renderUsageHeatmap('mysearch', mysearch || {});
  refreshMysearchMix();
  renderUsageFailures('failures-mysearch', mysearch?.failures, { consoleLinks: true });
  renderRecentUsage('mysearch', mysearch?.recent_usage);
  setQuickstartTab(activeQuickstartTab, false);
}

async function createMySearchBootstrapToken(button) {
  if (button?.disabled) return;
  try {
    await runWithBusyButton(button, {
      busyLabel: '创建中...',
      successLabel: '已创建',
      errorLabel: '创建失败',
      minBusyMs: 560,
    }, async () => {
      await api('POST', '/api/tokens', {
        service: 'mysearch',
        name: 'MySearch General Token',
      });
    });
  } catch (error) {
    showToast(`创建 MySearch Token 失败：${error.message}`, 'error');
    return;
  }
  await sleep(180);
  if (!await refreshAfterMutation('MySearch 通用 Token 已创建', { force: true, scope: getRefreshScopeForService('mysearch') })) return;
  showToast('已创建 MySearch 通用 token，下面的 .env 已自动更新。', 'success');
  const envBlock = document.getElementById('mysearch-proxy-env');
  if (envBlock) {
    setQuickstartTab('config', false);
    envBlock.scrollIntoView({ behavior: 'smooth', block: 'center' });
  }
}

function collectTavilySettingsForm() {
  const body = {
    mode: document.getElementById('settings-tavily-mode').value,
    upstream_base_url: document.getElementById('settings-tavily-upstream-base-url').value.trim(),
    upstream_search_path: document.getElementById('settings-tavily-upstream-search-path').value.trim(),
    upstream_extract_path: document.getElementById('settings-tavily-upstream-extract-path').value.trim(),
    upstream_admin_base_url: document.getElementById('settings-tavily-upstream-admin-base-url').value.trim(),
  };
  const upstreamApiKey = document.getElementById('settings-tavily-upstream-api-key').value.trim();
  const upstreamAdminHeaders = document.getElementById('settings-tavily-upstream-admin-headers').value.trim();
  const upstreamAdminCookie = document.getElementById('settings-tavily-upstream-admin-cookie').value.trim();
  if (upstreamApiKey) body.upstream_api_key = upstreamApiKey;
  if (upstreamAdminHeaders) body.upstream_admin_headers = upstreamAdminHeaders;
  if (upstreamAdminCookie) body.upstream_admin_cookie = upstreamAdminCookie;
  return body;
}

function collectSocialSettingsForm() {
  const body = {
    mode: document.getElementById('settings-social-mode').value,
    local_base_url: document.getElementById('settings-social-local-base-url').value.trim(),
    local_responses_path: document.getElementById('settings-social-local-responses-path').value.trim(),
    upstream_base_url: document.getElementById('settings-social-upstream-base-url').value.trim(),
    upstream_responses_path: document.getElementById('settings-social-upstream-responses-path').value.trim(),
    admin_base_url: document.getElementById('settings-social-admin-base-url').value.trim(),
    admin_username: document.getElementById('settings-social-admin-username').value.trim(),
    admin_verify_path: document.getElementById('settings-social-admin-verify-path').value.trim(),
    admin_config_path: document.getElementById('settings-social-admin-config-path').value.trim(),
    admin_tokens_path: document.getElementById('settings-social-admin-tokens-path').value.trim(),
    model: document.getElementById('settings-social-model').value.trim(),
    fallback_model: document.getElementById('settings-social-fallback-model').value.trim(),
    cache_ttl_seconds: document.getElementById('settings-social-cache-ttl-seconds').value.trim(),
    fallback_min_results: document.getElementById('settings-social-fallback-min-results').value.trim(),
  };

  const adminAppKey = document.getElementById('settings-social-admin-app-key').value.trim();
  const adminPassword = document.getElementById('settings-social-admin-password').value.trim();
  const localApiKey = document.getElementById('settings-social-local-api-key').value.trim();
  const upstreamApiKey = document.getElementById('settings-social-upstream-api-key').value.trim();
  const gatewayToken = document.getElementById('settings-social-gateway-token').value.trim();
  const clearLocalApiKey = document.getElementById('settings-social-clear-local-api-key').checked;
  const clearUpstreamApiKey = document.getElementById('settings-social-clear-upstream-api-key').checked;

  if (adminAppKey) body.admin_app_key = adminAppKey;
  if (adminPassword) body.admin_password = adminPassword;
  if (clearLocalApiKey) body.clear_local_api_key = true;
  else if (localApiKey) body.local_api_key = localApiKey;
  if (clearUpstreamApiKey) body.clear_upstream_api_key = true;
  else if (upstreamApiKey) body.upstream_api_key = upstreamApiKey;
  if (gatewayToken) body.gateway_token = gatewayToken;
  return body;
}

function renderSettingsProbeMessage(kind, payload = {}) {
  if (kind === 'tavily') {
    const mode = payload.effective_mode === 'upstream' ? '上游 Gateway' : 'API Key 池';
    const detail = payload.detail || payload.summary || '诊断已完成。';
    return `Tavily ${payload.ok ? '接线正常' : '接线失败'}：当前实际 ${mode}，${detail}`;
  }
  const detail = payload.detail || payload.token_source || '诊断已完成。';
  return `Social / X ${payload.ok ? '接线正常' : '接线失败'}：${detail}`;
}

function clearSettingsProbe(kind) {
  const shell = document.getElementById(`settings-${kind}-probe`);
  if (!shell) return;
  shell.innerHTML = '';
  shell.classList.add('hidden');
  shell.classList.remove('is-error');
}

function getSettingsProbeMeta(kind, payload = {}) {
  if (kind === 'tavily') {
    const mode = payload.effective_mode === 'upstream' ? '上游 Gateway' : 'API Key 池';
    const requestTarget = payload.request_target || payload.probe_url || '未配置';
    const authSource = payload.auth_source || (payload.effective_mode === 'upstream'
      ? '上游 API key / Gateway token'
      : `本地 API Key 池（活跃 ${fmtNum(payload.local_key_count || 0)}）`);
    const returnStatus = payload.status_label || (payload.status_code ? `HTTP ${payload.status_code}` : '未执行 live probe');
    const failureReason = payload.ok ? '无' : (payload.failure_reason || payload.error || payload.detail || '未通过诊断');
    let recommendation = payload.recommendation || '';
    if (!recommendation) {
      if (payload.ok) {
        recommendation = payload.effective_mode === 'upstream'
          ? '当前链路可用；如果想固定行为，可以保持 upstream，或者切回 auto 让控制台自动识别。'
          : '当前本地 API Key 池可用；如果想统一上游维护，可以继续配置 Tavily Gateway。';
      } else if ((payload.local_key_count || 0) <= 0 && payload.effective_mode !== 'upstream') {
        recommendation = '导入至少一个 Tavily API Key，或者改成上游 Gateway 并补上凭证。';
      } else if (payload.effective_mode === 'upstream') {
        recommendation = '检查上游 Base URL、Search Path 和上游 token 是否有效。';
      } else {
        recommendation = '检查本地 API Key 是否可用，必要时切到上游 Gateway 做统一接线。';
      }
    }
    return {
      tone: payload.ok ? 'ok' : 'error',
      title: `Tavily ${payload.ok ? '测试通过' : '测试失败'}`,
      eyebrow: 'Latest Probe',
      pills: [mode, tavilyModeSourceLabel(payload.mode_source || 'auto_pending')],
      items: [
        { label: '请求目标', value: requestTarget, mono: true },
        { label: '鉴权来源', value: authSource },
        { label: '返回状态', value: returnStatus },
        { label: '失败原因', value: failureReason },
        { label: '建议动作', value: recommendation, wide: true },
      ],
    };
  }

  const requestTarget = payload.request_target || `${payload.upstream_base_url || '未配置'}${payload.upstream_responses_path || '/responses'}`;
  const authSource = payload.auth_source || payload.token_source || '未解析到可用鉴权';
  const returnStatus = payload.status_label || (payload.mode === 'local'
    ? (payload.ok ? '本地模式可用' : '本地模式待配置')
    : (payload.admin_connected ? '后台已连通' : (payload.ok ? '已解析到可用凭证' : '诊断失败')));
  const failureReason = payload.ok ? '无' : (payload.failure_reason || payload.error || payload.detail || '未通过诊断');
  let recommendation = payload.recommendation || '';
  if (!recommendation) {
    if (payload.mode === 'local') {
      recommendation = payload.ok
        ? '当前仅使用本地 Social/X Key 池；上游 Admin 不参与请求。'
        : '补充本地 Social/X Key 和客户端访问 token。';
    } else if (payload.ok && payload.admin_connected) {
      recommendation = '当前后台自动继承正常，可以直接下发 MySearch 通用 token 给客户端。';
    } else if (payload.ok) {
      recommendation = '当前已能转发 Social / X 搜索；如果要更完整的 token 元数据，继续补 grok2api 后台。';
    } else {
      recommendation = '优先检查 grok2api /v1 地址与 g2a_ client key；只有 v2-compatible legacy 部署才检查后台 app key。';
    }
  }
  return {
    tone: payload.ok ? 'ok' : 'error',
    title: `Social / X ${payload.ok ? '测试通过' : '测试失败'}`,
    eyebrow: 'Latest Probe',
    pills: [socialModeLabel(payload.mode || 'local'), socialTokenSourceLabel(payload.token_source || '')],
    items: [
      { label: '请求目标', value: requestTarget, mono: true },
      { label: '鉴权来源', value: authSource },
      { label: '返回状态', value: returnStatus },
      { label: '失败原因', value: failureReason },
      { label: '建议动作', value: recommendation, wide: true },
    ],
  };
}

function renderSettingsProbe(kind, payload = {}) {
  const shell = document.getElementById(`settings-${kind}-probe`);
  if (!shell) return;
  const meta = getSettingsProbeMeta(kind, payload);
  shell.classList.remove('hidden');
  shell.classList.toggle('is-error', meta.tone === 'error');
  shell.innerHTML = `
    <div class="settings-probe-head">
      <div>
        <div class="settings-probe-eyebrow">${escapeHtml(meta.eyebrow)}</div>
        <strong>${escapeHtml(meta.title)}</strong>
      </div>
      <div class="settings-probe-pills">
        ${meta.pills.map((pill) => `<span class="settings-probe-pill">${escapeHtml(pill)}</span>`).join('')}
      </div>
    </div>
    <div class="settings-probe-grid">
      ${meta.items.map((item) => `
        <div class="settings-probe-card ${item.wide ? 'is-wide' : ''}">
          <div class="label">${escapeHtml(item.label)}</div>
          <div class="value ${item.mono ? 'mono is-address' : ''}">${escapeHtml(item.value)}</div>
        </div>
      `).join('')}
    </div>
  `;
}

async function testTavilySettings(button) {
  setStatus('settings-tavily-status', '');
  clearSettingsProbe('tavily');
  try {
    await runWithBusyButton(button, {
      busyLabel: '测试中...',
      successLabel: '测试通过',
      errorLabel: '测试失败',
      minBusyMs: 640,
    }, async () => {
      const payload = await api('POST', '/api/settings/test/tavily', collectTavilySettingsForm());
      renderSettingsProbe('tavily', payload);
      setStatus('settings-tavily-status', renderSettingsProbeMessage('tavily', payload), !payload.ok);
      showToast(payload.ok ? 'Tavily 测试通过' : 'Tavily 测试失败', payload.ok ? 'success' : 'warn');
    });
  } catch (error) {
    clearSettingsProbe('tavily');
    setStatus('settings-tavily-status', `Tavily 测试失败：${error.message}`, true);
  }
}

async function testSocialSettings(button) {
  setStatus('settings-social-status', '');
  clearSettingsProbe('social');
  try {
    await runWithBusyButton(button, {
      busyLabel: '测试中...',
      successLabel: '测试通过',
      errorLabel: '测试失败',
      minBusyMs: 640,
    }, async () => {
      const payload = await api('POST', '/api/settings/test/social', collectSocialSettingsForm());
      renderSettingsProbe('social', payload);
      setStatus('settings-social-status', renderSettingsProbeMessage('social', payload), !payload.ok);
      showToast(payload.ok ? 'Social / X 测试通过' : 'Social / X 测试失败', payload.ok ? 'success' : 'warn');
    });
  } catch (error) {
    clearSettingsProbe('social');
    setStatus('settings-social-status', `Social / X 测试失败：${error.message}`, true);
  }
}

async function refreshSocialModels(button) {
  if (button?.disabled) return;
  setStatus('settings-social-status', '');
  try {
    // 整轮"同步目录 + 逐个真实评测"最坏可达 780s，按钮忙碌态必须撑得住，
    // 否则用户会以为卡死并重复点击（后端有文件锁，重复调用返回 409）。
    await runWithBusyButton(button, {
      busyLabel: '评测中...',
      successLabel: '评测完成',
      errorLabel: '评测失败',
      minBusyMs: 640,
    }, async () => {
      const payload = await api('POST', '/api/settings/social/models/refresh');
      const probes = payload.probes || [];
      const capable = probes.filter((probe) => probe.search_capable).length;
      const reason = payload.reason || '';
      const summary = `已评测 ${probes.length} 个模型，${capable} 个可搜索；主模型 ${payload.primary || '未变'}`
        + (payload.changed ? '（已切换）' : '（保持）')
        + (reason === 'insufficient_search_evidence' ? '；样本不足，未更新主备' : '');
      setStatus('settings-social-status', summary, capable === 0);
      showToast(capable ? '模型评测完成' : '模型评测完成，但没有可用模型', capable ? 'success' : 'warn');
    });
  } catch (error) {
    setStatus('settings-social-status', `模型评测失败：${error.message}`, true);
    return;
  }
  await refreshAfterMutation('模型评测已完成', { force: true, scope: { core: false, mysearch: false, social: true, services: [] } });
}

function headers() {
  const base = {
    'Content-Type': 'application/json',
  };
  if (PWD) {
    base['X-Admin-Password'] = PWD;
  }
  return base;
}

async function api(method, path, body) {
  const options = { method, headers: headers(), credentials: 'same-origin' };
  if (body !== undefined) {
    options.body = JSON.stringify(body);
  }

  const response = await fetch(API + path, options);
  const text = await response.text();
  let payload = {};
  try {
    payload = text ? JSON.parse(text) : {};
  } catch {
    payload = text ? { detail: text } : {};
  }

  if (response.status === 401) {
    logout();
    throw new Error('Unauthorized');
  }

  if (!response.ok) {
    throw new Error(payload.detail || `HTTP ${response.status}`);
  }

  return payload;
}

function setStatus(id, message, isError = false) {
  const el = document.getElementById(id);
  if (!el) return;
  const role = isError ? 'alert' : 'status';
  const live = isError ? 'assertive' : 'polite';
  el.setAttribute('role', role);
  el.setAttribute('aria-live', live);
  if (!message) {
    el.textContent = '';
    el.classList.add('hidden');
    el.classList.remove('is-error');
    return;
  }
  el.textContent = message;
  el.classList.remove('hidden');
  el.classList.toggle('is-error', Boolean(isError));
}

function describeConfiguredSecret(masked, configured) {
  if (!configured) return '当前未配置。';
  return `当前已配置 ${masked || 'secret'}，留空表示保持不变。`;
}

function setTavilyMode(mode) {
  const nextMode = ['auto', 'pool', 'upstream'].includes(mode) ? mode : 'auto';
  const input = document.getElementById('settings-tavily-mode');
  if (input) {
    input.value = nextMode;
  }
  document.querySelectorAll('.mode-switch-btn[data-tavily-mode]').forEach((button) => {
    const active = button.dataset.tavilyMode === nextMode;
    button.classList.toggle('is-active', active);
    button.setAttribute('aria-checked', active ? 'true' : 'false');
    button.setAttribute('tabindex', active ? '0' : '-1');
  });
  const tavily = latestSettings?.tavily || {};
  const runtimeMode = nextMode === 'auto'
    ? (tavily.effective_mode || (tavily.upstream_api_key_configured ? 'upstream' : ((tavily.local_key_count || 0) > 0 ? 'pool' : 'auto')))
    : nextMode;
  const runtimeSource = nextMode === 'auto'
    ? (tavily.mode_source || (tavily.upstream_api_key_configured ? 'auto_upstream' : ((tavily.local_key_count || 0) > 0 ? 'auto_pool' : 'auto_pending')))
    : (nextMode === 'upstream' ? 'manual_upstream' : 'manual_pool');
  const hint = document.getElementById('settings-tavily-mode-hint');
  if (hint) {
    if (nextMode === 'upstream') {
      hint.textContent = '手动固定到上游 Gateway，请求不再消耗本地 API Key 池。';
    } else if (nextMode === 'pool') {
      hint.textContent = '手动固定到 API Key 池，请求会从导入的 Tavily keys 中轮询。';
    } else {
      hint.textContent = '自动模式会先检测上游凭证；如果你只是导入 Tavily key，就会默认回到 API Key 池。';
    }
  }
  const runtimeStrip = document.getElementById('settings-tavily-runtime-strip');
  if (runtimeStrip) {
    runtimeStrip.textContent = `当前实际：${tavilyModeLabel(runtimeMode)} · ${tavilyModeSourceLabel(runtimeSource)}`;
  }
  document.querySelectorAll('[data-tavily-upstream-field]').forEach((field) => {
    field.classList.toggle('is-muted', nextMode === 'pool');
    field.classList.toggle('is-emphasis', nextMode !== 'pool');
  });
}

function setSocialMode(mode) {
  const nextMode = ['local', 'upstream'].includes(mode) ? mode : 'local';
  const input = document.getElementById('settings-social-mode');
  if (input) input.value = nextMode;
  document.querySelectorAll('.mode-switch-btn[data-social-mode]').forEach((button) => {
    const active = button.dataset.socialMode === nextMode;
    button.classList.toggle('is-active', active);
    button.setAttribute('aria-checked', active ? 'true' : 'false');
    button.setAttribute('tabindex', active ? '0' : '-1');
  });
  document.querySelectorAll('[data-social-mode-field]').forEach((field) => {
    const modes = String(field.dataset.socialModeField || '').split(/\s+/).filter(Boolean);
    const visible = modes.includes(nextMode);
    field.classList.toggle('hidden', !visible);
    field.setAttribute('aria-hidden', visible ? 'false' : 'true');
  });
  const hint = document.getElementById('settings-social-mode-hint');
  if (hint) {
    hint.textContent = nextMode === 'local'
      ? '只使用本地 Social/X Key 池；上游 Admin 配置会保持保存，但不会被调用。'
      : '只使用上游连接凭证；本地 Social/X Key 池不会参与请求。';
  }
  const runtimeStrip = document.getElementById('settings-social-runtime-strip');
  if (runtimeStrip) {
    runtimeStrip.textContent = `当前选择：${socialModeLabel(nextMode)} · 保存后生效`;
  }
  const footerTitle = document.getElementById('settings-social-footer-title');
  const footerDetail = document.getElementById('settings-social-footer-detail');
  if (footerTitle) {
    footerTitle.textContent = nextMode === 'local'
      ? '本地模式只使用本地 Social/X Key 池。'
      : '上游模式只使用上游连接凭证。';
  }
  if (footerDetail) {
    footerDetail.textContent = nextMode === 'local'
      ? '上游 Admin 配置会保留，但不会被调用；保存后刷新本地池状态。'
      : '本地 Social/X Key 池不会参与请求；保存后刷新上游连接和管理统计。';
  }
}

function renderSocialKeySchedule(keys = [], mode = 'upstream', active = true) {
  const shellId = mode === 'local'
    ? 'settings-social-local-key-list'
    : 'settings-social-upstream-key-list';
  const shell = document.getElementById(shellId);
  if (!shell) return;
  shell.innerHTML = keys.map((key) => {
    const reason = String(key.disabled_reason || '').trim();
    const labels = {
      rate_limited: '限流冷却',
      quota_exhausted: '额度耗尽',
      auth_rejected: '凭证失效',
    };
    const status = key.schedulable
      ? (active ? '可调度' : '已保存，当前未启用')
      : (labels[reason] || '不可调度');
    const recovery = key.schedule_until ? `${formatTime(key.schedule_until)} 自动恢复` : '';
    const action = key.schedulable || !active
      ? ''
      : `<button class="btn btn-sm btn-soft" type="button" onclick="resumeSocialUpstreamKey('${escapeHtml(key.id)}', this)">立即恢复</button>`;
    return `
      <div class="settings-key-schedule-row">
        <div class="settings-key-schedule-copy">
          <div class="key-identity-line"><span class="key-id">#${fmtNum(key.index)}</span><code class="key-value mono">${escapeHtml(key.key_masked || '')}</code></div>
          <div class="key-status-head"><span class="tag ${key.schedulable ? (active ? 'tag-ok' : 'tag-neutral') : 'tag-off'}">${escapeHtml(status)}</span></div>
          ${recovery ? `<div class="key-row-meta">${escapeHtml(recovery)}</div>` : ''}
        </div>
        ${action}
      </div>
    `;
  }).join('');
}

function fillTavilySettingsForm(tavily) {
  setTavilyMode(tavily.mode || 'auto');
  document.getElementById('settings-tavily-upstream-base-url').value = tavily.upstream_base_url || '';
  document.getElementById('settings-tavily-upstream-search-path').value = tavily.upstream_search_path || '/search';
  document.getElementById('settings-tavily-upstream-extract-path').value = tavily.upstream_extract_path || '/extract';
  document.getElementById('settings-tavily-upstream-admin-base-url').value = tavily.upstream_admin_base_url || '';
  document.getElementById('settings-tavily-upstream-api-key').value = '';
  document.getElementById('settings-tavily-upstream-admin-headers').value = '';
  document.getElementById('settings-tavily-upstream-admin-cookie').value = '';
  document.getElementById('settings-tavily-upstream-api-key-hint').textContent =
    describeConfiguredSecret(tavily.upstream_api_key_masked, tavily.upstream_api_key_configured);
  document.getElementById('settings-tavily-upstream-admin-headers-hint').textContent =
    tavily.upstream_admin_headers_configured
      ? (tavily.upstream_admin_headers_summary || '当前已配置 admin headers，留空表示保持不变。')
      : '当前未配置 admin headers。';
  document.getElementById('settings-tavily-upstream-admin-cookie-hint').textContent =
    describeConfiguredSecret(tavily.upstream_admin_cookie_masked, tavily.upstream_admin_cookie_configured);
  document.getElementById('settings-tavily-meta').textContent = [
    `配置模式：${tavilyModeLabel(tavily.mode || 'auto')}`,
    `当前实际：${tavilyModeLabel(tavily.effective_mode || tavily.mode || 'auto')}`,
    `来源：${tavilyModeSourceLabel(tavily.mode_source || 'auto_pending')}`,
    tavily.upstream_base_url ? `Base URL：${tavily.upstream_base_url}` : '',
    tavily.upstream_api_key_configured ? '已配置上游凭证' : `本地活跃 Key ${fmtNum(tavily.local_key_count || 0)}`,
    tavily.upstream_admin_headers_configured || tavily.upstream_admin_cookie_configured ? '已配置上游 Admin 认证' : '当前只读 public summary',
  ].filter(Boolean).join(' · ');
}

function fillSocialSettingsForm(social) {
  setSocialMode(social.mode || 'local');
  document.getElementById('settings-social-local-base-url').value = social.local_base_url || 'https://api.x.ai/v1';
  document.getElementById('settings-social-local-responses-path').value = social.local_responses_path || '/responses';
  document.getElementById('settings-social-local-api-key').value = '';
  document.getElementById('settings-social-upstream-base-url').value = social.upstream_base_url || '';
  document.getElementById('settings-social-upstream-responses-path').value = social.upstream_responses_path || '/responses';
  document.getElementById('settings-social-admin-base-url').value = social.admin_base_url || '';
  document.getElementById('settings-social-admin-username').value = social.admin_username || '';
  document.getElementById('settings-social-admin-verify-path').value = social.admin_verify_path || '/v1/admin/verify';
  document.getElementById('settings-social-admin-config-path').value = social.admin_config_path || '/admin/api/config';
  document.getElementById('settings-social-admin-tokens-path').value = social.admin_tokens_path || '/admin/api/tokens';
  document.getElementById('settings-social-model').value = social.model || 'grok-4.20-0309';
  document.getElementById('settings-social-fallback-model').value = social.fallback_model || 'grok-4.3';
  document.getElementById('settings-social-cache-ttl-seconds').value = String(social.cache_ttl_seconds || 60);
  document.getElementById('settings-social-fallback-min-results').value = String(social.fallback_min_results || 3);

  document.getElementById('settings-social-admin-app-key').value = '';
  document.getElementById('settings-social-admin-password').value = '';
  document.getElementById('settings-social-upstream-api-key').value = '';
  document.getElementById('settings-social-clear-local-api-key').checked = false;
  document.getElementById('settings-social-clear-upstream-api-key').checked = false;
  document.getElementById('settings-social-gateway-token').value = '';
  renderSocialSettingsMeta(social);
}

function renderSocialSettingsMeta(social) {
  document.getElementById('settings-social-admin-app-key-hint').textContent =
    describeConfiguredSecret(social.admin_app_key_masked, social.admin_app_key_configured);
  document.getElementById('settings-social-admin-password-hint').textContent =
    describeConfiguredSecret(social.admin_password_masked, social.admin_password_configured);
  const socialLocalKeys = Array.isArray(social.local_keys) ? social.local_keys : [];
  const socialUpstreamKeys = Array.isArray(social.upstream_keys) ? social.upstream_keys : [];
  document.getElementById('settings-social-local-api-key-hint').textContent = social.local_api_key_configured
    ? `${describeConfiguredSecret(social.local_api_key_masked, true)} 已配置 ${fmtNum(socialLocalKeys.length)} 个本地 key。`
    : '支持逗号分隔多个本地 Social/X key；429 临时冷却，额度耗尽或失效后手工恢复。';
  const socialAvailableKeys = socialUpstreamKeys.filter((key) => key.schedulable).length;
  const socialUnavailableReasons = [...new Set(
    socialUpstreamKeys.map((key) => key.disabled_reason).filter(Boolean),
  )];
  renderSocialKeySchedule(socialLocalKeys, 'local', social.active_key_scope === 'local');
  renderSocialKeySchedule(socialUpstreamKeys, 'upstream', social.active_key_scope === 'upstream');
  document.getElementById('settings-social-upstream-api-key-hint').textContent = social.upstream_api_key_configured
    ? `${describeConfiguredSecret(social.upstream_api_key_masked, true)} 已配置 ${fmtNum(socialUpstreamKeys.length)} 个，当前可调度 ${fmtNum(socialAvailableKeys)} 个${socialUnavailableReasons.length ? `；隔离原因：${socialUnavailableReasons.join('、')}` : ''}。保存新 key 池会替换现有值并恢复调度。`
    : '上游模式可配置多个 client key；当前模式不是上游时，这些凭证不会参与请求。';
  document.getElementById('settings-social-gateway-token-hint').textContent =
    describeConfiguredSecret(social.gateway_token_masked, social.gateway_token_configured);

  const bits = [
    `当前模式：${socialModeLabel(social.mode || 'local')}`,
    social.model ? `主模型：${social.model}` : '',
    social.fallback_model ? `Fallback：${social.fallback_model} (< ${social.fallback_min_results || 3})` : '',
    social.token_source ? `Token 来源：${social.token_source}` : '',
    social.admin_connected ? `后台连通正常（${socialAdminVersionLabel(social.admin_api_version)}）` : '',
    social.admin_auth_mode === 'v3_credentials' ? `管理员：${social.admin_username || '未命名'}` : '',
  ].filter(Boolean);
  if (social.error) {
    bits.push(`最近错误：${social.error}`);
  }
  document.getElementById('settings-social-meta').textContent = bits.join(' · ');
}

function fillSettingsForm(settings) {
  fillTavilySettingsForm(settings.tavily || {});
  fillSocialSettingsForm(settings.social || {});
  renderSettingsSummaries(settings);
}

async function loadSettings() {
  const generation = ++settingsLoadGeneration;
  const shell = document.getElementById('settings-modal');
  const retryButton = document.getElementById('settings-load-retry');
  const fields = shell.querySelectorAll('fieldset');
  fields.forEach((fieldset) => { fieldset.disabled = true; });
  shell.setAttribute('aria-busy', 'true');
  retryButton.classList.add('hidden');
  setStatus('settings-load-status', '正在读取当前设置...');
  try {
    const payload = await api('GET', '/api/settings');
    if (generation !== settingsLoadGeneration) return;
    latestSettings = payload || {};
    fillSettingsForm(latestSettings);
    setStatus('settings-password-status', '');
    setStatus('settings-tavily-status', '');
    setStatus('settings-social-status', '');
    clearSettingsProbe('tavily');
    clearSettingsProbe('social');
    fields.forEach((fieldset) => { fieldset.disabled = false; });
    setStatus('settings-load-status', '');
  } catch (error) {
    if (generation !== settingsLoadGeneration || error.message === 'Unauthorized') return;
    setStatus('settings-load-status', `读取设置失败：${error.message}。重试后才能编辑。`, true);
    retryButton.classList.remove('hidden');
  } finally {
    if (generation === settingsLoadGeneration) shell.setAttribute('aria-busy', 'false');
  }
}

async function openSettingsModal(tabName) {
  rememberOverlayFocus('settings-modal');
  document.getElementById('settings-modal').classList.remove('hidden');
  const allowedTabs = ['console', 'tavily', 'social'];
  const fallbackTab = document.querySelector('.settings-tab.is-active')?.dataset.settingsTab || 'console';
  setActiveSettingsTab(allowedTabs.includes(tabName) ? tabName : fallbackTab);
  syncOverlayState();
  focusOverlay('settings-modal');
  await loadSettings();
  loadSystemInfo();
}

function closeSettingsModal() {
  settingsLoadGeneration += 1;
  document.getElementById('settings-modal').classList.add('hidden');
  syncOverlayState();
  restoreOverlayFocus('settings-modal');
}

function logoutFromSettings() {
  closeSettingsModal();
  logout();
}

function renderServiceShells() {
  const servicesRoot = document.getElementById('services-root');
  if (!servicesRoot) return;
  const overviewHtml = `
    <section class="service-panel card" data-service="overview">
      <div class="service-head">
        <div class="service-head-copy">
          <span class="service-chip" data-service="overview">Overview</span>
          <h2>系统总览</h2>
          <p>跨工作台汇总：先看需要处理的提醒，再看各工作台状态、全站用量趋势与 MySearch 接入；点击任一工作台卡片进入它的 Token 与 API Key 管理。</p>
          <div class="service-head-route">
            <span class="service-head-route-label">Route</span>
            <span class="mono">统一入口: MCP /mcp · /api/search · /exa/search · /firecrawl/* · /social/search</span>
          </div>
        </div>
        <div class="service-tools">
          <div class="service-tool-kicker">Live Status</div>
          <div id="overview-live-meta" class="service-sync-meta" aria-live="polite">等待同步状态...</div>
          <div class="service-tool-actions">
            <button class="btn btn-soft" id="overview-refresh-btn" type="button" onclick="refreshOverview(this)">刷新总览</button>
            ${autoRefreshButtonHtml()}
          </div>
        </div>
      </div>
      <div class="service-body">
        <nav class="mini-switch overview-quick-nav" aria-label="总览快速跳转">
          <button type="button" class="mini-switch-btn" onclick="scrollToOverviewSection('overview-grid')">工作台</button>
          <button type="button" class="mini-switch-btn" onclick="scrollToOverviewSection('trend-overview')">用量趋势</button>
          <button type="button" class="mini-switch-btn" onclick="scrollToOverviewSection('heatmap-overview')">活跃度</button>
          <button type="button" class="mini-switch-btn" onclick="scrollToOverviewSection('breakdown-overview')">调用构成</button>
          <button type="button" class="mini-switch-btn" onclick="scrollToOverviewSection('recent-usage-overview')">最近调用</button>
          <button type="button" class="mini-switch-btn" onclick="scrollToOverviewSection('overview-access')">MySearch 接入</button>
        </nav>
        <div class="overview-alerts" id="overview-alerts"></div>
        <div class="overview-failures" id="overview-failures"></div>
        <div class="overview-grid" id="overview-grid"></div>
        <div id="trend-overview" class="usage-trend-shell"></div>
        <div id="heatmap-overview" class="usage-heatmap-shell"></div>
        <div id="breakdown-overview" class="usage-mix-shell"></div>
        <div id="recent-usage-overview" class="recent-usage-shell"></div>
        <div id="overview-access"></div>
      </div>
    </section>
  `;
  const providerHtml = Object.keys(SERVICE_META).map((service) => {
    const meta = SERVICE_META[service];
    return `
      <section class="service-panel card" data-service="${service}">
        <div class="service-head">
          <div class="service-head-copy">
            <span class="service-chip" data-service="${service}">${meta.label}</span>
            <h2>${meta.label} 工作台</h2>
            <p>${meta.panelIntro} 账号前缀 ${meta.emailPrefix}，代理 Token 前缀 ${meta.tokenPrefix}。${meta.quotaSource}。</p>
            <div class="service-head-route">
              <span class="service-head-route-label">Route</span>
              <span class="mono">${meta.routeHint}</span>
            </div>
          </div>
            <div class="service-tools">
              <div class="service-tool-kicker">Live Status</div>
              <div id="sync-meta-${service}" class="service-sync-meta" aria-live="polite">等待同步状态...</div>
              <div class="service-tool-actions">
                <button class="btn btn-soft${meta.syncSupported === false ? ' hidden' : ''}" id="sync-btn-${service}" onclick="syncUsage('${service}', true, this)">${meta.syncButton}</button>
                ${autoRefreshButtonHtml()}
              </div>
            </div>
        </div>
        <div class="workspace-tabs" role="tablist" aria-label="${meta.label} 工作台分区">
          <button type="button" class="workspace-tab is-active" id="workspace-${service}-tab-overview" role="tab" aria-selected="true" aria-controls="workspace-${service}-overview" tabindex="0" data-workspace-tab="overview" onclick="setWorkspaceTab('${service}', 'overview')">概览</button>
          <button type="button" class="workspace-tab" id="workspace-${service}-tab-tokens" role="tab" aria-selected="false" aria-controls="workspace-${service}-tokens" tabindex="-1" data-workspace-tab="tokens" onclick="setWorkspaceTab('${service}', 'tokens')">Token</button>
          <button type="button" class="workspace-tab" id="workspace-${service}-tab-keys" role="tab" aria-selected="false" aria-controls="workspace-${service}-keys" tabindex="-1" data-workspace-tab="keys" onclick="setWorkspaceTab('${service}', 'keys')">API Key</button>
        </div>
        <div class="service-body">
          <section class="workspace-tab-panel is-active" id="workspace-${service}-overview" role="tabpanel" aria-labelledby="workspace-${service}-tab-overview" aria-hidden="false" data-workspace-panel="overview">
            <div class="stats-grid" id="overview-${service}"></div>
            <div id="trend-${service}" class="usage-trend-shell"></div>
            <div id="heatmap-${service}" class="usage-heatmap-shell"></div>
            <div id="failures-${service}" class="overview-failures"></div>
            <div id="recent-usage-${service}" class="recent-usage-shell"></div>

            <div class="section-grid service-intake-grid">
              <div class="subcard api-shell">
              <h3>调用方式</h3>
              <p class="desc">${meta.routeHint}</p>
              <div class="inline-meta">
                <span class="inline-meta-base-url">Base URL: <b class="mono" id="base-url-${service}"></b></span>
                <span>代理 Token 前缀: <b class="mono">${meta.tokenPrefix}</b></span>
              </div>
              <details class="api-example">
                <summary>
                  <span class="api-example-title">curl 示例</span>
                  <span class="api-example-hint">点击展开 / 收起</span>
                </summary>
                <div class="code-toolbar">
                  <div class="endpoint">${meta.quotaSource}</div>
                  <button class="btn btn-sm" type="button" onclick="copyCode('curl-example-${service}', this)">复制示例</button>
                </div>
                <pre class="code-block mono" id="curl-example-${service}" tabindex="0"></pre>
              </details>
            </div>

              <div class="subcard service-brief">
              <div class="service-brief-head">
                <h3>接线摘要</h3>
                <span class="service-brief-note">摘要优先</span>
              </div>
              <p class="desc">先在这里看当前 provider 的可用状态，再决定是否下钻到 Token、Key 和批量导入细节。</p>
              <div class="brief-list">
                <div class="brief-item">
                  <span>代理 Token 前缀</span>
                  <strong class="mono">${meta.tokenPrefix}</strong>
                </div>
                <div class="brief-item">
                  <span>账号前缀</span>
                  <strong class="mono">${meta.emailPrefix}</strong>
                </div>
                <div class="brief-item">
                  <span>额度来源</span>
                  <strong>${meta.quotaSource}</strong>
                </div>
                <div class="brief-item">
                  <span>控制面行为</span>
                  <strong>${meta.switcherFoot}</strong>
                </div>
              </div>
              </div>
            </div>
          </section>

          <section class="subcard detail-card detail-card-static workspace-tab-panel hidden" id="workspace-${service}-tokens" role="tabpanel" aria-labelledby="workspace-${service}-tab-tokens" aria-hidden="true" data-workspace-panel="tokens">
              <div class="detail-card-static-head">
                <div>
                  <h3>Token 池</h3>
                  <p>${meta.tokenPoolDesc}</p>
                </div>
                <span class="detail-pill">创建与分发</span>
              </div>
	              <div class="detail-body">
	                <div class="form-row">
		                  <input class="input-grow" type="text" id="token-name-${service}" aria-label="${meta.label} Token 备注" placeholder="Token 备注（可选）">
                  <button class="btn btn-primary" type="button" onclick="createToken('${service}', this)">创建 ${meta.label} Token</button>
	                </div>
                  <div class="detail-glance" id="token-glance-${service}"></div>
                <div class="table-tools">
                  <input
                      class="input-grow"
                      type="text"
                      id="token-search-${service}"
                      aria-label="搜索 ${meta.label} Token"
                      placeholder="搜索备注 / token / ID"
                      oninput="setTokenSearch('${service}', this.value)"
                    >
                    <div class="mini-switch" role="group" aria-label="${meta.label} Token 排序">
                      <button type="button" class="mini-switch-btn is-active" data-service="${service}" data-token-sort="risk" aria-pressed="true" onclick="setTokenSort('${service}', 'risk')">失败优先</button>
                      <button type="button" class="mini-switch-btn" data-service="${service}" data-token-sort="rate" aria-pressed="false" title="按本月成功率从低到高（无样本排后）" onclick="setTokenSort('${service}', 'rate')">成功率低</button>
                      <button type="button" class="mini-switch-btn" data-service="${service}" data-token-sort="activity" aria-pressed="false" onclick="setTokenSort('${service}', 'activity')">活跃度</button>
                      <button type="button" class="mini-switch-btn" data-service="${service}" data-token-sort="today" aria-pressed="false" onclick="setTokenSort('${service}', 'today')">今日调用</button>
                      <button type="button" class="mini-switch-btn" data-service="${service}" data-token-sort="month" aria-pressed="false" onclick="setTokenSort('${service}', 'month')">本月调用</button>
                      <button type="button" class="mini-switch-btn" data-service="${service}" data-token-sort="name" aria-pressed="false" onclick="setTokenSort('${service}', 'name')">名称</button>
                    </div>
                  </div>
                  <div class="detail-caption key-caption-row">
                    <span>表格只保留摘要。点击任一行，在右侧抽屉查看完整 token、配额策略和使用统计。</span>
                    <div class="key-caption-actions">
                      <button class="btn btn-soft btn-sm" type="button" onclick="exportFilteredTokens('${service}')">导出 CSV</button>
                    </div>
                  </div>
                  ${renderTableLegend('token')}
	                <div class="table-wrap">
	                  <table>
	                    <thead>
	                      <tr>
	                        <th scope="col">Token</th>
	                        <th scope="col">备注</th>
	                        <th scope="col">运行摘要</th>
	                        <th scope="col">操作</th>
	                      </tr>
	                    </thead>
	                    <tbody id="tokens-body-${service}"></tbody>
	                  </table>
                </div>
              </div>
          </section>

          <section class="subcard detail-card detail-card-static workspace-tab-panel hidden" id="workspace-${service}-keys" role="tabpanel" aria-labelledby="workspace-${service}-tab-keys" aria-hidden="true" data-workspace-panel="keys">
              <div class="detail-card-static-head">
                <div>
                  <h3>API Key 池</h3>
                  <p>${meta.keyPoolDesc}</p>
                </div>
                <span class="detail-pill">导入与维护</span>
              </div>
	              <div class="detail-body">
	                <div class="form-row">
		                  <input class="input-grow mono" type="text" id="single-key-${service}" aria-label="${meta.label} API Key" placeholder="${meta.keyPlaceholder}">
		                  <button class="btn btn-primary" type="button" onclick="addSingleKey('${service}', this)">添加 ${meta.label} Key</button>
		                  <button class="btn btn-soft" type="button" aria-expanded="false" aria-controls="import-wrap-${service}" onclick="toggleImport('${service}', this)">批量导入</button>
		                </div>
		                  <div id="import-wrap-${service}" class="toggle-area hidden">
		                    <textarea id="import-text-${service}" aria-label="批量导入 ${meta.label} API Key" placeholder="${meta.importPlaceholder}"></textarea>
		                    <div class="form-row form-row-end">
		                      <button class="btn btn-primary" type="button" onclick="importKeys('${service}', this)">导入到 ${meta.label} 池</button>
	                    </div>
	                  </div>
                  <div class="detail-glance" id="key-glance-${service}"></div>
                  <div class="table-tools table-tools-stack">
                    <input
                      class="input-grow"
                      type="text"
                      id="key-search-${service}"
                      aria-label="搜索 ${meta.label} API Key"
                      placeholder="搜索邮箱 / key / ID"
                      oninput="setKeySearch('${service}', this.value)"
                    >
                    <div class="table-tools-row">
                      <div class="mini-switch" role="group" aria-label="${meta.label} API Key 筛选">
                        <button type="button" class="mini-switch-btn is-active" data-service="${service}" data-key-filter="all" aria-pressed="true" onclick="setKeyFilter('${service}', 'all')">全部</button>
                        <button type="button" class="mini-switch-btn" data-service="${service}" data-key-filter="issue" aria-pressed="false" onclick="setKeyFilter('${service}', 'issue')">待处理</button>
                        <button type="button" class="mini-switch-btn" data-service="${service}" data-key-filter="active" aria-pressed="false" onclick="setKeyFilter('${service}', 'active')">可调度</button>
                        <button type="button" class="mini-switch-btn" data-service="${service}" data-key-filter="disabled" aria-pressed="false" onclick="setKeyFilter('${service}', 'disabled')">禁用</button>
                        <button type="button" class="mini-switch-btn" data-service="${service}" data-key-filter="error" aria-pressed="false" onclick="setKeyFilter('${service}', 'error')">异常</button>
                        <button type="button" class="mini-switch-btn" data-service="${service}" data-key-filter="low" aria-pressed="false" title="剩余额度 ≤ 100" onclick="setKeyFilter('${service}', 'low')">低额度</button>
                      </div>
                      <div class="mini-switch" role="group" aria-label="${meta.label} API Key 排序">
                        <button type="button" class="mini-switch-btn is-active" data-service="${service}" data-key-sort="risk" aria-pressed="true" onclick="setKeySort('${service}', 'risk')">异常优先</button>
                        <button type="button" class="mini-switch-btn" data-service="${service}" data-key-sort="rate" aria-pressed="false" title="按累计成功率从低到高（无样本排后）" onclick="setKeySort('${service}', 'rate')">成功率低</button>
                        <button type="button" class="mini-switch-btn" data-service="${service}" data-key-sort="recent" aria-pressed="false" onclick="setKeySort('${service}', 'recent')">最近使用</button>
                        <button type="button" class="mini-switch-btn" data-service="${service}" data-key-sort="usage" aria-pressed="false" onclick="setKeySort('${service}', 'usage')">成功调用</button>
                        <button type="button" class="mini-switch-btn" data-service="${service}" data-key-sort="quota" aria-pressed="false" onclick="setKeySort('${service}', 'quota')">低额度优先</button>
                      </div>
                    </div>
                  </div>
                  <div class="detail-caption key-caption-row">
                    <span>可调度不代表实时健康，余额以最近同步为准。点击 Key 查看完整邮箱、错误原因与维护记录。</span>
                    <div class="key-caption-actions">
                      <button class="btn btn-soft btn-sm" type="button" onclick="exportFilteredKeys('${service}')">导出 CSV</button>
                      <button class="btn btn-soft btn-sm" type="button" id="key-select-filtered-${service}" onclick="toggleFilteredKeysSelection('${service}')">全选筛选结果</button>
                    </div>
                  </div>
                  ${renderTableLegend('key')}
                  <div id="key-bulk-bar-${service}" class="key-bulk-bar hidden" role="group" aria-label="${meta.label} 批量操作">
                    <span class="key-bulk-count" id="key-bulk-count-${service}">已选 0 个 Key</span>
                    <div class="key-bulk-actions">
                      <button class="btn btn-soft btn-sm" type="button" id="key-bulk-page-${service}" onclick="toggleVisibleKeysSelection('${service}')">全选本页</button>
                      <button class="btn btn-soft btn-sm" type="button" onclick="bulkKeyAction('${service}', 'enable', this)">启用</button>
                      <button class="btn btn-soft btn-sm" type="button" onclick="bulkKeyAction('${service}', 'disable', this)">禁用</button>
                      <button class="btn btn-danger btn-sm" type="button" onclick="bulkKeyAction('${service}', 'delete', this)">删除</button>
                      <button class="btn btn-soft btn-sm" type="button" onclick="clearKeySelection('${service}')">清除选择</button>
                    </div>
                  </div>
	                <div class="table-wrap keys-table-wrap">
	                  <table class="keys-table">
                      <colgroup>
                        <col class="key-col-identity"><col class="key-col-status"><col class="key-col-quota"><col class="key-col-usage"><col class="key-col-actions">
                      </colgroup>
	                    <thead>
	                      <tr>
	                        <th scope="col"><label class="key-select-all-label"><input type="checkbox" id="key-select-all-${service}" aria-label="选择当前页全部 ${meta.label} Key" onchange="setVisibleKeysSelected('${service}', this.checked)"><span>Key / 账号</span></label></th>
	                        <th scope="col">调度状态</th>
                        <th scope="col" class="key-quota-cell">剩余额度</th>
	                        <th scope="col">调用统计</th>
	                        <th scope="col">操作</th>
	                      </tr>
	                    </thead>
                    <tbody id="keys-body-${service}"></tbody>
                  </table>
                </div>
                <div class="table-pagination" id="key-pagination-${service}" aria-live="polite"></div>
              </div>
          </section>
        </div>
      </section>
    `;
  }).join('');

  const socialHtml = `
    <section class="service-panel card" data-service="social">
      <div class="service-head">
        <div class="service-head-copy">
          <span class="service-chip" data-service="social">Social / X</span>
          <h2>Social / X 工作台</h2>
          <p>这里收口的是 X / Social 搜索路由，不再把底层实现名字放成主标题。你看到的是 MySearch 的 Social 工作台，底层可以复用 grok2api 后台，也可以兼容别的 xAI-compatible 上游。</p>
          <div class="service-head-route">
            <span class="service-head-route-label">Route</span>
            <span class="mono">代理端点: POST /social/search</span>
          </div>
        </div>
        <div class="service-tools">
          <div class="service-tool-kicker">Live Status</div>
          <div id="sync-meta-social" class="service-sync-meta" aria-live="polite">等待 Social 状态...</div>
          <div class="service-sync-meta">用于查看 token 池、剩余额度、调用次数和客户端接线方式。</div>
          <div class="service-tool-actions">${autoRefreshButtonHtml()}</div>
        </div>
      </div>
      <div class="workspace-tabs" role="tablist" aria-label="Social / X 工作台分区">
        <button type="button" class="workspace-tab is-active" id="workspace-social-tab-overview" role="tab" aria-selected="true" aria-controls="workspace-social-overview" tabindex="0" data-workspace-tab="overview" onclick="setWorkspaceTab('social', 'overview')">状态</button>
        <button type="button" class="workspace-tab" id="workspace-social-tab-integration" role="tab" aria-selected="false" aria-controls="workspace-social-integration" tabindex="-1" data-workspace-tab="integration" onclick="setWorkspaceTab('social', 'integration')">接线</button>
      </div>
      <div class="service-body">
        <section class="workspace-tab-panel is-active" id="workspace-social-overview" role="tabpanel" aria-labelledby="workspace-social-tab-overview" aria-hidden="false" data-workspace-panel="overview">
          <div class="stats-grid" id="overview-social"></div>
          <div class="subcard social-board" id="social-board"></div>
          <div id="trend-social" class="usage-trend-shell"></div>
          <div id="heatmap-social" class="usage-heatmap-shell"></div>
          <div id="failures-social" class="overview-failures"></div>
          <div id="recent-usage-social" class="recent-usage-shell"></div>
        </section>
        <section class="workspace-tab-panel hidden" id="workspace-social-integration" role="tabpanel" aria-labelledby="workspace-social-tab-integration" aria-hidden="true" data-workspace-panel="integration">
          <div class="subcard api-shell" id="social-integration"></div>
        </section>
      </div>
    </section>
  `;

  servicesRoot.innerHTML = overviewHtml + providerHtml + socialHtml;
  renderSocialBoard({});
  renderSocialIntegration({});
  renderSocialWorkspace({});
  renderServiceSwitcher({}, {});
  applyActiveService();
}

function setWorkspaceTab(service, tabName) {
  const panel = document.querySelector(`.service-panel[data-service="${service}"]`);
  if (!panel) return;
  const target = panel.querySelector(`.workspace-tab-panel[data-workspace-panel="${tabName}"]`);
  if (!target) return;

  panel.querySelectorAll('.workspace-tab').forEach((button) => {
    const isActive = button.dataset.workspaceTab === tabName;
    button.classList.toggle('is-active', isActive);
    button.setAttribute('aria-selected', isActive ? 'true' : 'false');
    button.setAttribute('tabindex', isActive ? '0' : '-1');
  });
  panel.querySelectorAll('.workspace-tab-panel').forEach((item) => {
    const isActive = item.dataset.workspacePanel === tabName;
    item.classList.toggle('hidden', !isActive);
    item.classList.toggle('is-active', isActive);
    item.setAttribute('aria-hidden', isActive ? 'false' : 'true');
  });
  if (service === activeService) syncWorkspaceHash(service);
}

function renderServiceSwitcher(services, social) {
  const root = document.getElementById('service-switcher');
  if (!root) return;
  const html = Object.entries(WORKSPACE_META).map(([service, meta]) => {
    const isSocial = service === 'social';
    const isOverview = service === 'overview';
    const snapshot = getWorkspaceSnapshot(service, services, social);
    const signal = workspaceSignal(service, services, social);
    const metricOneLabel = snapshot.primaryMetricLabel || (isSocial ? '可用 Token' : '活跃 Key');
    const metricTwoLabel = isSocial || isOverview ? '今日调用' : 'Token';
    const metricTwoValue = isSocial || isOverview ? fmtNum(snapshot.todayCount) : fmtNum(snapshot.tokensCount);
    const footnote = snapshot.remaining !== null && snapshot.remaining !== undefined
      ? `${snapshot.remainingLabel} ${fmtNum(snapshot.remaining)}`
      : (meta.switcherFoot || (isSocial ? '统一 Social 路由' : '独立 Provider 池'));

    return `
      <button
        type="button"
        class="service-toggle ${activeService === service ? 'is-active' : ''}"
        data-service="${service}"
        aria-pressed="${activeService === service ? 'true' : 'false'}"
        aria-current="${activeService === service ? 'page' : 'false'}"
        onclick="setActiveService('${service}')"
      >
        <div class="service-toggle-top">
          <div class="service-toggle-title">
            <span class="service-toggle-mark" data-service="${service}" aria-hidden="true">${isSocial ? 'X' : meta.label.slice(0, 1)}</span>
            <div>
              <strong>${meta.label}</strong>
              <span>${escapeHtml(footnote)}</span>
            </div>
          </div>
          <div class="service-toggle-status is-${signal.tone}">
            <span class="service-toggle-signal"></span>
            <span>${signal.label}</span>
          </div>
        </div>
        <div class="service-toggle-meta">
          <span>${escapeHtml(metricOneLabel)} <strong>${fmtNum(snapshot.primaryMetricValue ?? snapshot.keysActive)}</strong></span>
          <span>${escapeHtml(metricTwoLabel)} <strong>${metricTwoValue}</strong></span>
        </div>
      </button>
    `;
  }).join('');

  root.innerHTML = html;
}

function applyActiveService() {
  if (!WORKSPACE_META[activeService]) {
    activeService = 'tavily';
  }

  for (const service of Object.keys(WORKSPACE_META)) {
    const panel = document.querySelector(`.service-panel[data-service="${service}"]`);
    if (!panel) continue;
    panel.classList.toggle('is-inactive', service !== activeService);
  }

  document.querySelectorAll('.service-toggle').forEach((item) => {
    const isActive = item.dataset.service === activeService;
    item.classList.toggle('is-active', isActive);
    item.setAttribute('aria-pressed', isActive ? 'true' : 'false');
    item.setAttribute('aria-current', isActive ? 'page' : 'false');
    const status = item.querySelector('.service-toggle-status');
    if (status) {
      const label = status.querySelector('span:last-child');
      if (label) {
        const signal = workspaceSignal(item.dataset.service, latestServices, latestSocial);
        label.textContent = signal.label;
      }
    }
  });

  const switcherNote = document.getElementById('switcher-note');
  if (switcherNote) {
    switcherNote.textContent = `当前工作台：${WORKSPACE_META[activeService].label}`;
  }

  const activeToggle = document.querySelector(`.service-toggle[data-service="${activeService}"]`);
  if (activeToggle && window.innerWidth <= 1024) {
    const navigator = activeToggle.closest('.service-switcher');
    if (navigator) {
      const left = activeToggle.offsetLeft - ((navigator.clientWidth - activeToggle.offsetWidth) / 2);
      navigator.scrollTo({ left: Math.max(0, left), behavior: 'auto' });
    }
  }
}

function animateWorkspacePanel(service) {
  const main = document.querySelector('.services-root');
  const panel = document.querySelector(`.service-panel[data-service="${service}"]`);
  if (main) {
    main.classList.remove('is-switching');
    void main.offsetWidth;
    main.classList.add('is-switching');
    setTimeout(() => {
      main.classList.remove('is-switching');
    }, 320);
  }
  if (panel) {
    panel.classList.remove('is-activating');
    void panel.offsetWidth;
    panel.classList.add('is-activating');
    setTimeout(() => {
      panel.classList.remove('is-activating');
    }, 320);
  }
}

function setActiveService(service, options = {}) {
  if (!WORKSPACE_META[service]) return;
  activeService = service;
  localStorage.setItem(ACTIVE_SERVICE_KEY, service);
  if (service === 'overview') renderSystemOverview(latestServices, latestSocial, latestMySearch);
  applyActiveService();
  animateWorkspacePanel(service);
  renderHeroFocus(latestServices, latestSocial);
  renderGlobalSummary(latestServices, latestSocial);
  renderSettingsSummaries();
  if (!options.fromHash) syncWorkspaceHash(service, { push: true });
  const panel = document.querySelector(`.service-panel[data-service="${service}"]`);
  if (panel) {
    const behavior = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches ? 'auto' : 'smooth';
    panel.scrollIntoView({ behavior, block: 'start' });
  }
}

function getWorkspaceSparkline(service, services, social) {
  const payload = service === 'social' ? social : (services || {})[service];
  const trend = Array.isArray(payload?.trend) ? payload.trend : [];
  if (!trend.length) return null;
  const days = trend.slice(-14).map((item) => {
    const success = Math.max(0, Number(item?.success) || 0);
    const failed = Math.max(0, Number(item?.failed) || 0);
    return { date: String(item?.date || ''), total: success + failed };
  });
  const peak = days.reduce((best, day) => Math.max(best, day.total), 0);
  const total = days.reduce((sum, day) => sum + day.total, 0);
  return { days, peak, total };
}

function renderOverviewSparkline(service, services, social) {
  const spark = getWorkspaceSparkline(service, services, social);
  if (!spark) return '';
  const label = `近 ${spark.days.length} 天调用共 ${fmtNum(spark.total)} 次${spark.peak ? `，峰值 ${fmtNum(spark.peak)} 次` : ''}`;
  const bars = spark.days.map((day) => {
    const height = spark.peak ? Math.round((day.total / spark.peak) * 100) : 0;
    return `<i class="overview-spark-bar${day.total ? '' : ' is-zero'}" style="height: ${Math.max(height, 6)}%"></i>`;
  }).join('');
  return `<div class="overview-card-spark" role="img" aria-label="${escapeHtml(label)}">${bars}</div>`;
}

function renderSystemOverview(services = latestServices, social = latestSocial, mysearch = latestMySearch) {
  const alerts = document.getElementById('overview-alerts');
  if (!alerts) return;
  const summary = getOverviewSummary(services, social);

  alerts.innerHTML = [...summary.danger, ...summary.warn].map((item) => `
    <div class="overview-alert is-${item.tone}">
      <div class="overview-alert-copy">
        <strong>${escapeHtml(item.label)} · ${escapeHtml(item.status)}</strong>
        <span>${escapeHtml(item.summary)}</span>
      </div>
      <div class="overview-alert-actions">
        ${['tavily', 'social'].includes(item.name) ? `<button class="btn btn-soft btn-sm" type="button" onclick="openSettingsModal('${item.name}')">去配置</button>` : ''}
        <button class="btn btn-soft btn-sm" type="button" onclick="setActiveService('${item.name}')">查看 ${escapeHtml(item.label)}</button>
      </div>
    </div>`).join('');

  renderUsageFailures('overview-failures', latestOverview?.failures);

  const grid = document.getElementById('overview-grid');
  if (grid) {
    grid.innerHTML = summary.signals.map((item) => {
      const snapshot = item.snapshot;
      const meta = WORKSPACE_META[item.name] || {};
      const hasRemaining = snapshot.remaining !== null && snapshot.remaining !== undefined;
      const foot = hasRemaining
        ? `${snapshot.remainingLabel || '剩余额度'} ${fmtNum(snapshot.remaining)}`
        : `活跃 Key ${fmtNum(snapshot.keysActive ?? 0)} / ${fmtNum(snapshot.keysTotal ?? 0)}`;
      const mark = item.name === 'social' ? 'X' : String(meta.label || item.name).slice(0, 1);
      return `
        <article class="overview-card" data-service="${item.name}">
          <div class="overview-card-head">
            <span class="service-toggle-mark" data-service="${item.name}" aria-hidden="true">${escapeHtml(mark)}</span>
            <div class="overview-card-title">
              <strong>${escapeHtml(meta.label || item.name)}</strong>
              <span>${escapeHtml(snapshot.modeLabel || '')}</span>
            </div>
            <span class="overview-status is-${item.tone}"><span class="overview-status-dot" aria-hidden="true"></span>${escapeHtml(item.status)}</span>
          </div>
          <div class="overview-card-metric">
            <span>${escapeHtml(snapshot.primaryMetricLabel || '活跃 Key')}</span>
            <strong>${fmtNum(snapshot.primaryMetricValue ?? snapshot.keysActive ?? 0)}</strong>
          </div>
          <dl class="overview-card-stats">
            <div><dt>今日调用</dt><dd>${fmtNum(snapshot.todayCount ?? 0)}</dd></div>
            <div><dt>Token</dt><dd>${fmtNum(snapshot.tokensCount ?? 0)}</dd></div>
          </dl>
          ${renderOverviewSparkline(item.name, services, social)}
          <div class="overview-card-foot">${escapeHtml(foot)}</div>
          <button class="btn btn-soft btn-sm overview-card-action" type="button" onclick="setActiveService('${item.name}')">进入工作台</button>
        </article>`;
    }).join('');
  }

  renderUsageTrend('overview', latestOverview);
  renderUsageHeatmap('overview', latestOverview);
  refreshUsageMix();
  renderRecentUsage('overview', latestOverview?.recent_usage);

  const live = document.getElementById('overview-live-meta');
  if (live) {
    const attention = summary.danger.length + summary.warn.length;
    const parts = [
      `已接通 ${fmtNum(summary.connected)} / ${fmtNum(summary.total)} 个工作台`,
      attention ? `${fmtNum(attention)} 项需要关注` : '全部运行正常',
    ];
    if (latestStatsMeta.generated_at) parts.push(`最近刷新 ${formatTime(latestStatsMeta.generated_at)}`);
    live.textContent = parts.join(' · ');
  }

  const access = document.getElementById('overview-access');
  if (access) {
    const ms = mysearch || {};
    const msOverview = ms.overview || {};
    const tokenCount = Number(ms.token_count || 0);
    const todayCount = Number(msOverview.today_count || 0);
    const todaySuccess = Number(msOverview.today_success || 0);
    const rate = todayCount ? `${Math.round((todaySuccess / todayCount) * 100)}%` : '暂无';
    access.innerHTML = `
      <section class="subcard overview-access-card">
        <div class="overview-access-copy">
          <div class="service-brief-note">MySearch Access</div>
          <h3>MySearch 接入台</h3>
          <p class="desc">${tokenCount ? `已签发 ${fmtNum(tokenCount)} 个通用 Token，可复制 .env 并执行安装脚本。` : '还没有通用 Token；创建后即可复制 .env 并执行安装脚本。'}</p>
        </div>
        <dl class="overview-access-stats">
          <div><dt>通用 Token</dt><dd>${fmtNum(tokenCount)}</dd></div>
          <div><dt>今日调用</dt><dd>${fmtNum(todayCount)}</dd></div>
          <div><dt>今日成功率</dt><dd>${rate}</dd></div>
          <div><dt>本月调用</dt><dd>${fmtNum(msOverview.month_count || 0)}</dd></div>
        </dl>
        <button class="btn btn-primary btn-sm" type="button" onclick="window.location.href='/mysearch'">打开 MySearch 接入台</button>
      </section>`;
  }
}

async function refreshOverview(button) {
  try {
    await runWithBusyButton(button, {
      busyLabel: '刷新中...',
      successLabel: '已刷新',
      errorLabel: '刷新失败',
    }, async () => {
      await refresh({ force: true });
      setDashboardError('');
    });
  } catch (error) {
    if (error.message !== 'Unauthorized') showToast(`刷新失败：${error.message}`, 'error');
  }
}

async function doLogin(event) {
  event?.preventDefault?.();
  const input = document.getElementById('pwd-input');
  const password = input.value.trim();
  if (!password) {
    document.getElementById('login-err').textContent = '请输入管理密码。';
    document.getElementById('login-err').classList.remove('hidden');
    return;
  }
  setLoginBusy(true);
  try {
    await loginWithPassword(password);
    PWD = '';
    clearStoredPasswords();
    showDashboard({ animate: true });
    try {
      await refresh();
    } catch (error) {
      if (error.message === 'Unauthorized') {
        showLogin();
        document.getElementById('login-err').textContent = '登录会话已失效，请重试。';
        document.getElementById('login-err').classList.remove('hidden');
        return;
      }
      setDashboardError(`控制台加载失败：${error.message}`);
    }
    applyInitialLogsHash();
  } catch (error) {
      document.getElementById('login-err').textContent = error.message === 'Unauthorized'
        ? '密码错误。'
        : '登录失败，请检查管理 API 是否可用。';
      document.getElementById('login-err').classList.remove('hidden');
  } finally {
    setLoginBusy(false);
  }
}

function logout() {
  PWD = '';
  clearStoredPasswords();
  showLogin();
  closeSettingsModal();
  closeDetailDrawer();
  closeAppDialog(false);
  fetch(API + '/api/session/logout', {
    method: 'POST',
    credentials: 'same-origin',
  }).catch(() => {});
}

function fmtNum(value) {
  if (value === null || value === undefined || value === '') {
    return '--';
  }
  const numeric = Number(value);
  return Number.isFinite(numeric) ? numeric.toLocaleString() : String(value);
}

// r5 P2-11: 在 stat-box .value 内的纯数字节点上做 rAF countUp 动画。
// 调用方在 innerHTML 渲染完成后 animateNumericChildren(containerEl) 即可。
// 受 prefers-reduced-motion 控制——开启时跳过动画直接显示终值。
function animateNumericChildren(rootEl, durationMs = 600) {
  if (!rootEl) return;
  if (window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    return;
  }
  const valueEls = rootEl.querySelectorAll('.stat-box .value');
  valueEls.forEach((el) => {
    // 取 .value 直接 textNode 里的第一个数字（容忍后跟 <span class="muted">/ X</span>）
    const firstTextNode = Array.from(el.childNodes).find((n) => n.nodeType === Node.TEXT_NODE);
    if (!firstTextNode) return;
    const raw = firstTextNode.textContent.trim();
    const cleaned = raw.replace(/[,，]/g, '');
    const target = Number(cleaned);
    if (!Number.isFinite(target) || target <= 0) return;
    const start = performance.now();
    const initial = 0;
    function tick(now) {
      const elapsed = now - start;
      const progress = Math.min(1, elapsed / durationMs);
      const eased = 1 - Math.pow(1 - progress, 3); // easeOutCubic
      const current = Math.round(initial + (target - initial) * eased);
      firstTextNode.textContent = current.toLocaleString() + ' ';
      if (progress < 1) requestAnimationFrame(tick);
      else firstTextNode.textContent = raw + ' ';
    }
    firstTextNode.textContent = '0 ';
    requestAnimationFrame(tick);
  });
}

function escapeHtml(value) {
  return String(value ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;');
}

function formatTime(iso) {
  if (!iso) return '未同步';
  const date = new Date(iso);
  if (Number.isNaN(date.getTime())) return '未同步';
  return date.toLocaleString('zh-CN', { hour12: false });
}

function formatDisabledDetail(key) {
  const reason = String(key?.disabled_reason || '').trim();
  const details = {
    legacy_failure_threshold: '旧版连续失败阈值曾被触发，重新上传此 Key 可恢复使用。',
    manual: '该 Key 已被手动禁用。',
    quota_exhausted: '上游额度已耗尽，补充额度后可手动恢复。',
    auth_rejected: '上游拒绝了当前凭证，请检查 Key 是否仍然有效。',
    sponsor_verification_expired: '账号持有人需登录 Firecrawl 完成赞助验证，再手动启用此 Key。',
    unverified_credit_limit_reached: '此 Agent Key 的 50 点未验证额度已用尽，需账号持有人确认后再启用。',
    account_holder_blocked: '账号持有人已在 Firecrawl 封禁此 Key，需先由持有人解除。',
    account_banned: 'Firecrawl 已封禁该账户，需联系上游支持处理。',
    pay_as_you_go_limit: 'Tavily 按量付费额度已达上限，需在上游调整额度后手动启用。',
    api_key_budget_exceeded: 'Exa 此 Key 的支出预算已用尽，需管理员调整预算后手动启用。',
    team_budget_exceeded: 'Exa 团队账期预算已用尽，需预算恢复或管理员调整后手动启用。',
    repeated_failure: '连续请求失败达到保护阈值。',
  };
  const blocked = Object.entries(key.blocked_operations || {}).map(([operation, state]) => (
    `${operation}：Exa 团队访问受限（TEAM_BLOCKED），请先联系上游恢复权限，再恢复端点。${state.detail ? ` ${state.detail}` : ''}`
  ));
  if (getKeyAvailability(key).schedulable) return blocked.join(' · ');
  const upstreamDetail = String(key?.disabled_detail || '').trim();
  return [details[reason] || reason, upstreamDetail, ...blocked].filter(Boolean).join(' · ');
}

function quotaBar(used, limit) {
  const safeLimit = Number(limit || 0);
  const safeUsed = Number(used || 0);
  if (!safeLimit) return '';
  const pct = Math.min(100, (safeUsed / safeLimit) * 100);
  const cls = pct >= 90 ? 'danger' : pct >= 70 ? 'warn' : '';
  return `
    <div class="quota-bar">
      <div class="quota-bar-fill ${cls}" style="width:${pct}%"></div>
    </div>
  `;
}

function buildCurlExample(service, tokenValue) {
  const baseUrl = location.origin;
  const token = tokenValue || 'YOUR_PROXY_TOKEN';
  if (service === 'firecrawl') {
    return `# Firecrawl Scrape
curl -X POST ${baseUrl}/firecrawl/v2/scrape \\
  -H "Content-Type: application/json" \\
  -H "Authorization: Bearer ${token}" \\
  -d '{"url":"https://example.com","formats":["markdown"]}'

# Firecrawl 额度查询
curl -X GET ${baseUrl}/firecrawl/v2/team/credit-usage \\
  -H "Authorization: Bearer ${token}"

# 也支持 body 里传 api_key
curl -X POST ${baseUrl}/firecrawl/v2/scrape \\
  -H "Content-Type: application/json" \\
  -d '{"api_key":"${token}","url":"https://example.com"}'`;
  }

  if (service === 'exa') {
    return `# Exa Search
curl -X POST ${baseUrl}/exa/search \\
  -H "Content-Type: application/json" \\
  -H "Authorization: Bearer ${token}" \\
  -d '{"query":"OpenAI latest model","numResults":3,"contents":{"text":true}}'

# 也支持 body 里传 api_key
curl -X POST ${baseUrl}/exa/search \\
  -H "Content-Type: application/json" \\
  -d '{"api_key":"${token}","query":"OpenAI latest model","numResults":3}'`;
  }

  return `# Tavily Search
curl -X POST ${baseUrl}/api/search \\
  -H "Content-Type: application/json" \\
  -H "Authorization: Bearer ${token}" \\
  -d '{"query":"hello world","max_results":1}'

# Tavily Extract
curl -X POST ${baseUrl}/api/extract \\
  -H "Content-Type: application/json" \\
  -H "Authorization: Bearer ${token}" \\
  -d '{"urls":["https://example.com"]}'

# 也支持 body 里传 api_key
curl -X POST ${baseUrl}/api/search \\
  -H "Content-Type: application/json" \\
  -d '{"api_key":"${token}","query":"hello world"}'`;
}

function renderGlobalSummary(services, social) {
  const root = document.getElementById('global-summary');
  if (!root) return;
  const overviewSummary = getOverviewSummary(services, social);
  updateDocumentTitleBadge(overviewSummary.danger.length + overviewSummary.warn.length);
  const list = Object.values(services || {});
  const sum = (pick) => list.reduce((total, item) => total + Number(pick(item) || 0), 0);
  const todayCount = sum((item) => item.overview?.today_count);
  const todaySuccess = sum((item) => item.overview?.today_success);
  const todayFailed = sum((item) => item.overview?.today_failed);
  const monthCount = sum((item) => item.overview?.month_count);
  const monthSuccess = sum((item) => item.overview?.month_success);
  const monthFailed = sum((item) => item.overview?.month_failed);
  const monthRate = formatSuccessRate(monthSuccess, monthFailed);
  const activeKeys = sum((item) => item.keys_active);
  const totalKeys = sum((item) => item.keys_total);
  const successRate = todayCount ? `${Math.round((todaySuccess / todayCount) * 100)}%` : '暂无';
  const routeCards = getQuickstartProviderCards(services, social);
  const totalWorkspaces = routeCards.length;
  const connectedWorkspaces = routeCards.filter((card) => card.tone !== 'danger').length;
  const pendingLabels = routeCards.filter((card) => card.tone === 'danger').map((card) => card.label);
  const todayLogsOnclick = `openUsageLogs({ service: 'all', date: utcDateString(0) })`;
  const todayFailedOnclick = todayFailed > 0
    ? `openUsageLogs({ service: 'all', date: utcDateString(0), result: 'failed' })`
    : todayLogsOnclick;

  root.innerHTML = `
    <div class="summary-box summary-box-accent">
      <div class="label">已接通工作台</div>
      <div class="value">${fmtNum(connectedWorkspaces)} <span class="muted">/ ${fmtNum(totalWorkspaces)}</span></div>
      <div class="hint">${pendingLabels.length ? `待接通：${escapeHtml(pendingLabels.join(' / '))}` : '全部工作台已接通'}</div>
    </div>
    <button type="button" class="summary-box summary-box-action" onclick="${todayLogsOnclick}" title="查看今日（UTC）调用日志">
      <div class="label">今日调用</div>
      <div class="value">${fmtNum(todayCount)}</div>
      <div class="hint">成功 ${fmtNum(todaySuccess)} · 失败 ${fmtNum(todayFailed)}</div>
    </button>
    <button type="button" class="summary-box summary-box-action" onclick="${todayFailedOnclick}" title="${todayFailed > 0 ? '查看今日（UTC）失败调用日志' : '查看今日（UTC）调用日志'}">
      <div class="label">今日成功率</div>
      <div class="value">${successRate}</div>
      <div class="hint">来自本地 usage_logs 聚合</div>
    </button>
    <button type="button" class="summary-box summary-box-action" onclick="openUsageLogs({ service: 'all', month: utcMonthString() })" title="查看本月（UTC）调用日志（不含上游后台自己的历史请求总量）">
      <div class="label">本月调用</div>
      <div class="value">${fmtNum(monthCount)}</div>
      <div class="hint">成功 ${fmtNum(monthSuccess)} · 失败 ${fmtNum(monthFailed)}${monthRate ? ` · 成功率 ${monthRate}` : ''}</div>
    </button>
    <div class="summary-box">
      <div class="label">可调度 Key</div>
      <div class="value">${fmtNum(activeKeys)} <span class="muted">/ ${fmtNum(totalKeys)}</span></div>
      <div class="hint">各 provider 当前可参与轮询的 Key 总数</div>
    </div>
    <div class="summary-box">
      <div class="label">MySearch Token</div>
      <div class="value">${fmtNum(latestMySearch?.token_count || 0)}</div>
      <div class="hint">给 MCP / Skill / 客户端统一接入</div>
    </div>
  `;
}

function renderSyncMeta(service, payload) {
  if (service === 'exa') {
    const detail = payload.usage_sync?.detail || 'Exa 实时额度暂时无法查询';
    document.getElementById(`sync-meta-${service}`).textContent = [
      `已导入 ${fmtNum(payload.keys_total || 0)} 个 Key`,
      `已签发 ${fmtNum((payload.tokens || []).length)} 个 Token`,
      detail,
    ].join(' · ');
    return;
  }

  const quota = payload.real_quota || {};
  const usageSync = payload.usage_sync || {};
  const parts = [];
  const tavilyUpstream = service === 'tavily' ? getTavilyUpstreamSummary(payload) : null;

  if (service === 'tavily' && payload.routing?.effective_mode) {
    parts.push(`配置 ${tavilyModeLabel(payload.routing.mode || 'auto')}`);
    parts.push(`当前走 ${tavilyModeLabel(payload.routing.effective_mode)}`);
    parts.push(tavilyModeSourceLabel(payload.routing.mode_source || 'auto_pending'));
    if (payload.routing.effective_mode === 'upstream') {
      if (tavilyUpstream?.available) {
        parts.push(`上游活跃 ${fmtNum(tavilyUpstream.activeKeys)} / 总 ${fmtNum(tavilyUpstream.totalKeys)}`);
        parts.push(`上游剩余 ${fmtNum(tavilyUpstream.totalQuotaRemaining)}`);
        parts.push(tavilyUpstream.keyDetailSupported ? 'admin 明细已接通' : '当前为公共摘要');
      } else if (tavilyUpstream?.detail) {
        parts.push(tavilyUpstream.detail);
      }
    }
  }

  parts.push(`已同步 ${fmtNum(quota.synced_keys || 0)} / ${fmtNum(quota.total_keys || 0)} 个 Key`);
  if ((quota.key_level_count || 0) > 0) {
    parts.push(`Key 级额度 ${fmtNum(quota.key_level_count)}`);
  }
  if ((quota.account_fallback_count || 0) > 0) {
    parts.push(`账户正常数量：${fmtNum(quota.account_fallback_count)}`);
  }
  if (quota.last_synced_at) {
    parts.push(`最近同步 ${formatTime(quota.last_synced_at)}`);
  }
  if ((quota.error_keys || 0) > 0) {
    parts.push(`错误 ${fmtNum(quota.error_keys)}`);
  }
  if ((usageSync.synced || 0) > 0 || (usageSync.errors || 0) > 0) {
    parts.push(`本轮同步 ${fmtNum(usageSync.synced || 0)} 成功 / ${fmtNum(usageSync.errors || 0)} 失败`);
  }

  document.getElementById(`sync-meta-${service}`).textContent = parts.join(' · ');
}

function formatTrendDate(dateText) {
  const text = String(dateText || '');
  return text.length >= 10 ? text.slice(5, 10) : text;
}

function niceTrendMax(value) {
  const max = Math.max(1, Number(value) || 0);
  const steps = [2, 4, 10, 20, 40, 100, 200, 400, 1000, 2000, 4000, 10000, 20000, 40000, 100000, 200000, 400000, 1000000];
  return steps.find((step) => step >= max) || Math.ceil(max / 1000000) * 1000000;
}

function showTrendTip(column) {
  const card = column?.closest?.('.usage-trend-card, .usage-heatmap-card');
  const tip = card?.querySelector?.('.trend-tip');
  if (!card || !tip) return;
  tip.textContent = column.getAttribute('data-tip') || '';
  tip.hidden = false;
  const cardRect = card.getBoundingClientRect();
  const colRect = column.getBoundingClientRect();
  const tipRect = tip.getBoundingClientRect();
  const center = colRect.left - cardRect.left + colRect.width / 2;
  const maxLeft = Math.max(8, cardRect.width - tipRect.width - 8);
  const left = Math.max(8, Math.min(maxLeft, center - tipRect.width / 2));
  const top = Math.max(6, colRect.top - cardRect.top - tipRect.height - 8);
  tip.style.left = `${Math.round(left)}px`;
  tip.style.top = `${Math.round(top)}px`;
}

function hideTrendTip(column) {
  const card = column?.closest?.('.usage-trend-card, .usage-heatmap-card');
  const tip = card?.querySelector?.('.trend-tip');
  if (tip) tip.hidden = true;
}

function getLocalHeatmapCells(cells) {
  const offsetMinutes = -new Date().getTimezoneOffset();
  const grid = Array.from({ length: 168 }, () => ({ success: 0, failed: 0, total: 0 }));
  (Array.isArray(cells) ? cells : []).forEach((cell) => {
    const weekday = Number(cell?.weekday);
    const hour = Number(cell?.hour);
    if (!Number.isInteger(weekday) || weekday < 0 || weekday > 6) return;
    if (!Number.isInteger(hour) || hour < 0 || hour > 23) return;
    const success = Math.max(0, Number(cell?.success) || 0);
    const failed = Math.max(0, Number(cell?.failed) || 0);
    const localMinutes = hour * 60 + offsetMinutes;
    const dayShift = Math.floor(localMinutes / 1440);
    const localHour = Math.floor((((localMinutes % 1440) + 1440) % 1440) / 60);
    const localWeekday = (weekday + dayShift + 7) % 7;
    const slot = grid[localWeekday * 24 + localHour];
    slot.success += success;
    slot.failed += failed;
    slot.total += success + failed;
  });
  return grid;
}

function renderUsageHeatmap(service, payload) {
  const container = document.getElementById(`heatmap-${service}`);
  if (!container) return;
  const raw = Array.isArray(payload?.heatmap) ? payload.heatmap : [];
  if (!raw.length) {
    container.innerHTML = '';
    return;
  }
  const grid = getLocalHeatmapCells(raw);
  const total = grid.reduce((sum, cell) => sum + cell.total, 0);
  const dayLabels = ['周一', '周二', '周三', '周四', '周五', '周六', '周日'];
  const scopeDesc = service === 'overview' ? '全站' : '';
  const titleId = `heatmap-title-${service}`;
  if (!total) {
    container.innerHTML = `
      <section class="subcard usage-heatmap-card" aria-labelledby="${titleId}">
        <div class="usage-heatmap-head">
          <div class="usage-heatmap-copy">
            <div class="service-brief-note">Activity Heatmap</div>
            <h3 id="${titleId}">近 28 天活跃度</h3>
            <p class="desc">按本地时区的星期与小时汇总${scopeDesc}调用；产生调用后会以 7 × 24 热力图展示活跃时段。</p>
          </div>
        </div>
        <div class="trend-empty">近 28 天暂无调用记录。</div>
      </section>`;
    return;
  }
  const peakIndex = grid.reduce((bestIndex, cell, index) => (cell.total > grid[bestIndex].total ? index : bestIndex), 0);
  const peak = grid[peakIndex];
  const peakLabel = `${dayLabels[Math.floor(peakIndex / 24)]} ${String(peakIndex % 24).padStart(2, '0')}:00`;
  const rows = dayLabels.map((dayLabel, weekday) => {
    const cells = grid.slice(weekday * 24, weekday * 24 + 24).map((cell, hour) => {
      const index = weekday * 24 + hour;
      const level = cell.total > 0 ? Math.max(1, Math.min(4, Math.ceil((cell.total / peak.total) * 4))) : 0;
      const hourLabel = `${String(hour).padStart(2, '0')}:00`;
      const label = `${dayLabel} ${hourLabel}：共 ${fmtNum(cell.total)} 次（成功 ${fmtNum(cell.success)}，失败 ${fmtNum(cell.failed)}）`;
      const tip = `${dayLabel} ${hourLabel} · 共 ${fmtNum(cell.total)} 次 · 成功 ${fmtNum(cell.success)} · 失败 ${fmtNum(cell.failed)}`;
      return `<div class="heat-cell is-l${level}" tabindex="${index === 0 ? '0' : '-1'}" role="img" aria-label="${escapeHtml(label)}" data-tip="${escapeHtml(tip)}" onmouseenter="showTrendTip(this)" onmouseleave="hideTrendTip(this)" onfocus="showTrendTip(this)" onblur="hideTrendTip(this)"></div>`;
    }).join('');
    return `<span class="heat-day" aria-hidden="true">${dayLabel}</span>${cells}`;
  }).join('');
  const xaxis = [0, 6, 12, 18].map((hour) => `<span class="heat-axis-label" style="grid-column: ${hour + 2}" aria-hidden="true">${String(hour).padStart(2, '0')}:00</span>`).join('');
  // 数据表视图（dataviz 要求图表配表格）：按网格顺序只列非零时段，避免 168 行零值噪音。
  const activeSlots = grid.reduce((count, cell) => count + (cell.total > 0 ? 1 : 0), 0);
  const tableRows = grid.map((cell, index) => ({ cell, index }))
    .filter(({ cell }) => cell.total > 0)
    .map(({ cell, index }) => `<tr><td>${dayLabels[Math.floor(index / 24)]}</td><td>${String(index % 24).padStart(2, '0')}:00</td><td>${fmtNum(cell.success)}</td><td>${fmtNum(cell.failed)}</td><td>${fmtNum(cell.total)}</td></tr>`)
    .join('');
  container.innerHTML = `
    <section class="subcard usage-heatmap-card" aria-labelledby="${titleId}">
      <div class="usage-heatmap-head">
        <div class="usage-heatmap-copy">
          <div class="service-brief-note">Activity Heatmap</div>
          <h3 id="${titleId}">近 28 天活跃度</h3>
          <p class="desc">按本地时区的星期与小时汇总${scopeDesc}调用；颜色越深调用越多，悬停或用方向键查看每格明细。</p>
        </div>
        <div class="heat-legend" aria-hidden="true"><span>少</span>${[0, 1, 2, 3, 4].map((level) => `<i class="heat-swatch is-l${level}"></i>`).join('')}<span>多</span></div>
      </div>
      <div class="usage-heatmap-summary">
        <span>28 天合计 <b>${fmtNum(total)}</b> 次</span>
        <span>最活跃时段 <b>${peakLabel}</b>（${fmtNum(peak.total)} 次）</span>
      </div>
      <div class="heat-grid" role="group" aria-label="近 28 天按星期与小时的调用热力图" onkeydown="handleHeatmapKey(event)">${rows}</div>
      <div class="heat-xaxis" aria-hidden="true">${xaxis}</div>
      <details class="trend-table heat-table">
        <summary>查看数据表（${fmtNum(activeSlots)} 个非零时段）</summary>
        <div class="trend-table-wrap" tabindex="0" role="region" aria-label="活跃度热力图数据表">
          <table>
            <thead><tr><th scope="col">星期</th><th scope="col">小时</th><th scope="col">成功</th><th scope="col">失败</th><th scope="col">合计</th></tr></thead>
            <tbody>${tableRows}</tbody>
          </table>
        </div>
      </details>
      <div class="trend-tip" role="tooltip" hidden></div>
    </section>`;
}

function handleHeatmapKey(event) {
  const key = event.key;
  const isHorizontal = key === 'ArrowLeft' || key === 'ArrowRight';
  const isVertical = key === 'ArrowUp' || key === 'ArrowDown';
  if (!isHorizontal && !isVertical && key !== 'Home' && key !== 'End') return false;
  const grid = event.target?.closest?.('.heat-grid');
  if (!grid) return false;
  const cells = Array.from(grid.querySelectorAll('.heat-cell'));
  const index = cells.indexOf(event.target);
  if (index === -1) return false;
  event.preventDefault();
  let target = index;
  if (key === 'Home') target = Math.floor(index / 24) * 24;
  else if (key === 'End') target = Math.floor(index / 24) * 24 + 23;
  else if (key === 'ArrowLeft') target = (index - 1 + cells.length) % cells.length;
  else if (key === 'ArrowRight') target = (index + 1) % cells.length;
  else if (key === 'ArrowUp') target = (index - 24 + cells.length) % cells.length;
  else target = (index + 24) % cells.length;
  cells.forEach((cell, cellIndex) => {
    cell.tabIndex = cellIndex === target ? 0 : -1;
  });
  cells[target].focus();
  return true;
}

function formatTrendHour(hourIso) {
  const date = new Date(hourIso);
  if (Number.isNaN(date.getTime())) return '';
  const hours = String(date.getHours()).padStart(2, '0');
  const minutes = String(date.getMinutes()).padStart(2, '0');
  return `${hours}:${minutes}`;
}

function formatTrendHourStamp(hourIso) {
  const date = new Date(hourIso);
  if (Number.isNaN(date.getTime())) return '';
  const month = String(date.getMonth() + 1).padStart(2, '0');
  const day = String(date.getDate()).padStart(2, '0');
  return `${month}-${day} ${formatTrendHour(hourIso)}`;
}

function renderTrendRangeButtons() {
  const options = [[7, '7 天'], [14, '14 天'], [30, '30 天'], ['hourly', '24 小时']];
  return options.map(([value, label]) => {
    const active = value === 'hourly'
      ? usageTrendMode === 'hourly'
      : (usageTrendMode !== 'hourly' && value === usageTrendDays);
    const handler = value === 'hourly' ? "setUsageTrendMode('hourly')" : `setUsageTrendDays(${value})`;
    return `<button type="button" class="mini-switch-btn${active ? ' is-active' : ''}" aria-pressed="${active}" onclick="${handler}">${label}</button>`;
  }).join('');
}

function renderUsageTrend(service, payload) {
  const container = document.getElementById(`trend-${service}`);
  if (!container) return;
  const hourlyMode = usageTrendMode === 'hourly';
  const scopePrefix = service === 'overview' ? '全站' : '';
  const scopeDesc = service === 'overview' ? '全部工作台（含 Social）' : '';
  const rangeButtons = renderTrendRangeButtons();
  let series;
  let previousSeries = [];
  let previousTotals = 0;
  let deltaHtml = '';
  if (hourlyMode) {
    const rawHours = Array.isArray(payload?.hourly) ? payload.hourly : [];
    if (!rawHours.length) {
      container.innerHTML = '';
      return;
    }
    const allHours = rawHours.map((item) => {
      const success = Math.max(0, Number(item?.success) || 0);
      const failed = Math.max(0, Number(item?.failed) || 0);
      const hour = String(item?.hour || '');
      return { stamp: formatTrendHourStamp(hour), axis: formatTrendHour(hour), hourKey: hour.slice(0, 13), success, failed, total: success + failed };
    });
    series = allHours.slice(-24);
    // 上期：后端给满 48 小时时，用紧邻的前 24 小时做环比与空心柱对照。
    if (allHours.length >= 48) {
      previousSeries = allHours.slice(-48, -24);
      previousTotals = previousSeries.reduce((sum, item) => sum + item.total, 0);
    }
  } else {
    const rawTrend = Array.isArray(payload?.trend) ? payload.trend : [];
    const allDays = rawTrend.map((item) => {
      const success = Math.max(0, Number(item?.success) || 0);
      const failed = Math.max(0, Number(item?.failed) || 0);
      const date = String(item?.date || '');
      return { stamp: date, axis: formatTrendDate(date), success, failed, total: success + failed };
    });
    if (!allDays.length) {
      container.innerHTML = '';
      return;
    }
    const requestedDays = typeof usageTrendDays === 'number' ? usageTrendDays : 14;
    const days = allDays.slice(-Math.min(requestedDays, allDays.length));
    const windowDays = days.length;
    // 上期：只有后端给了完整的紧邻上一周期（等长）时才作为环比 / 空心柱对照。
    const previousDays = allDays.length > windowDays
      ? allDays.slice(Math.max(0, allDays.length - windowDays * 2), allDays.length - windowDays)
      : [];
    if (previousDays.length === windowDays) {
      previousSeries = previousDays;
      previousTotals = previousDays.reduce((sum, day) => sum + day.total, 0);
    }
    series = days;
  }
  const windowSize = series.length;
  const unitLabel = hourlyMode ? '小时' : '天';
  const windowTitle = `${scopePrefix}近 ${windowSize} ${unitLabel}用量`;
  const totals = series.reduce((sum, item) => sum + item.total, 0);
  const successes = series.reduce((sum, item) => sum + item.success, 0);
  const failures = totals - successes;
  const showPrevious = previousSeries.length === series.length && previousTotals > 0;
  const previousUnit = hourlyMode ? '同小时' : '同日';
  if (showPrevious) {
    const change = Math.round(((totals - previousTotals) / previousTotals) * 100);
    const label = change === 0 ? '→ 持平' : `${change > 0 ? '↑' : '↓'} ${Math.abs(change)}%`;
    deltaHtml = `<span>较前 ${windowSize} ${unitLabel} <b>${label}</b></span>`;
  }
  const tableHead = hourlyMode ? '时间' : '日期';
  const scopePart = `${scopeDesc ? `${scopeDesc}的` : ''}本地 usage_logs`;
  if (!totals) {
    container.innerHTML = `
      <section class="subcard usage-trend-card">
        <div class="usage-trend-head">
          <div class="usage-trend-copy">
            <div class="service-brief-note">Usage Trend</div>
            <h3>${windowTitle}</h3>
            <p class="desc">${hourlyMode ? `按 UTC 小时汇总${scopePart}，时间按本地时区显示；产生调用后这里会按小时展示成功 / 失败分布。` : `按 UTC 日期汇总${scopePart}；产生调用后这里会按日展示成功 / 失败分布。`}</p>
          </div>
        </div>
        <div class="usage-trend-toolbar">
          <div class="trend-empty">${scopePrefix}近 ${windowSize} ${unitLabel}暂无调用记录。</div>
          <div class="mini-switch trend-range" role="group" aria-label="用量时间范围">${rangeButtons}</div>
        </div>
      </section>`;
    return;
  }
  const peak = series.reduce((best, item) => (item.total > best.total ? item : best), series[0]);
  const previousPeak = showPrevious ? previousSeries.reduce((max, item) => Math.max(max, item.total), 0) : 0;
  const axisMax = niceTrendMax(Math.max(peak.total, previousPeak));
  const rate = `${Math.round((successes / totals) * 100)}%`;
  const logService = service === 'overview' ? 'all' : service;
  const columns = series.map((item, index) => {
    const height = Math.round((item.total / axisMax) * 100);
    const previous = showPrevious ? previousSeries[index] : null;
    const ghost = previous && previous.total > 0
      ? `<i class="trend-ghost" style="height: ${Math.round((previous.total / axisMax) * 100)}%" aria-hidden="true"></i>`
      : '';
    const segments = [];
    if (item.failed > 0) segments.push(`<i class="trend-seg trend-seg-fail" style="flex: ${item.failed}"></i>`);
    if (item.success > 0) segments.push(`<i class="trend-seg trend-seg-ok" style="flex: ${item.success}"></i>`);
    const edge = index === 0 ? ' is-first' : (index === series.length - 1 ? ' is-last' : '');
    const previousNote = previous ? `，上期${previousUnit} ${fmtNum(previous.total)} 次` : '';
    const label = `${hourlyMode ? item.stamp : item.axis}：成功 ${fmtNum(item.success)}，失败 ${fmtNum(item.failed)}${previousNote}`;
    const utcLabel = hourlyMode && item.hourKey ? `${item.hourKey.slice(5, 10)} ${item.hourKey.slice(11, 13)}:00` : '';
    const utcNote = utcLabel && utcLabel !== item.stamp ? `（UTC ${utcLabel}）` : '';
    const tip = `${item.stamp}${utcNote} · 共 ${fmtNum(item.total)} 次 · 成功 ${fmtNum(item.success)} · 失败 ${fmtNum(item.failed)}${previous ? ` · 上期${previousUnit} ${fmtNum(previous.total)} 次` : ''}`;
    const clickable = ' is-clickable';
    const clickAttr = hourlyMode
      ? ` onclick="openUsageLogs({ service: '${escapeHtml(logService)}', hour: '${escapeHtml(item.hourKey)}' })"`
      : ` onclick="openUsageLogs({ service: '${escapeHtml(logService)}', date: '${escapeHtml(item.stamp)}' })"`;
    return `<div class="trend-col${edge}${clickable}" tabindex="${index === 0 ? '0' : '-1'}" role="img" aria-label="${escapeHtml(label)}" data-tip="${escapeHtml(tip)}"${clickAttr} onmouseenter="showTrendTip(this)" onmouseleave="hideTrendTip(this)" onfocus="showTrendTip(this)" onblur="hideTrendTip(this)">${ghost}<div class="trend-stack" style="height: ${height}%">${segments.join('')}</div></div>`;
  }).join('');
  const rows = series.map((item, index) => {
    const previous = showPrevious ? previousSeries[index] : null;
    const previousCell = showPrevious ? `<td>${fmtNum(previous ? previous.total : 0)}</td>` : '';
    const successRate = item.total ? `${Math.round((item.success / item.total) * 100)}%` : '—';
    const stampCell = hourlyMode
      ? `<button type="button" class="usage-logs-cell-link trend-table-date" title="查看该小时调用日志" onclick="openUsageLogs({ service: '${escapeHtml(logService)}', hour: '${escapeHtml(item.hourKey)}' })">${escapeHtml(item.stamp)}</button>`
      : `<button type="button" class="usage-logs-cell-link trend-table-date" title="查看当日调用日志" onclick="openUsageLogs({ service: '${escapeHtml(logService)}', date: '${escapeHtml(item.stamp)}' })">${escapeHtml(item.stamp)}</button>`;
    return `<tr><td>${stampCell}</td><td>${fmtNum(item.success)}</td><td>${fmtNum(item.failed)}</td><td>${fmtNum(item.total)}</td><td>${successRate}</td>${previousCell}</tr>`;
  }).join('');
  const middle = series[Math.floor(series.length / 2)];
  const desc = (hourlyMode
    ? `按 UTC 小时汇总${scopePart}，时间按本地时区显示；柱高为该小时调用总数，自下而上为成功与失败；点击柱子查看该小时调用日志。`
    : `按 UTC 日期汇总${scopePart}；柱高为该日调用总数，自下而上为成功与失败；点击柱子查看当日调用日志。`)
    + (showPrevious ? (hourlyMode ? ' 空心柱为前 24 小时同时段调用量。' : ' 空心柱为上一周期同日调用量。') : '');
  const average = Math.round((totals / windowSize) * 10) / 10;
  const summary = `<span>${windowSize} ${unitLabel}合计 <b>${fmtNum(totals)}</b> 次</span>${deltaHtml}<span>平均 <b>${fmtNum(average)}</b> 次/${hourlyMode ? '小时' : '日'}</span>`;
  const peakStamp = hourlyMode ? peak.stamp : peak.axis;
  const legendPrevious = showPrevious
    ? '<span class="trend-key"><i class="trend-swatch trend-swatch-prev"></i>上期</span>'
    : '';
  container.innerHTML = `
    <section class="subcard usage-trend-card" aria-labelledby="trend-title-${service}">
      <div class="usage-trend-head">
        <div class="usage-trend-copy">
          <div class="service-brief-note">Usage Trend</div>
          <h3 id="trend-title-${service}">${windowTitle}</h3>
          <p class="desc">${desc}</p>
        </div>
        <div class="usage-trend-legend">
          <span class="trend-key"><i class="trend-swatch trend-swatch-ok"></i>成功</span>
          <span class="trend-key"><i class="trend-swatch trend-swatch-fail"></i>失败</span>
          ${legendPrevious}
        </div>
      </div>
      <div class="usage-trend-toolbar">
        <div class="usage-trend-summary">
          ${summary}
          <span>成功率 <b>${rate}</b></span>
          <span>失败 <b>${fmtNum(failures)}</b> 次</span>
          <span>峰值 <b>${fmtNum(peak.total)}</b> 次（${peakStamp}）</span>
        </div>
        <div class="mini-switch trend-range" role="group" aria-label="用量时间范围">${rangeButtons}</div>
      </div>
      <div class="trend-chart" role="group" aria-label="近 ${windowSize} ${unitLabel}${hourlyMode ? '每小时' : '每日'}调用量柱状图" onkeydown="handleTrendChartKey(event)">
        <div class="trend-yaxis" aria-hidden="true"><span>${fmtNum(axisMax)}</span><span>${fmtNum(axisMax / 2)}</span><span>0</span></div>
        <div class="trend-plot">
          <div class="trend-gridlines" aria-hidden="true"><i></i><i></i><i></i></div>
          <div class="trend-columns${showPrevious ? ' has-prev' : ''}">${columns}</div>
        </div>
      </div>
      <div class="trend-xaxis" aria-hidden="true"><span>${series[0].axis}</span><span>${middle.axis}</span><span>${series[series.length - 1].axis}</span></div>
      <details class="trend-table">
        <summary>查看数据表</summary>
        <div class="trend-table-wrap" tabindex="0" role="region" aria-label="用量趋势数据表">
          <table>
            <thead><tr><th scope="col">${tableHead}</th><th scope="col">成功</th><th scope="col">失败</th><th scope="col">合计</th><th scope="col">成功率</th>${showPrevious ? '<th scope="col">上期</th>' : ''}</tr></thead>
            <tbody>${rows}</tbody>
          </table>
        </div>
      </details>
      <div class="trend-tip" role="tooltip" hidden></div>
    </section>`;
}

function rerenderTrendCards() {
  if (typeof latestServices === 'object' && latestServices) {
    Object.keys(latestServices).forEach((service) => {
      if (SERVICE_META[service]) renderUsageTrend(service, latestServices[service]);
    });
  }
  if (typeof latestMySearch === 'object' && latestMySearch && document.getElementById('trend-mysearch')) {
    renderUsageTrend('mysearch', latestMySearch);
  }
  if (typeof latestOverview === 'object' && latestOverview && document.getElementById('trend-overview')) {
    renderUsageTrend('overview', latestOverview);
  }
  if (typeof latestSocial === 'object' && latestSocial && document.getElementById('trend-social')) {
    renderUsageTrend('social', latestSocial);
  }
}

function setUsageTrendDays(days) {
  if (![7, 14, 30].includes(days)) return;
  usageTrendDays = days;
  usageTrendMode = 'daily';
  try {
    localStorage.setItem(TREND_DAYS_KEY, String(days));
    localStorage.setItem(TREND_MODE_KEY, 'daily');
  } catch (error) {
    // localStorage 不可用时只保留本次会话选择。
  }
  rerenderTrendCards();
}

function setUsageTrendMode(mode) {
  if (!['daily', 'hourly'].includes(mode)) return;
  usageTrendMode = mode;
  try {
    localStorage.setItem(TREND_MODE_KEY, mode);
  } catch (error) {
    // localStorage 不可用时只保留本次会话选择。
  }
  rerenderTrendCards();
}

function formatUsageWindow(hours) {
  const value = Math.max(1, Number(hours) || 0);
  if (value >= 24 && value % 24 === 0) return `${value / 24} 天`;
  return `${value} 小时`;
}

function renderUsageBreakdown(payload, endpointsPayload, tokensPayload, keysPayload) {
  const container = document.getElementById('breakdown-overview');
  if (!container) return;
  const endpointMode = usageMixMode === 'endpoint';
  const tokenMode = usageMixMode === 'token';
  const keyMode = usageMixMode === 'key';
  const detailMode = endpointMode || tokenMode || keyMode;
  const source = endpointMode ? endpointsPayload : (tokenMode ? tokensPayload : (keyMode ? keysPayload : payload));
  const windowLabel = formatUsageWindow(source?.hours || payload?.hours || 168);
  const rawItems = Array.isArray(source?.items) ? source.items : [];
  const items = rawItems
    .filter((item) => item && (detailMode || item.service))
    .map((item) => {
      const total = Math.max(0, Number(item.total) || 0);
      const success = Math.min(total, Math.max(0, Number(item.success) || 0));
      const p50 = Number(item.p50_ms);
      const p50Value = Number.isFinite(p50) && p50 > 0 ? p50 : null;
      const p95 = Number(item.p95_ms);
      const p95Value = Number.isFinite(p95) && p95 > 0 ? p95 : null;
      if (detailMode) {
        const other = Boolean(item.other);
        let key = '其他';
        if (!other && endpointMode) key = String(item.endpoint ?? '').trim() || '未记录端点';
        if (!other && tokenMode) {
          key = String(item.token ?? '').trim()
            || (item.token_id !== null && item.token_id !== undefined ? `#${item.token_id}` : '未归属 Token');
        }
        if (!other && keyMode) {
          key = String(item.key ?? '').trim()
            || (item.key_id !== null && item.key_id !== undefined ? `#${item.key_id}` : '未归属 Key');
        }
        return {
          key, other, serviceName: String(item.service || ''),
          total, success, failed: total - success, p50: p50Value, p95: p95Value,
          endpoint: endpointMode ? String(item.endpoint ?? '').trim() : '',
          tokenId: tokenMode && item.token_id !== null && item.token_id !== undefined ? Number(item.token_id) : null,
          keyId: keyMode && item.key_id !== null && item.key_id !== undefined ? Number(item.key_id) : null,
        };
      }
      const service = String(item.service);
      return { key: service, service, other: false, total, success, failed: total - success, p50: p50Value, p95: p95Value, endpoint: '', tokenId: null, keyId: null };
    })
    .filter((item) => item.total > 0);
  const total = items.reduce((sum, item) => sum + item.total, 0);
  const modeButtons = [['service', '按服务'], ['endpoint', '按端点'], ['token', '按 Token'], ['key', '按 Key']].map(([value, label]) => {
    const active = usageMixMode === value;
    return `<button type="button" class="mini-switch-btn${active ? ' is-active' : ''}" aria-pressed="${active}" onclick="setUsageMixMode('${value}')">${label}</button>`;
  }).join('');
  const toolbarHtml = `<div class="mini-switch trend-range usage-mix-range" role="group" aria-label="调用构成维度">${modeButtons}</div>`;
  const hoursButtons = USAGE_MIX_HOURS_OPTIONS.map((value) => {
    const active = usageMixHours === value;
    const label = value === 24 ? '24 小时' : formatUsageWindow(value);
    return `<button type="button" class="mini-switch-btn${active ? ' is-active' : ''}" aria-pressed="${active}" onclick="setUsageMixHours(${value})">${label}</button>`;
  }).join('');
  const hoursToolbarHtml = `<div class="mini-switch trend-range usage-mix-hours" role="group" aria-label="调用构成时间范围">${hoursButtons}</div>`;
  const windowNote = usageMixHours === 168 ? '与下方最近调用使用同一时间窗口。' : '下方最近调用固定展示近 7 天。';
  const descText = endpointMode
    ? `按请求端点汇总本地 usage_logs，${windowNote}`
    : (tokenMode
      ? `按调用 Token 汇总本地 usage_logs，${windowNote}`
      : (keyMode
        ? `按 API Key 汇总本地 usage_logs，${windowNote}`
        : `按上游服务汇总本地 usage_logs，${windowNote}`));
  if (!total) {
    container.innerHTML = `
      <section class="subcard usage-mix-card">
        <div class="usage-mix-head">
          <div class="usage-mix-copy">
            <div class="service-brief-note">Usage Mix</div>
            <h3>近 ${windowLabel}调用构成</h3>
            <p class="desc">${endpointMode ? '按请求端点汇总本地 usage_logs；有代理调用后会在这里显示各端点占比。' : (tokenMode ? '按调用 Token 汇总本地 usage_logs；有代理调用后会在这里显示各 Token 占比。' : (keyMode ? '按 API Key 汇总本地 usage_logs；有代理调用后会在这里显示各 Key 占比。' : '按上游服务汇总本地 usage_logs；有代理调用后会在这里显示各工作台占比。'))}</p>
          </div>
        </div>
        <div class="usage-mix-toolbar">
          <div class="usage-mix-summary"><span>近 ${windowLabel}共 <b>0</b> 次</span></div>
          ${hoursToolbarHtml}
        </div>
        <div class="trend-empty">近 ${windowLabel}暂无调用记录。</div>
      </section>`;
    return;
  }
  const orderOf = (service) => {
    const index = USAGE_MIX_ORDER.indexOf(service);
    return index === -1 ? USAGE_MIX_ORDER.length : index;
  };
  // 服务模式按调用量倒序（同量按固定工作台顺序）；端点 / Token 模式「其他」固定排最后。
  const sorted = [...items].sort((a, b) => {
    if (detailMode) return (Number(a.other) - Number(b.other)) || (b.total - a.total) || a.key.localeCompare(b.key);
    return (b.total - a.total) || (orderOf(a.service) - orderOf(b.service)) || a.key.localeCompare(b.key);
  });
  const successTotal = items.reduce((sum, item) => sum + item.success, 0);
  const rate = Math.round((successTotal / total) * 100);
  const previousTotal = Math.max(0, Number(source?.previous_total) || 0);
  let deltaHtml = '';
  if (previousTotal > 0) {
    const change = Math.round(((total - previousTotal) / previousTotal) * 100);
    const label = change === 0 ? '→ 持平' : `${change > 0 ? '↑' : '↓'} ${Math.abs(change)}%`;
    deltaHtml = `<span title="前 ${windowLabel}共 ${fmtNum(previousTotal)} 次">较前 ${windowLabel} <b>${label}</b></span>`;
  }
  const rows = sorted.map((item) => {
    const share = Math.round((item.total / total) * 100);
    const detailParts = [`成功 ${fmtNum(item.success)}`, `失败 ${fmtNum(item.failed)}`];
    if (item.p50) detailParts.push(`p50 ${fmtNum(item.p50)} ms`);
    if (item.p95) detailParts.push(`p95 ${fmtNum(item.p95)} ms`);
    detailParts.push(`成功率 ${formatSuccessRate(item.success, item.failed)}`);
    const detailHtml = detailParts.join(' · ');
    if (detailMode) {
      const label = escapeHtml(item.key);
      const nameClass = endpointMode
        ? 'usage-mix-name usage-mix-name-endpoint'
        : (tokenMode ? 'usage-mix-name usage-mix-name-token' : 'usage-mix-name usage-mix-name-key');
      const titleText = endpointMode
        ? item.key
        : (item.serviceName ? `${item.key} · ${item.serviceName}` : item.key);
      const inner = `
          <span class="${nameClass}" title="${escapeHtml(titleText)}">${label}</span>
          <span class="usage-mix-track" aria-hidden="true"><i class="usage-mix-fill" style="width: ${Math.max(share, 1)}%"></i></span>
          <span class="usage-mix-value"><b>${fmtNum(item.total)}</b> 次 · ${share}%</span>
          <span class="usage-mix-detail">${detailHtml}</span>`;
      if (!item.other && endpointMode && item.endpoint) {
        return `<button type="button" class="usage-mix-row is-link" onclick="openUsageLogs({ service: 'all', endpoint: ${escapeHtml(JSON.stringify(item.endpoint))} })" title="在调用日志中查看该端点">${inner}<span class="usage-mix-go" aria-hidden="true">→</span></button>`;
      }
      if (!item.other && tokenMode && item.tokenId !== null) {
        return `<button type="button" class="usage-mix-row is-link" onclick="openUsageLogs({ service: 'all', tokenId: ${item.tokenId} })" title="在调用日志中查看该 Token">${inner}<span class="usage-mix-go" aria-hidden="true">→</span></button>`;
      }
      if (!item.other && keyMode && item.keyId !== null) {
        return `<button type="button" class="usage-mix-row is-link" onclick="openUsageLogs({ service: 'all', keyId: ${item.keyId} })" title="在调用日志中查看该 Key">${inner}<span class="usage-mix-go" aria-hidden="true">→</span></button>`;
      }
      return `<div class="usage-mix-row">${inner}<span class="usage-mix-go" aria-hidden="true"></span></div>`;
    }
    const meta = USAGE_MIX_META[item.service] || { label: item.service, target: '' };
    const target = meta.target && WORKSPACE_META[meta.target] ? meta.target : '';
    const inner = `
          <span class="usage-mix-name"><i class="usage-mix-dot" data-service="${escapeHtml(item.service)}" aria-hidden="true"></i>${escapeHtml(meta.label)}</span>
          <span class="usage-mix-track" aria-hidden="true"><i class="usage-mix-fill" style="width: ${Math.max(share, 1)}%"></i></span>
          <span class="usage-mix-value"><b>${fmtNum(item.total)}</b> 次 · ${share}%</span>
          <span class="usage-mix-detail">${detailHtml}</span>`;
    if (!target) {
      return `<div class="usage-mix-row">${inner}<span class="usage-mix-go" aria-hidden="true"></span></div>`;
    }
    return `<button type="button" class="usage-mix-row is-link" onclick="setActiveService('${target}')" title="打开 ${escapeHtml(meta.label)} 工作台">${inner}<span class="usage-mix-go" aria-hidden="true">→</span></button>`;
  }).join('');
  const countLabel = endpointMode ? '有调用端点' : (tokenMode ? '有调用 Token' : (keyMode ? '有调用 Key' : '有调用工作台'));
  const countValue = endpointMode
    ? Math.max(0, Number(source?.endpoint_count) || items.filter((item) => !item.other).length)
    : (tokenMode
      ? Math.max(0, Number(source?.token_count) || items.filter((item) => !item.other).length)
      : (keyMode
        ? Math.max(0, Number(source?.key_count) || items.filter((item) => !item.other).length)
        : items.length));
  container.innerHTML = `
    <section class="subcard usage-mix-card">
      <div class="usage-mix-head">
        <div class="usage-mix-copy">
          <div class="service-brief-note">Usage Mix</div>
          <h3>近 ${windowLabel}调用构成</h3>
          <p class="desc">${descText}</p>
        </div>
      </div>
      <div class="usage-mix-toolbar">
        <div class="usage-mix-summary">
          <span>近 ${windowLabel}共 <b>${fmtNum(total)}</b> 次</span>
          ${deltaHtml}
          <span>${countLabel} <b>${fmtNum(countValue)}</b></span>
          <span>成功率 <b>${rate}%</b></span>
        </div>
        <div class="usage-mix-controls">${hoursToolbarHtml}${toolbarHtml}</div>
      </div>
      <div class="usage-mix-list${endpointMode ? ' is-endpoint' : (tokenMode ? ' is-token' : (keyMode ? ' is-key' : ''))}">${rows}</div>
    </section>`;
}

function renderUsageMixCard() {
  if (usageMixHours === 168) {
    renderUsageBreakdown(latestOverview?.breakdown, latestOverview?.breakdown_endpoints, latestOverview?.breakdown_tokens, latestOverview?.breakdown_keys);
    return;
  }
  if (latestUsageMix && Number(latestUsageMix.hours) === usageMixHours) {
    renderUsageBreakdown(latestUsageMix.breakdown, latestUsageMix.breakdown_endpoints, latestUsageMix.breakdown_tokens, latestUsageMix.breakdown_keys);
  }
}

async function refreshUsageMix() {
  if (!document.getElementById('breakdown-overview')) return;
  if (usageMixHours === 168) {
    latestUsageMix = null;
    renderUsageMixCard();
    return;
  }
  const generation = ++usageMixGeneration;
  const hours = usageMixHours;
  renderUsageMixCard();
  try {
    const payload = await api('GET', `/api/usage/mix?hours=${hours}`);
    if (generation !== usageMixGeneration || hours !== usageMixHours) return;
    latestUsageMix = payload;
    renderUsageMixCard();
  } catch (error) {
    if (generation !== usageMixGeneration || error.message === 'Unauthorized') return;
    showToast('读取调用构成失败，请重试。', 'error');
  }
}

function renderMysearchMixCard() {
  if (usageMixHours === 168) {
    renderMysearchBreakdown(latestMySearch?.breakdown);
    return;
  }
  if (latestMysearchMix && Number(latestMysearchMix.hours) === usageMixHours) {
    renderMysearchBreakdown(latestMysearchMix.breakdown);
  }
}

async function refreshMysearchMix() {
  if (!document.getElementById('breakdown-mysearch')) return;
  if (usageMixHours === 168) {
    latestMysearchMix = null;
    renderMysearchMixCard();
    return;
  }
  const generation = ++mysearchMixGeneration;
  const hours = usageMixHours;
  renderMysearchMixCard();
  try {
    const payload = await api('GET', `/api/usage/mix?hours=${hours}&scope=mysearch`);
    if (generation !== mysearchMixGeneration || hours !== usageMixHours) return;
    latestMysearchMix = payload;
    renderMysearchMixCard();
  } catch (error) {
    if (generation !== mysearchMixGeneration || error.message === 'Unauthorized') return;
    showToast('读取上游分布失败，请重试。', 'error');
  }
}

function setUsageMixHours(hours) {
  const next = Number(hours);
  if (!USAGE_MIX_HOURS_OPTIONS.includes(next) || next === usageMixHours) return;
  usageMixHours = next;
  try {
    localStorage.setItem(USAGE_MIX_HOURS_KEY, String(usageMixHours));
  } catch (error) {
    // localStorage 不可用时只保留本次会话选择。
  }
  refreshUsageMix();
  refreshMysearchMix();
}

function setUsageMixMode(mode) {
  if (!['service', 'endpoint', 'token', 'key'].includes(mode)) return;
  usageMixMode = mode;
  try {
    localStorage.setItem(USAGE_MIX_MODE_KEY, mode);
  } catch (error) {
    // localStorage 不可用时只保留本次会话选择。
  }
  if (latestOverview || latestUsageMix) renderUsageMixCard();
}

function renderMysearchBreakdown(payload) {
  const container = document.getElementById('breakdown-mysearch');
  if (!container) return;
  const windowLabel = formatUsageWindow(payload?.hours || 168);
  const rawItems = Array.isArray(payload?.items) ? payload.items : [];
  const items = rawItems
    .filter((item) => item && item.service)
    .map((item) => {
      const total = Math.max(0, Number(item.total) || 0);
      const success = Math.min(total, Math.max(0, Number(item.success) || 0));
      const p50 = Number(item.p50_ms);
      const p95 = Number(item.p95_ms);
      return {
        service: String(item.service),
        total, success, failed: total - success,
        p50: Number.isFinite(p50) && p50 > 0 ? p50 : null,
        p95: Number.isFinite(p95) && p95 > 0 ? p95 : null,
      };
    })
    .filter((item) => item.total > 0);
  const total = items.reduce((sum, item) => sum + item.total, 0);
  const hoursButtons = USAGE_MIX_HOURS_OPTIONS.map((value) => {
    const active = usageMixHours === value;
    const label = value === 24 ? '24 小时' : formatUsageWindow(value);
    return `<button type="button" class="mini-switch-btn${active ? ' is-active' : ''}" aria-pressed="${active}" onclick="setUsageMixHours(${value})">${label}</button>`;
  }).join('');
  const hoursToolbarHtml = `<div class="mini-switch trend-range usage-mix-hours" role="group" aria-label="上游分布时间范围">${hoursButtons}</div>`;
  const windowNote = usageMixHours === 168 ? '与下方最近调用使用同一时间窗口。' : '下方最近调用固定展示近 7 天。';
  if (!total) {
    container.innerHTML = `
      <section class="subcard usage-mix-card">
        <div class="usage-mix-head">
          <div class="usage-mix-copy">
            <div class="service-brief-note">Upstream Mix</div>
            <h3>近 ${windowLabel}上游分布</h3>
            <p class="desc">按上游服务汇总接入台通用 Token 的调用；有 MCP 调用后会在这里显示各工作台占比。</p>
          </div>
        </div>
        <div class="usage-mix-toolbar">
          <div class="usage-mix-summary"><span>近 ${windowLabel}共 <b>0</b> 次</span></div>
          ${hoursToolbarHtml}
        </div>
        <div class="trend-empty">近 ${windowLabel}暂无调用记录。</div>
      </section>`;
    return;
  }
  const orderOf = (service) => {
    const index = USAGE_MIX_ORDER.indexOf(service);
    return index === -1 ? USAGE_MIX_ORDER.length : index;
  };
  const sorted = [...items].sort((a, b) => (b.total - a.total) || (orderOf(a.service) - orderOf(b.service)) || a.service.localeCompare(b.service));
  const successTotal = items.reduce((sum, item) => sum + item.success, 0);
  const rate = Math.round((successTotal / total) * 100);
  const previousTotal = Math.max(0, Number(payload?.previous_total) || 0);
  let deltaHtml = '';
  if (previousTotal > 0) {
    const change = Math.round(((total - previousTotal) / previousTotal) * 100);
    const label = change === 0 ? '→ 持平' : `${change > 0 ? '↑' : '↓'} ${Math.abs(change)}%`;
    deltaHtml = `<span title="前 ${windowLabel}共 ${fmtNum(previousTotal)} 次">较前 ${windowLabel} <b>${label}</b></span>`;
  }
  const rows = sorted.map((item) => {
    const share = Math.round((item.total / total) * 100);
    const detailParts = [`成功 ${fmtNum(item.success)}`, `失败 ${fmtNum(item.failed)}`];
    if (item.p50) detailParts.push(`p50 ${fmtNum(item.p50)} ms`);
    if (item.p95) detailParts.push(`p95 ${fmtNum(item.p95)} ms`);
    detailParts.push(`成功率 ${formatSuccessRate(item.success, item.failed)}`);
    const meta = USAGE_MIX_META[item.service] || { label: item.service };
    return `<div class="usage-mix-row">
        <span class="usage-mix-name"><i class="usage-mix-dot" data-service="${escapeHtml(item.service)}" aria-hidden="true"></i>${escapeHtml(meta.label)}</span>
        <span class="usage-mix-track" aria-hidden="true"><i class="usage-mix-fill" style="width: ${Math.max(share, 1)}%"></i></span>
        <span class="usage-mix-value"><b>${fmtNum(item.total)}</b> 次 · ${share}%</span>
        <span class="usage-mix-detail">${detailParts.join(' · ')}</span>
        <span class="usage-mix-go" aria-hidden="true"></span>
      </div>`;
  }).join('');
  container.innerHTML = `
    <section class="subcard usage-mix-card">
      <div class="usage-mix-head">
        <div class="usage-mix-copy">
          <div class="service-brief-note">Upstream Mix</div>
          <h3>近 ${windowLabel}上游分布</h3>
          <p class="desc">按上游服务汇总接入台通用 Token 的调用，${windowNote}</p>
        </div>
      </div>
      <div class="usage-mix-toolbar">
        <div class="usage-mix-summary">
          <span>近 ${windowLabel}共 <b>${fmtNum(total)}</b> 次</span>
          ${deltaHtml}
          <span>有调用上游 <b>${fmtNum(items.length)}</b></span>
          <span>成功率 <b>${rate}%</b></span>
        </div>
        <div class="usage-mix-controls">${hoursToolbarHtml}</div>
      </div>
      <div class="usage-mix-list">${rows}</div>
    </section>`;
}

function renderUsageFailures(containerId, failureData, options = {}) {
  const container = document.getElementById(containerId);
  if (!container) return;
  const reasons = Array.isArray(failureData?.reasons) ? failureData.reasons : [];
  if (!reasons.length) {
    container.innerHTML = '';
    return;
  }
  const windowLabel = formatUsageWindow(failureData.hours || 168);
  const current = options.current || '';
  const logScope = options.current || (options.consoleLinks ? 'mysearch' : 'all');
  const latestAt = reasons.reduce((acc, item) => (item.last_at && item.last_at > acc ? item.last_at : acc), '');
  container.innerHTML = `
    <section class="subcard overview-failures-card">
      <div class="overview-failures-head">
        <div>
          <div class="service-brief-note">Recent Failures</div>
          <h3>近 ${windowLabel}失败原因</h3>
        </div>
        <div class="overview-failures-meta">
          <span class="overview-failures-total">共 ${fmtNum(failureData.total || 0)} 次失败</span>
          ${latestAt ? `<span class="overview-failures-latest">最近一次 ${escapeHtml(formatTime(latestAt))}</span>` : ''}
          <button type="button" class="overview-failures-logs" onclick="openUsageLogs({ service: '${escapeHtml(logScope)}', result: 'failed' })">失败日志</button>
        </div>
      </div>
      <div class="overview-failures-list">
        ${reasons.map((item) => {
          const service = String(item.service || '');
          const target = service === 'mysearch' ? 'social' : service;
          const label = service === 'mysearch' ? 'Social / X' : (USAGE_MIX_META[service]?.label || WORKSPACE_META[service]?.label || service || '未知');
          const content = `<span class="overview-failure-service">${escapeHtml(label)}</span>
            <span class="overview-failure-reason mono">${escapeHtml(item.reason || 'unknown')}</span>
            <span class="overview-failure-count">×${fmtNum(item.count)}</span>`;
          const titleAttr = item.last_at ? ` title="最近一次：${escapeHtml(formatTime(item.last_at))}"` : '';
          if (!WORKSPACE_META[target] || target === current) {
            const reasonValue = escapeHtml(JSON.stringify(String(item.reason || '')));
            return `<button type="button" class="overview-failure-chip"${titleAttr} onclick="openUsageLogs({ service: '${escapeHtml(logScope)}', result: 'failed', reason: ${reasonValue} })">${content}</button>`;
          }
          if (options.consoleLinks) return `<a class="overview-failure-chip" href="/#/${escapeHtml(target)}"${titleAttr}>${content}</a>`;
          return `<button type="button" class="overview-failure-chip"${titleAttr} onclick="setActiveService('${target}')">${content}</button>`;
        }).join('')}
      </div>
    </section>`;
}

function renderRecentUsage(service, recent) {
  const container = document.getElementById(`recent-usage-${service}`);
  if (!container) return;
  const rows = Array.isArray(recent?.rows) ? recent.rows : [];
  const windowLabel = formatUsageWindow(recent?.hours || 168);
  const exportService = service === 'overview' ? 'all' : service;
  const exportHref = `/api/usage/export.csv?days=7&service=${encodeURIComponent(exportService)}`;
  const headerActions = `<div class="recent-usage-actions">
            <button class="btn btn-soft btn-sm" type="button" onclick="openUsageLogs({ service: '${escapeHtml(exportService)}' })" title="在调用日志中查看当前范围的全部记录">全部日志</button>
            <a class="btn btn-soft btn-sm" href="${exportHref}" download title="导出近 7 天 usage_logs 明细（CSV，不含凭证）">导出 CSV</a>
            <button class="btn btn-soft btn-sm" type="button" onclick="openRequestDiagnostics()">请求诊断</button>
          </div>`;
  if (!rows.length) {
    container.innerHTML = `
      <section class="subcard recent-usage-card">
        <div class="recent-usage-head">
          <div class="recent-usage-copy">
            <div class="service-brief-note">Recent Calls</div>
            <h3>最近调用</h3>
            <p class="desc">近 ${windowLabel}内没有本地 usage_logs 记录；有代理调用后会在这里列出端点、结果、耗时与失败原因。</p>
          </div>
          ${headerActions}
        </div>
      </section>`;
    return;
  }
  // 窗口聚合（后端 summary）：总数/成功率与耗时 p50/p95 覆盖整个窗口，不受 rows 截断影响。
  const summary = recent?.summary && typeof recent.summary === 'object' ? recent.summary : null;
  const p95 = summary && typeof summary.p95_ms === 'number' && Number.isFinite(summary.p95_ms) ? summary.p95_ms : null;
  const body = rows.map((row) => {
    const ok = row.success === true || row.success === 1;
    const reason = row.failure_reason
      ? `<button type="button" class="usage-logs-cell-link" title="在调用日志中按此失败原因筛选" onclick="openUsageLogs({ service: '${escapeHtml(exportService)}', result: 'failed', reason: ${escapeHtml(JSON.stringify(String(row.failure_reason)))} })">${escapeHtml(row.failure_reason)}</button>`
      : '—';
    const status = !ok && row.upstream_status !== null && row.upstream_status !== undefined
      ? `<span class="recent-usage-http">HTTP ${escapeHtml(row.upstream_status)}</span>`
      : '';
    const latencyValue = typeof row.latency_ms === 'number' && Number.isFinite(row.latency_ms) ? row.latency_ms : null;
    const latency = latencyValue !== null ? `${fmtNum(latencyValue)} ms` : '—';
    const slow = latencyValue !== null && p95 !== null && p95 > 0 && latencyValue > p95;
    const slowBadge = slow
      ? ` <span class="recent-usage-slow" title="高于窗口 p95（${fmtNum(p95)} ms）">偏慢</span>`
      : '';
    const tokenText = row.token_name
      ? escapeHtml(row.token_name)
      : (row.token_id !== null && row.token_id !== undefined ? `#${escapeHtml(row.token_id)}` : '—');
    const tokenIdValue = row.token_id === null || row.token_id === undefined ? null : Number(row.token_id);
    const hasToken = tokenIdValue !== null && Number.isFinite(tokenIdValue);
    const token = hasToken
      ? `<button type="button" class="usage-logs-cell-link" title="在调用日志中按此 Token 筛选" onclick="openUsageLogs({ service: '${escapeHtml(exportService)}', tokenId: ${tokenIdValue} })">${tokenText}</button>`
      : tokenText;
    const endpoint = row.endpoint
      ? `<button type="button" class="usage-logs-cell-link" title="在调用日志中按此端点筛选" onclick="openUsageLogs({ service: '${escapeHtml(exportService)}', endpoint: ${escapeHtml(JSON.stringify(String(row.endpoint)))} })">${escapeHtml(row.endpoint)}</button>`
      : '—';
    const resultButton = `<button type="button" class="usage-logs-cell-link" title="在调用日志中按此结果筛选" onclick="openUsageLogs({ service: '${escapeHtml(exportService)}', result: '${ok ? 'success' : 'failed'}' })"><span class="recent-usage-status ${ok ? 'is-ok' : 'is-fail'}">${ok ? '成功' : '失败'}</span></button>`;
    return `<tr class="recent-usage-row ${ok ? 'is-ok' : 'is-fail'}">
      <td data-label="时间">${escapeHtml(formatTime(row.created_at))}</td>
      <td data-label="端点" class="mono">${endpoint}</td>
      <td data-label="结果">${resultButton}</td>
      <td data-label="耗时">${latency}${slowBadge}</td>
      <td data-label="失败原因">${reason}${status}</td>
      <td data-label="Token">${token}</td>
    </tr>`;
  }).join('');
  const summaryParts = [];
  let endpointHtml = '';
  if (summary) {
    summaryParts.push(`<span>近 ${windowLabel}共 <b>${fmtNum(summary.total || 0)}</b> 次</span>`);
    summaryParts.push(`<span>成功 <b>${fmtNum(summary.success || 0)}</b></span>`);
    summaryParts.push(`<span>失败 <b>${fmtNum(summary.failed || 0)}</b></span>`);
    const summaryRate = formatSuccessRate(summary.success, summary.failed);
    if (summaryRate) summaryParts.push(`<span>成功率 <b>${summaryRate}</b></span>`);
    if (typeof summary.p50_ms === 'number' && Number.isFinite(summary.p50_ms)) {
      summaryParts.push(`<span>p50 <b>${fmtNum(summary.p50_ms)}</b> ms</span>`);
    }
    if (typeof summary.p95_ms === 'number' && Number.isFinite(summary.p95_ms)) {
      summaryParts.push(`<span>p95 <b>${fmtNum(summary.p95_ms)}</b> ms</span>`);
    }
    const endpoints = Array.isArray(recent.top_endpoints)
      ? recent.top_endpoints.filter((item) => item && item.endpoint)
      : [];
    if (endpoints.length) {
      endpointHtml = `<div class="recent-usage-endpoints">${endpoints.map((item) => `<button type="button" class="recent-usage-endpoint" title="在调用日志中按此端点筛选" onclick="openUsageLogs({ service: '${escapeHtml(exportService)}', endpoint: ${escapeHtml(JSON.stringify(String(item.endpoint)))}, result: 'all' })"><span class="mono">${escapeHtml(item.endpoint)}</span><b>×${fmtNum(item.count)}</b></button>`).join('')}</div>`;
    }
  }
  const summaryHtml = summaryParts.length
    ? `<div class="recent-usage-summary"><div class="usage-trend-summary">${summaryParts.join('')}</div>${endpointHtml}</div>`
    : '';
  container.innerHTML = `
    <section class="subcard recent-usage-card">
      <div class="recent-usage-head">
        <div class="recent-usage-copy">
          <div class="service-brief-note">Recent Calls</div>
          <h3>最近调用</h3>
          <p class="desc">近 ${windowLabel}内最近 ${fmtNum(rows.length)} 条本地 usage_logs 记录（时间按本地时区显示）。</p>
        </div>
        ${headerActions}
      </div>
      ${summaryHtml}
      <div class="recent-usage-table-wrap">
        <table class="recent-usage-table">
          <colgroup>
            <col class="recent-col-time"><col class="recent-col-endpoint"><col class="recent-col-status">
            <col class="recent-col-latency"><col class="recent-col-reason"><col class="recent-col-token">
          </colgroup>
          <thead>
            <tr><th scope="col">时间</th><th scope="col">端点</th><th scope="col">结果</th><th scope="col">耗时</th><th scope="col">失败原因</th><th scope="col">Token</th></tr>
          </thead>
          <tbody>${body}</tbody>
        </table>
      </div>
    </section>`;
}

const USAGE_LOGS_PAGE_SIZE = 50;
const USAGE_LOGS_PAGE_SIZE_OPTIONS = [50, 100];
const USAGE_LOGS_HOURS_OPTIONS = [1, 24, 168, 720];
const USAGE_LOGS_MIN_MS_OPTIONS = [0, 500, 1000, 3000, 10000];
const USAGE_LOGS_SERVICE_VALUES = ['all', 'tavily', 'firecrawl', 'exa', 'social', 'mysearch'];
let usageLogsState = { hours: 168, service: 'all', result: 'all', reason: '', q: '', sort: 'newest', page: 1, pageSize: 50, tokenId: null, keyId: null, endpoint: '', date: '', dateTo: '', hour: '', month: '', minMs: 0 };
let usageLogsPages = 1;
let usageLogsGeneration = 0;

function usageLogsDefaultService() {
  if (PAGE_KIND === 'mysearch') return 'mysearch';
  return ['tavily', 'firecrawl', 'exa', 'social'].includes(activeService) ? activeService : 'all';
}

function usageLogsServiceLabel(service, endpoint) {
  if (service === 'mysearch' && endpoint === 'social/search') return 'Social / X';
  return USAGE_MIX_META[service]?.label || service || '未知';
}

function usageLogsTokenLabel(tokenId) {
  if (tokenId === null || tokenId === undefined) return '';
  const service = usageLogsState.service;
  const sources = [];
  if (service && service !== 'all' && service !== 'social' && service !== 'mysearch') {
    sources.push(latestServices?.[service]);
  }
  if (service === 'mysearch' || service === 'all' || service === 'social') {
    sources.push(latestMySearch);
  }
  if (service === 'all') {
    Object.keys(SERVICE_META || {}).forEach((name) => sources.push(latestServices?.[name]));
  }
  for (const payload of sources) {
    const token = (payload?.tokens || []).find((item) => Number(item.id) === Number(tokenId));
    if (token) return token.name || `#${token.id}`;
  }
  return `#${tokenId}`;
}

function usageLogsKeyLabel(keyId) {
  if (keyId === null || keyId === undefined) return '';
  const service = usageLogsState.service;
  const sources = [];
  if (service && service !== 'all' && service !== 'social' && service !== 'mysearch') {
    sources.push(latestServices?.[service]);
  }
  if (service === 'social') sources.push(latestSocial);
  if (service === 'all') {
    Object.keys(SERVICE_META || {}).forEach((name) => sources.push(latestServices?.[name]));
    sources.push(latestSocial);
  }
  for (const payload of sources) {
    const key = (payload?.keys || []).find((item) => Number(item.id) === Number(keyId));
    if (key) return String(key.email || key.key_masked || `#${key.id}`);
  }
  return `#${keyId}`;
}

function renderUsageLogsScope() {
  const container = document.getElementById('usage-logs-scope');
  if (!container) return;
  const chips = [];
  if (usageLogsState.tokenId !== null && usageLogsState.tokenId !== undefined) {
    chips.push(`<span class="usage-logs-scope-chip"><span class="mono">Token ${escapeHtml(usageLogsTokenLabel(usageLogsState.tokenId))}</span><button type="button" class="usage-logs-scope-remove" aria-label="移除 Token 过滤" onclick="clearUsageLogsScope('token')">×</button></span>`);
  }
  if (usageLogsState.keyId !== null && usageLogsState.keyId !== undefined) {
    chips.push(`<span class="usage-logs-scope-chip"><span class="mono">Key ${escapeHtml(usageLogsKeyLabel(usageLogsState.keyId))}</span><button type="button" class="usage-logs-scope-remove" aria-label="移除 Key 过滤" onclick="clearUsageLogsScope('key')">×</button></span>`);
  }
  if (usageLogsState.endpoint) {
    chips.push(`<span class="usage-logs-scope-chip"><span class="mono">端点 ${escapeHtml(usageLogsState.endpoint)}</span><button type="button" class="usage-logs-scope-remove" aria-label="移除端点过滤" onclick="clearUsageLogsScope('endpoint')">×</button></span>`);
  }
  if (usageLogsState.date) {
    const dateLabel = usageLogsState.dateTo
      ? `日期 ${usageLogsState.date} ~ ${usageLogsState.dateTo} UTC`
      : `日期 ${usageLogsState.date}`;
    chips.push(`<span class="usage-logs-scope-chip"><span class="mono">${escapeHtml(dateLabel)}</span><button type="button" class="usage-logs-scope-remove" aria-label="移除日期过滤" onclick="clearUsageLogsScope('date')">×</button></span>`);
  }
  if (usageLogsState.hour) {
    chips.push(`<span class="usage-logs-scope-chip"><span class="mono">小时 ${escapeHtml(usageLogsState.hour)} UTC</span><button type="button" class="usage-logs-scope-remove" aria-label="移除小时过滤" onclick="clearUsageLogsScope('hour')">×</button></span>`);
  }
  if (usageLogsState.month) {
    chips.push(`<span class="usage-logs-scope-chip"><span class="mono">月份 ${escapeHtml(usageLogsState.month)} UTC</span><button type="button" class="usage-logs-scope-remove" aria-label="移除月份过滤" onclick="clearUsageLogsScope('month')">×</button></span>`);
  }
  container.innerHTML = chips.join('');
  container.classList.toggle('hidden', chips.length === 0);
  const hoursSelect = document.getElementById('usage-logs-hours');
  if (hoursSelect) {
    hoursSelect.disabled = Boolean(usageLogsState.date || usageLogsState.dateTo || usageLogsState.hour || usageLogsState.month);
    hoursSelect.title = usageLogsState.hour
      ? '已按小时筛选，移除小时后恢复时间范围'
      : (usageLogsState.date
        ? '已按日期筛选，移除日期后恢复时间范围'
        : (usageLogsState.month ? '已按月份筛选，移除月份后恢复时间范围' : ''));
  }
  const dateInput = document.getElementById('usage-logs-date');
  if (dateInput) {
    dateInput.disabled = Boolean(usageLogsState.hour || usageLogsState.month);
    dateInput.title = usageLogsState.hour
      ? '已按小时筛选，移除小时后可改选日期'
      : (usageLogsState.month ? '已按月份筛选，移除月份后可改选日期' : '');
  }
  const dateToInput = document.getElementById('usage-logs-date-to');
  if (dateToInput) {
    dateToInput.disabled = Boolean(usageLogsState.hour || usageLogsState.month);
    dateToInput.title = usageLogsState.hour
      ? '已按小时筛选，移除小时后可改选结束日期'
      : (usageLogsState.month ? '已按月份筛选，移除月份后可改选结束日期' : '');
  }
  const monthInput = document.getElementById('usage-logs-month');
  if (monthInput) {
    monthInput.disabled = Boolean(usageLogsState.hour || usageLogsState.date || usageLogsState.dateTo);
    monthInput.title = usageLogsState.hour
      ? '已按小时筛选，移除小时后可改选月份'
      : (usageLogsState.date || usageLogsState.dateTo ? '已按日期筛选，移除日期后可改选月份' : '');
  }
}

function clearUsageLogsScope(kind) {
  if (kind === 'token') usageLogsState.tokenId = null;
  if (kind === 'key') usageLogsState.keyId = null;
  if (kind === 'endpoint') usageLogsState.endpoint = '';
  if (kind === 'date') {
    usageLogsState.date = '';
    usageLogsState.dateTo = '';
    const dateInput = document.getElementById('usage-logs-date');
    if (dateInput) dateInput.value = '';
    const dateToInput = document.getElementById('usage-logs-date-to');
    if (dateToInput) dateToInput.value = '';
  }
  if (kind === 'hour') usageLogsState.hour = '';
  if (kind === 'month') {
    usageLogsState.month = '';
    const monthInput = document.getElementById('usage-logs-month');
    if (monthInput) monthInput.value = '';
  }
  usageLogsState.page = 1;
  renderUsageLogsScope();
  loadUsageLogs();
}

function drillUsageLogsScope(kind, value) {
  if (kind === 'token') {
    const id = Number(value);
    if (!Number.isFinite(id)) return;
    usageLogsState.tokenId = id;
  } else if (kind === 'endpoint') {
    const endpoint = String(value || '').trim();
    if (!endpoint) return;
    usageLogsState.endpoint = endpoint;
  } else if (kind === 'key') {
    const id = Number(value);
    if (!Number.isInteger(id) || id <= 0) return;
    usageLogsState.keyId = id;
  } else if (kind === 'reason') {
    const reason = String(value || '').trim();
    if (!reason) return;
    usageLogsState.reason = reason;
    const select = document.getElementById('usage-logs-reason');
    if (select) select.value = reason;
  } else if (kind === 'result') {
    const result = String(value || '').trim();
    if (result !== 'success' && result !== 'failed') return;
    usageLogsState.result = result;
    const select = document.getElementById('usage-logs-result');
    if (select) select.value = result;
  } else if (kind === 'service') {
    const service = String(value || '').trim();
    if (!USAGE_LOGS_SERVICE_VALUES.includes(service) || service === 'all' || PAGE_KIND === 'mysearch') return;
    usageLogsState.service = service;
    const select = document.getElementById('usage-logs-service');
    if (select) select.value = service;
  } else {
    return;
  }
  usageLogsState.page = 1;
  renderUsageLogsScope();
  loadUsageLogs();
}

function resetUsageLogsFilters() {
  usageLogsState = {
    hours: 168,
    service: usageLogsDefaultService(),
    result: 'all',
    reason: '',
    q: '',
    sort: 'newest',
    page: 1,
    pageSize: USAGE_LOGS_PAGE_SIZE,
    tokenId: null,
    keyId: null,
    endpoint: '',
    date: '',
    dateTo: '',
    hour: '',
    month: '',
    minMs: 0,
  };
  const setValue = (id, value) => {
    const element = document.getElementById(id);
    if (element) element.value = value;
  };
  setValue('usage-logs-hours', String(usageLogsState.hours));
  setValue('usage-logs-service', usageLogsState.service);
  setValue('usage-logs-result', usageLogsState.result);
  setValue('usage-logs-reason', '');
  setValue('usage-logs-sort', usageLogsState.sort);
  setValue('usage-logs-page-size', String(usageLogsState.pageSize));
  setValue('usage-logs-min-ms', String(usageLogsState.minMs || 0));
  setValue('usage-logs-q', '');
  setValue('usage-logs-date', '');
  setValue('usage-logs-date-to', '');
  setValue('usage-logs-month', '');
  renderUsageLogsScope();
  loadUsageLogs();
}

function usageLogsQueryString() {
  const params = new URLSearchParams();
  params.set('hours', String(usageLogsState.hours));
  params.set('service', usageLogsState.service || 'all');
  params.set('result', usageLogsState.result || 'all');
  if (usageLogsState.reason) params.set('reason', usageLogsState.reason);
  if (usageLogsState.q) params.set('q', usageLogsState.q);
  params.set('sort', usageLogsState.sort || 'newest');
  if (usageLogsState.tokenId !== null && usageLogsState.tokenId !== undefined) {
    params.set('token_id', String(usageLogsState.tokenId));
  }
  if (usageLogsState.keyId !== null && usageLogsState.keyId !== undefined) {
    params.set('key_id', String(usageLogsState.keyId));
  }
  if (usageLogsState.endpoint) params.set('endpoint', usageLogsState.endpoint);
  if (usageLogsState.date) params.set('date', usageLogsState.date);
  if (usageLogsState.dateTo) params.set('date_to', usageLogsState.dateTo);
  if (usageLogsState.hour) params.set('hour', usageLogsState.hour);
  if (usageLogsState.month) params.set('month', usageLogsState.month);
  if (usageLogsState.minMs > 0) params.set('min_ms', String(usageLogsState.minMs));
  params.set('page', String(usageLogsState.page || 1));
  params.set('page_size', String(usageLogsState.pageSize || USAGE_LOGS_PAGE_SIZE));
  return params.toString();
}

function openUsageLogs(options = {}) {
  const shell = document.getElementById('usage-logs');
  if (!shell) return;
  if (shell.classList.contains('hidden')) rememberOverlayFocus('usage-logs');
  const requestedHours = Number(options.hours);
  const requestedPage = Math.floor(Number(options.page));
  const tokenId = options.tokenId === null || options.tokenId === undefined || Number.isNaN(Number(options.tokenId))
    ? null : Number(options.tokenId);
  const keyId = options.keyId === null || options.keyId === undefined || Number.isNaN(Number(options.keyId))
    ? null : Number(options.keyId);
  const rawHour = String(options.hour || '').trim();
  const parsedHour = /^\d{4}-\d{2}-\d{2}T\d{2}$/.test(rawHour) ? new Date(`${rawHour}:00:00Z`) : null;
  const hour = parsedHour && !Number.isNaN(parsedHour.getTime()) && parsedHour.toISOString().slice(0, 13) === rawHour ? rawHour : '';
  const rawDate = String(options.date || '').trim();
  const parsedDate = hour ? null : (/^\d{4}-\d{2}-\d{2}$/.test(rawDate) ? new Date(`${rawDate}T00:00:00Z`) : null);
  const date = parsedDate && !Number.isNaN(parsedDate.getTime()) && parsedDate.toISOString().slice(0, 10) === rawDate ? rawDate : '';
  const rawDateTo = String(options.dateTo || '').trim();
  const parsedDateTo = date ? (/^\d{4}-\d{2}-\d{2}$/.test(rawDateTo) ? new Date(`${rawDateTo}T00:00:00Z`) : null) : null;
  const dateTo = date && parsedDateTo && !Number.isNaN(parsedDateTo.getTime()) && parsedDateTo.toISOString().slice(0, 10) === rawDateTo && rawDateTo >= date ? rawDateTo : '';
  const rawMonth = String(options.month || '').trim();
  const parsedMonth = hour || date ? null : (/^\d{4}-\d{2}$/.test(rawMonth) ? new Date(`${rawMonth}-01T00:00:00Z`) : null);
  const month = parsedMonth && !Number.isNaN(parsedMonth.getTime()) && parsedMonth.toISOString().slice(0, 7) === rawMonth ? rawMonth : '';
  usageLogsState = {
    hours: USAGE_LOGS_HOURS_OPTIONS.includes(requestedHours) ? requestedHours : 168,
    service: options.service || usageLogsDefaultService(),
    result: options.result === 'failed' || options.result === 'success' ? options.result : 'all',
    reason: String(options.reason || '').trim(),
    q: options.q || '',
    sort: ['slowest', 'oldest', 'failed'].includes(options.sort) ? options.sort : 'newest',
    page: Number.isFinite(requestedPage) && requestedPage > 0 ? requestedPage : 1,
    pageSize: USAGE_LOGS_PAGE_SIZE_OPTIONS.includes(Number(options.pageSize)) ? Number(options.pageSize) : USAGE_LOGS_PAGE_SIZE,
    tokenId,
    keyId,
    endpoint: String(options.endpoint || '').trim(),
    date,
    dateTo,
    hour,
    month,
    minMs: USAGE_LOGS_MIN_MS_OPTIONS.includes(Number(options.minMs)) ? Number(options.minMs) : 0,
  };
  const serviceField = document.getElementById('usage-logs-service-field');
  if (serviceField) serviceField.classList.toggle('hidden', PAGE_KIND === 'mysearch');
  const setValue = (id, value) => {
    const element = document.getElementById(id);
    if (element) element.value = value;
  };
  setValue('usage-logs-hours', String(usageLogsState.hours));
  setValue('usage-logs-service', usageLogsState.service);
  setValue('usage-logs-result', usageLogsState.result);
  setValue('usage-logs-sort', usageLogsState.sort);
  setValue('usage-logs-q', usageLogsState.q);
  setValue('usage-logs-page-size', String(usageLogsState.pageSize));
  setValue('usage-logs-date', usageLogsState.date);
  setValue('usage-logs-date-to', usageLogsState.dateTo);
  setValue('usage-logs-month', usageLogsState.month);
  setValue('usage-logs-min-ms', String(usageLogsState.minMs || 0));
  const reasonSelect = document.getElementById('usage-logs-reason');
  if (reasonSelect) reasonSelect.value = usageLogsState.reason;
  renderUsageLogsScope();
  shell.classList.remove('hidden');
  syncOverlayState();
  focusOverlay('usage-logs');
  loadUsageLogs();
}

function closeUsageLogs() {
  usageLogsGeneration += 1;
  const shell = document.getElementById('usage-logs');
  if (shell) shell.classList.add('hidden');
  syncOverlayState();
  restoreOverlayFocus('usage-logs');
  restorePageHash();
}

// `/` 在顶层弹层（调用日志 / 请求诊断）中聚焦对应关键字输入框。
function focusOverlaySearch() {
  const overlayId = getTopOpenOverlayId();
  const targetId = overlayId === 'usage-logs' ? 'usage-logs-q' : (overlayId === 'detail-drawer' ? 'diagnostics-q' : '');
  if (!targetId) return false;
  const input = document.getElementById(targetId);
  if (!input) return false;
  input.focus();
  if (typeof input.select === 'function') input.select();
  return true;
}

function applyUsageLogsDateShortcut(offsetDays) {
  const value = utcDateString(Number.isFinite(Number(offsetDays)) ? Number(offsetDays) : 0);
  const dateInput = document.getElementById('usage-logs-date');
  if (dateInput) dateInput.value = value;
  const dateToInput = document.getElementById('usage-logs-date-to');
  if (dateToInput) dateToInput.value = '';
  usageLogsState.hour = '';
  applyUsageLogsFilters();
}

function applyUsageLogsFilters() {
  const read = (id, fallback) => document.getElementById(id)?.value ?? fallback;
  const hours = Number(read('usage-logs-hours', '168'));
  usageLogsState.hours = USAGE_LOGS_HOURS_OPTIONS.includes(hours) ? hours : 168;
  usageLogsState.service = PAGE_KIND === 'mysearch' ? 'mysearch' : read('usage-logs-service', 'all');
  usageLogsState.result = read('usage-logs-result', 'all');
  usageLogsState.reason = String(read('usage-logs-reason', '')).trim();
  const sortValue = read('usage-logs-sort', 'newest');
  usageLogsState.sort = ['slowest', 'oldest', 'failed'].includes(sortValue) ? sortValue : 'newest';
  usageLogsState.q = String(read('usage-logs-q', '')).trim();
  const pageSize = Number(read('usage-logs-page-size', String(USAGE_LOGS_PAGE_SIZE)));
  usageLogsState.pageSize = USAGE_LOGS_PAGE_SIZE_OPTIONS.includes(pageSize) ? pageSize : USAGE_LOGS_PAGE_SIZE;
  const rawDate = String(read('usage-logs-date', '')).trim();
  usageLogsState.date = /^\d{4}-\d{2}-\d{2}$/.test(rawDate) ? rawDate : '';
  const rawDateTo = String(read('usage-logs-date-to', '')).trim();
  let dateToValue = /^\d{4}-\d{2}-\d{2}$/.test(rawDateTo) ? rawDateTo : '';
  if (!usageLogsState.date || (dateToValue && dateToValue < usageLogsState.date)) {
    dateToValue = '';
    const dateToInput = document.getElementById('usage-logs-date-to');
    if (dateToInput && dateToInput.value) dateToInput.value = '';
  }
  usageLogsState.dateTo = dateToValue;
  const rawMonth = String(read('usage-logs-month', '')).trim();
  const monthValue = /^\d{4}-\d{2}$/.test(rawMonth) ? rawMonth : '';
  const monthAllowed = !usageLogsState.date && !usageLogsState.dateTo;
  usageLogsState.month = monthAllowed ? monthValue : '';
  if (!monthAllowed && rawMonth) {
    const monthInput = document.getElementById('usage-logs-month');
    if (monthInput) monthInput.value = '';
  }
  const minMsValue = Number(read('usage-logs-min-ms', '0'));
  usageLogsState.minMs = USAGE_LOGS_MIN_MS_OPTIONS.includes(minMsValue) ? minMsValue : 0;
  usageLogsState.page = 1;
  renderUsageLogsScope();
  loadUsageLogs();
}

function setUsageLogsPage(delta) {
  usageLogsState.page = Math.max(1, (usageLogsState.page || 1) + delta);
  loadUsageLogs();
}

function jumpUsageLogsPage(target) {
  const next = target === 'last' ? usageLogsPages : 1;
  if (!Number.isFinite(next) || next < 1) return;
  usageLogsState.page = Math.max(1, Math.floor(next));
  loadUsageLogs();
}

async function loadUsageLogs() {
  const generation = ++usageLogsGeneration;
  const body = document.getElementById('usage-logs-body');
  if (body) body.setAttribute('aria-busy', 'true');
  setStatus('usage-logs-status', '正在读取调用日志…');
  try {
    const payload = await api('GET', `/api/usage/logs?${usageLogsQueryString()}`);
    if (generation !== usageLogsGeneration) return;
    usageLogsState.page = Number(payload.page) || 1;
    renderUsageLogs(payload);
    renderUsageLogsReasons(payload.reasons);
    syncLogsHash();
    const total = Number(payload.total) || 0;
    let statusText = total > 0 ? `共 ${fmtNum(total)} 条记录` : '当前筛选没有记录。';
    if (total > 0) {
      const stats = [];
      if (typeof payload.success_count === 'number' && Number.isFinite(payload.success_count)
        && typeof payload.failed_count === 'number' && Number.isFinite(payload.failed_count)) {
        const successRate = Math.round((payload.success_count / total) * 100);
        stats.push(`成功率 ${successRate}%`, `成功 ${fmtNum(payload.success_count)}`, `失败 ${fmtNum(payload.failed_count)}`);
      }
      if (typeof payload.p50_ms === 'number' && Number.isFinite(payload.p50_ms)) stats.push(`p50 ${fmtNum(payload.p50_ms)} ms`);
      if (typeof payload.p95_ms === 'number' && Number.isFinite(payload.p95_ms)) stats.push(`p95 ${fmtNum(payload.p95_ms)} ms`);
      if (stats.length) statusText += ` · ${stats.join(' · ')}`;
      statusText += '。';
    }
    setStatus('usage-logs-status', statusText);
  } catch (error) {
    if (generation !== usageLogsGeneration || error.message === 'Unauthorized') return;
    setStatus('usage-logs-status', '读取调用日志失败，请重试。已有内容可能不是最新状态。', true);
  } finally {
    if (generation === usageLogsGeneration && body) body.setAttribute('aria-busy', 'false');
  }
}

function renderUsageLogsReasons(reasons) {
  const select = document.getElementById('usage-logs-reason');
  if (!select) return;
  const current = usageLogsState.reason || '';
  const items = Array.isArray(reasons) ? reasons : [];
  const options = ['<option value="">全部原因</option>'];
  const seen = new Set();
  items.forEach((item) => {
    const reason = String(item?.reason || '');
    if (!reason || seen.has(reason)) return;
    seen.add(reason);
    options.push(`<option value="${escapeHtml(reason)}">${escapeHtml(reason)} (${fmtNum(item.count || 0)})</option>`);
  });
  if (current && !seen.has(current)) {
    options.push(`<option value="${escapeHtml(current)}">${escapeHtml(current)}</option>`);
  }
  select.innerHTML = options.join('');
  select.value = current;
}

function toggleUsageLogDetail(id) {
  const detail = document.getElementById(`usage-log-detail-${id}`);
  if (!detail) return;
  const expand = Boolean(detail.hidden);
  detail.hidden = !expand;
  const button = document.getElementById(`usage-log-toggle-${id}`);
  if (button) button.setAttribute('aria-expanded', expand ? 'true' : 'false');
}

function renderUsageLogs(payload) {
  const body = document.getElementById('usage-logs-body');
  if (!body) return;
  const rows = Array.isArray(payload?.rows) ? payload.rows : [];
  const total = Number(payload?.total) || 0;
  const page = Math.max(1, Number(payload?.page) || 1);
  const pages = Math.max(1, Number(payload?.pages) || 1);
  usageLogsPages = pages;
  const summary = document.getElementById('usage-logs-summary');
  if (summary) summary.textContent = `共 ${fmtNum(total)} 条 · 每页 ${fmtNum(payload?.page_size || USAGE_LOGS_PAGE_SIZE)} 条`;
  const pageLabel = document.getElementById('usage-logs-page-label');
  if (pageLabel) pageLabel.textContent = `第 ${fmtNum(page)} / ${fmtNum(pages)} 页`;
  const first = document.getElementById('usage-logs-first');
  const prev = document.getElementById('usage-logs-prev');
  const next = document.getElementById('usage-logs-next');
  const last = document.getElementById('usage-logs-last');
  if (first) first.disabled = page <= 1;
  if (prev) prev.disabled = page <= 1;
  if (next) next.disabled = page >= pages;
  if (last) last.disabled = page >= pages;
  const exportLink = document.getElementById('usage-logs-export');
  if (exportLink) {
    const hours = Number(payload?.hours) || 168;
    const days = hours >= 720 ? 30 : hours >= 168 ? 7 : 1;
    const exportParams = new URLSearchParams();
    exportParams.set('days', String(days));
    exportParams.set('service', payload?.service || 'all');
    if (payload?.result && payload.result !== 'all') exportParams.set('result', payload.result);
    if (payload?.reason) exportParams.set('reason', payload.reason);
    if (payload?.q) exportParams.set('q', payload.q);
    if (payload?.token_id !== null && payload?.token_id !== undefined) exportParams.set('token_id', String(payload.token_id));
    if (payload?.endpoint) exportParams.set('endpoint', payload.endpoint);
    if (payload?.date) exportParams.set('date', payload.date);
    if (payload?.date_to) exportParams.set('date_to', payload.date_to);
    if (payload?.hour) exportParams.set('hour', payload.hour);
    if (payload?.month) exportParams.set('month', payload.month);
    if (payload?.min_ms) exportParams.set('min_ms', String(payload.min_ms));
    if (payload?.key_id !== null && payload?.key_id !== undefined) exportParams.set('key_id', String(payload.key_id));
    exportLink.href = `/api/usage/export.csv?${exportParams.toString()}`;
  }
  if (!rows.length) {
    body.innerHTML = '<div class="usage-logs-empty"><p>当前筛选条件下没有调用记录；可以放宽时间范围、结果或搜索词。</p><button type="button" class="btn btn-soft btn-sm empty-state-cta" onclick="resetUsageLogsFilters()">重置筛选</button></div>';
    return;
  }
  const p95 = typeof payload?.p95_ms === 'number' && Number.isFinite(payload.p95_ms) ? payload.p95_ms : null;
  const tableRows = rows.map((row) => {
    const ok = row.success === true || row.success === 1;
    const reason = row.failure_reason
      ? `<button type="button" class="usage-logs-cell-link" title="按此失败原因筛选" onclick="drillUsageLogsScope('reason', ${escapeHtml(JSON.stringify(String(row.failure_reason)))})">${escapeHtml(row.failure_reason)}</button>`
      : '—';
    const status = !ok && row.upstream_status !== null && row.upstream_status !== undefined
      ? `<span class="recent-usage-http">HTTP ${escapeHtml(row.upstream_status)}</span>`
      : '';
    const latencyValue = typeof row.latency_ms === 'number' && Number.isFinite(row.latency_ms) ? row.latency_ms : null;
    const latency = latencyValue !== null ? `${fmtNum(latencyValue)} ms` : '—';
    const slowBadge = latencyValue !== null && p95 !== null && p95 > 0 && latencyValue > p95
      ? ` <span class="recent-usage-slow" title="高于窗口 p95（${fmtNum(p95)} ms）">偏慢</span>`
      : '';
    const tokenIdValue = row.token_id === null || row.token_id === undefined ? null : Number(row.token_id);
    const hasToken = tokenIdValue !== null && Number.isFinite(tokenIdValue);
    const tokenText = row.token_name
      ? escapeHtml(row.token_name)
      : (hasToken ? `#${escapeHtml(tokenIdValue)}` : '—');
    const token = hasToken
      ? `<button type="button" class="usage-logs-cell-link" title="按此 Token 筛选" onclick="drillUsageLogsScope('token', ${tokenIdValue})">${tokenText}</button>`
      : tokenText;
    const endpoint = row.endpoint
      ? `<button type="button" class="usage-logs-cell-link mono" title="按此端点筛选" onclick="drillUsageLogsScope('endpoint', ${escapeHtml(JSON.stringify(String(row.endpoint)))})">${escapeHtml(row.endpoint)}</button>`
      : '—';
    const resultButton = `<button type="button" class="usage-logs-cell-link" title="按此结果筛选" onclick="drillUsageLogsScope('result', '${ok ? 'success' : 'failed'}')"><span class="recent-usage-status ${ok ? 'is-ok' : 'is-fail'}">${ok ? '成功' : '失败'}</span></button>`;
    const rowService = String(row.service || '');
    const serviceValue = rowService === 'mysearch' && row.endpoint === 'social/search' ? 'social' : rowService;
    const serviceLabel = escapeHtml(usageLogsServiceLabel(rowService, row.endpoint || ''));
    const serviceCell = PAGE_KIND !== 'mysearch' && USAGE_LOGS_SERVICE_VALUES.includes(serviceValue) && serviceValue !== 'all'
      ? `<button type="button" class="usage-logs-cell-link" title="按此服务筛选" onclick="drillUsageLogsScope('service', '${escapeHtml(serviceValue)}')">${serviceLabel}</button>`
      : serviceLabel;
    const rowId = escapeHtml(String(row.id));
    const numericId = Number(row.id);
    const timeButton = `<button type="button" class="usage-logs-cell-link usage-log-time-toggle" id="usage-log-toggle-${rowId}" aria-expanded="false" aria-controls="usage-log-detail-${rowId}" title="展开日志详情" onclick="toggleUsageLogDetail(${Number.isFinite(numericId) ? numericId : 0})">${escapeHtml(formatTime(row.created_at))}<span class="usage-log-caret" aria-hidden="true">▸</span></button>`;
    const tokenDetail = hasToken
      ? `<button type="button" class="usage-logs-cell-link" title="按此 Token 筛选" onclick="drillUsageLogsScope('token', ${tokenIdValue})">${row.token_name ? `${escapeHtml(row.token_name)} #${escapeHtml(tokenIdValue)}` : `#${escapeHtml(tokenIdValue)}`}</button>`
      : '—';
    const upstreamDetail = row.upstream_status !== null && row.upstream_status !== undefined ? `HTTP ${escapeHtml(row.upstream_status)}` : '—';
    const reasonDetail = row.failure_reason ? escapeHtml(row.failure_reason) : '—';
    const keyIdValue = row.key_id === null || row.key_id === undefined ? null : Number(row.key_id);
    const hasKey = keyIdValue !== null && Number.isInteger(keyIdValue) && keyIdValue > 0;
    const keyLabel = hasKey ? usageLogsKeyLabel(keyIdValue) : '';
    const keyDetail = hasKey
      ? `<button type="button" class="usage-logs-cell-link" title="按此 API Key 筛选" onclick="drillUsageLogsScope('key', ${keyIdValue})">${escapeHtml(keyLabel)}</button>`
      : '—';
    const summaryParts = [
      `#${row.id}`,
      String(row.created_at || ''),
      usageLogsServiceLabel(rowService, row.endpoint || ''),
      String(row.endpoint || ''),
      ok ? '成功' : '失败',
      latencyValue !== null ? `${latencyValue} ms` : '耗时未知',
    ];
    if (row.upstream_status !== null && row.upstream_status !== undefined) summaryParts.push(`HTTP ${row.upstream_status}`);
    if (row.failure_reason) summaryParts.push(String(row.failure_reason));
    if (hasToken) summaryParts.push(`token=${row.token_name ? `${row.token_name}#${tokenIdValue}` : `#${tokenIdValue}`}`);
    if (hasKey) summaryParts.push(`key=${keyLabel}`);
    const summaryText = summaryParts.join(' · ');
    const detailRow = `<tr class="usage-logs-detail-row" id="usage-log-detail-${rowId}" hidden>
      <td colspan="7">
        <div class="usage-logs-detail-grid">
          <div class="usage-logs-detail-item"><span class="label">日志 ID</span><span class="value mono">#${rowId}</span></div>
          <div class="usage-logs-detail-item"><span class="label">UTC 时间</span><span class="value mono">${escapeHtml(row.created_at || '—')}</span></div>
          <div class="usage-logs-detail-item"><span class="label">服务</span><span class="value">${serviceLabel}</span></div>
          <div class="usage-logs-detail-item"><span class="label">端点</span><span class="value mono">${row.endpoint ? escapeHtml(row.endpoint) : '—'}</span></div>
          <div class="usage-logs-detail-item"><span class="label">结果</span><span class="value">${ok ? '成功' : '失败'}</span></div>
          <div class="usage-logs-detail-item"><span class="label">耗时</span><span class="value">${latency}</span></div>
          <div class="usage-logs-detail-item"><span class="label">上游状态</span><span class="value mono">${upstreamDetail}</span></div>
          <div class="usage-logs-detail-item"><span class="label">失败原因</span><span class="value mono">${reasonDetail}</span></div>
          <div class="usage-logs-detail-item"><span class="label">Token</span><span class="value">${tokenDetail}</span></div>
          <div class="usage-logs-detail-item"><span class="label">API Key</span><span class="value mono">${keyDetail}</span></div>
        </div>
        <div class="usage-logs-detail-actions"><button type="button" class="btn btn-soft btn-sm usage-logs-detail-copy" onclick="copyText(${escapeHtml(JSON.stringify(summaryText))}, this)">复制摘要</button></div>
      </td>
    </tr>`;
    return `<tr class="recent-usage-row usage-logs-row ${ok ? 'is-ok' : 'is-fail'}">
      <td data-label="时间">${timeButton}</td>
      <td data-label="服务">${serviceCell}</td>
      <td data-label="端点" class="mono">${endpoint}</td>
      <td data-label="结果">${resultButton}</td>
      <td data-label="耗时">${latency}${slowBadge}</td>
      <td data-label="失败原因">${reason}${status}</td>
      <td data-label="Token">${token}</td>
    </tr>${detailRow}`;
  }).join('');
  body.innerHTML = `<div class="recent-usage-table-wrap">
    <table class="recent-usage-table usage-logs-table">
      <colgroup>
        <col class="usage-logs-col-time"><col class="usage-logs-col-service"><col class="usage-logs-col-endpoint">
        <col class="usage-logs-col-status"><col class="usage-logs-col-latency"><col class="usage-logs-col-reason">
        <col class="usage-logs-col-token">
      </colgroup>
      <thead>
        <tr><th scope="col">时间</th><th scope="col">服务</th><th scope="col">端点</th><th scope="col">结果</th><th scope="col">耗时</th><th scope="col">失败原因</th><th scope="col">Token</th></tr>
      </thead>
      <tbody>${tableRows}</tbody>
    </table>
  </div>`;
}

function renderOverview(service, payload) {
  renderUsageTrend(service, payload);
  const overview = payload.overview || {};
  const quota = payload.real_quota || {};
  const monthRate = formatSuccessRate(overview.month_success, overview.month_failed);
  const todayRate = formatSuccessRate(overview.today_success, overview.today_failed);
  const todayRateOnclick = Number(overview.today_failed || 0) > 0
    ? `openUsageLogs({ service: '${service}', date: utcDateString(0), result: 'failed' })`
    : `openUsageLogs({ service: '${service}', date: utcDateString(0) })`;
  const tavilyUpstream = service === 'tavily' ? getTavilyUpstreamSummary(payload) : null;

  if (service === 'exa') {
    const todayCount = Number(overview.today_count || 0);
    const todaySuccess = Number(overview.today_success || 0);
    const todayFailed = Number(overview.today_failed || 0);
    const successRate = todayCount ? `${Math.round((todaySuccess / todayCount) * 100)}%` : '暂无';
    const successRateOnclick = todayFailed > 0
      ? `openUsageLogs({ service: '${service}', date: utcDateString(0), result: 'failed' })`
      : `openUsageLogs({ service: '${service}', date: utcDateString(0) })`;

    const overviewEl = document.getElementById(`overview-${service}`);
    overviewEl.innerHTML = `
      <button type="button" class="stat-box stat-box-primary stat-box-action" onclick="openUsageLogs({ service: '${service}', date: utcDateString(0) })" title="查看今日（UTC）代理调用日志">
        <div class="label">今日代理调用</div>
        <div class="value">${fmtNum(overview.today_count || 0)}</div>
        <div class="hint">成功 ${fmtNum(overview.today_success || 0)} / 失败 ${fmtNum(overview.today_failed || 0)}</div>
      </button>
      <button type="button" class="stat-box stat-box-action" onclick="setWorkspaceTab('exa', 'keys')" title="打开 API Key 池">
        <div class="label">Key 池状态</div>
        <div class="value">${fmtNum(payload.keys_active || 0)} <span class="muted">/ ${fmtNum(payload.keys_total || 0)}</span></div>
        <div class="hint">活跃 / 总数</div>
      </button>
      <button type="button" class="stat-box stat-box-action" onclick="setWorkspaceTab('exa', 'tokens')" title="打开 Token 池">
        <div class="label">Token 池状态</div>
        <div class="value">${fmtNum((payload.tokens || []).length)}</div>
        <div class="hint">Exa 独立代理 Token 池</div>
      </button>
      <div class="stat-box">
        <div class="label">实时额度</div>
        <div class="value">暂时无法查询</div>
        <div class="hint">控制台当前只统计 Exa 代理调用</div>
      </div>
      <button type="button" class="stat-box stat-box-action" onclick="openUsageLogs({ service: '${service}', month: utcMonthString() })" title="查看本月（UTC）代理调用日志">
        <div class="label">本月代理调用</div>
        <div class="value">${fmtNum(overview.month_count || 0)}</div>
        <div class="hint">成功 ${fmtNum(overview.month_success || 0)} / 失败 ${fmtNum(overview.month_failed || 0)}${monthRate ? ` · 成功率 ${monthRate}` : ''}</div>
      </button>
      <button type="button" class="stat-box stat-box-action" onclick="${successRateOnclick}" title="${todayFailed > 0 ? '查看今日（UTC）失败调用日志' : '查看今日（UTC）代理调用日志'}">
        <div class="label">今日成功率</div>
        <div class="value">${successRate}</div>
        <div class="hint">${payload.usage_sync?.detail || 'Exa 实时额度暂时无法查询，后续如果接入官方读取会补充显示。'}</div>
      </button>
    `;
    // r5 P2-11: 数字滚动微动效（reduced-motion 时跳过）
    animateNumericChildren(overviewEl);
    return;
  }

  if (service === 'tavily' && payload.routing?.effective_mode === 'upstream') {
    const upstreamAvailable = Boolean(tavilyUpstream?.available);
    const upstreamRemainStyle = upstreamAvailable && tavilyUpstream.totalQuotaLimit > 0
      ? (tavilyUpstream.totalQuotaRemaining / tavilyUpstream.totalQuotaLimit <= 0.1
        ? 'color: var(--danger)'
        : tavilyUpstream.totalQuotaRemaining / tavilyUpstream.totalQuotaLimit <= 0.3
          ? 'color: var(--warn)'
          : 'color: var(--ok)')
      : '';
    document.getElementById(`overview-${service}`).innerHTML = `
      <div class="stat-box stat-box-primary">
        <div class="label">上游剩余额度</div>
        <div class="value" style="${upstreamRemainStyle}">${upstreamAvailable ? fmtNum(tavilyUpstream.totalQuotaRemaining) : '未读取到'}</div>
        <div class="hint">${upstreamAvailable ? `上限 ${fmtNum(tavilyUpstream.totalQuotaLimit)} · 来自 ${escapeHtml(tavilyUpstream.sourceLabel || 'Hikari 公共摘要')}` : '当前仍可继续使用本地池作为回退库存。'}</div>
      </div>
      <div class="stat-box">
        <div class="label">上游 Key 状态</div>
        <div class="value">${upstreamAvailable ? `${fmtNum(tavilyUpstream.activeKeys)} <span class="muted">/ ${fmtNum(tavilyUpstream.totalKeys)}</span>` : '未读取到'}</div>
        <div class="hint">${upstreamAvailable ? `耗尽 ${fmtNum(tavilyUpstream.exhaustedKeys)} · 隔离 ${fmtNum(tavilyUpstream.quarantinedKeys)} · ${escapeHtml(tavilyUpstream.sourceLabel || 'Hikari 公共摘要')}` : escapeHtml(tavilyUpstream?.detail || '当前上游没有提供公开摘要接口。')}</div>
      </div>
      <div class="stat-box">
        <div class="label">上游累计请求</div>
        <div class="value">${upstreamAvailable ? fmtNum(tavilyUpstream.totalRequests) : '未读取到'}</div>
        <div class="hint">${upstreamAvailable ? `成功 ${fmtNum(tavilyUpstream.successCount)} · 错误 ${fmtNum(tavilyUpstream.errorCount)} · 配额耗尽 ${fmtNum(tavilyUpstream.quotaExhaustedCount)}${tavilyUpstream.adminConfigured && !tavilyUpstream.adminConnected && tavilyUpstream.adminDetail ? ` · admin: ${escapeHtml(tavilyUpstream.adminDetail)}` : ''}` : '当前只确认了 Gateway 可转发，未拿到上游请求统计。'}</div>
      </div>
      <button type="button" class="stat-box stat-box-action" onclick="openUsageLogs({ service: '${service}', date: utcDateString(0) })" title="查看今日（UTC）代理调用日志">
        <div class="label">今日代理调用</div>
        <div class="value">${fmtNum(overview.today_count || 0)}</div>
        <div class="hint">成功 ${fmtNum(overview.today_success || 0)} / 失败 ${fmtNum(overview.today_failed || 0)}</div>
      </button>
      <button type="button" class="stat-box stat-box-action" onclick="openUsageLogs({ service: '${service}', month: utcMonthString() })" title="查看本月（UTC）代理调用日志">
        <div class="label">本月代理调用</div>
        <div class="value">${fmtNum(overview.month_count || 0)}</div>
        <div class="hint">成功 ${fmtNum(overview.month_success || 0)} / 失败 ${fmtNum(overview.month_failed || 0)}${monthRate ? ` · 成功率 ${monthRate}` : ''}</div>
      </button>
      <button type="button" class="stat-box stat-box-action" onclick="${todayRateOnclick}" title="${Number(overview.today_failed || 0) > 0 ? '查看今日（UTC）失败调用日志' : '查看今日（UTC）代理调用日志'}">
        <div class="label">今日成功率</div>
        <div class="value">${todayRate || '暂无'}</div>
        <div class="hint">成功 ${fmtNum(overview.today_success || 0)} / 失败 ${fmtNum(overview.today_failed || 0)}</div>
      </button>
      <button type="button" class="stat-box stat-box-action" onclick="setWorkspaceTab('tavily', 'keys')" title="打开本地回退 Key 池">
        <div class="label">本地回退 Key</div>
        <div class="value">${fmtNum(payload.keys_active || 0)} <span class="muted">/ ${fmtNum(payload.keys_total || 0)}</span></div>
        <div class="hint">这些 Key 在 Tavily upstream 模式下不参与转发，只作为回退库存保留。</div>
      </button>
      <div class="stat-box">
        <div class="label">工作模式</div>
        <div class="value">${escapeHtml(tavilyModeLabel(payload.routing?.effective_mode || 'upstream'))}</div>
        <div class="hint">${escapeHtml(tavilyModeSourceLabel(payload.routing?.mode_source || 'auto_pending'))}</div>
      </div>
    `;
    return;
  }

  const totalLimit = Number(quota.total_limit || 0);
  const totalUsed = Number(quota.total_used || 0);
  const totalRemaining = Number(quota.total_remaining || 0);
  const remainStyle = totalLimit && totalUsed / totalLimit >= 0.9
    ? 'color: var(--danger)'
    : totalLimit && totalUsed / totalLimit >= 0.7
      ? 'color: var(--warn)'
      : 'color: var(--ok)';

  document.getElementById(`overview-${service}`).innerHTML = `
    <div class="stat-box stat-box-primary">
      <div class="label">真实剩余</div>
      <div class="value" style="${remainStyle}">${fmtNum(totalRemaining)}</div>
      <div class="hint">${quotaBar(totalUsed, totalLimit) || '尚未获得完整上限信息'}</div>
    </div>
    <div class="stat-box">
      <div class="label">真实总额度</div>
      <div class="value">${fmtNum(totalLimit)}</div>
      <div class="hint">${SERVICE_META[service].quotaSource}</div>
    </div>
    <div class="stat-box">
      <div class="label">真实已用</div>
      <div class="value">${fmtNum(totalUsed)}</div>
      <div class="hint">按已同步 Key 汇总</div>
    </div>
    <button type="button" class="stat-box stat-box-action" onclick="setWorkspaceTab('${service}', 'keys')" title="打开 API Key 池">
      <div class="label">Key 池状态</div>
      <div class="value">${fmtNum(payload.keys_active || 0)} <span class="muted">/ ${fmtNum(payload.keys_total || 0)}</span></div>
      <div class="hint">活跃 / 总数</div>
    </button>
    <button type="button" class="stat-box stat-box-action" onclick="openUsageLogs({ service: '${service}', date: utcDateString(0) })" title="查看今日（UTC）代理调用日志">
      <div class="label">今日代理调用</div>
      <div class="value">${fmtNum(overview.today_count || 0)}</div>
      <div class="hint">成功 ${fmtNum(overview.today_success || 0)} / 失败 ${fmtNum(overview.today_failed || 0)}</div>
    </button>
    <button type="button" class="stat-box stat-box-action" onclick="openUsageLogs({ service: '${service}', month: utcMonthString() })" title="查看本月（UTC）代理调用日志">
      <div class="label">本月代理调用</div>
      <div class="value">${fmtNum(overview.month_count || 0)}</div>
      <div class="hint">成功 ${fmtNum(overview.month_success || 0)} / 失败 ${fmtNum(overview.month_failed || 0)}${monthRate ? ` · 成功率 ${monthRate}` : ''}</div>
    </button>
    <button type="button" class="stat-box stat-box-action" onclick="${todayRateOnclick}" title="${Number(overview.today_failed || 0) > 0 ? '查看今日（UTC）失败调用日志' : '查看今日（UTC）代理调用日志'}">
      <div class="label">今日成功率</div>
      <div class="value">${todayRate || '暂无'}</div>
      <div class="hint">成功 ${fmtNum(overview.today_success || 0)} / 失败 ${fmtNum(overview.today_failed || 0)}</div>
    </button>
  `;
}

function renderSocialWorkspace(social) {
  renderUsageTrend('social', social);
  renderUsageHeatmap('social', social);
  renderUsageFailures('failures-social', social?.failures, { current: 'social' });
  renderRecentUsage('social', social?.recent_usage);
  const stats = social?.stats || {};
  const isV3Admin = social?.admin_api_version === 'v3' || stats.schema === 'grok2api_v3_accounts';
  const socialState = getSocialUpstreamState(social || {});
  const mode = socialModeLabel(social?.mode || 'local');
  const source = socialTokenSourceLabel(social?.token_source || '');
  const keyScopeLabel = social?.mode === 'local' ? '本地 key' : '上游 key';
  const syncLine = socialState.level === 'full'
    ? (isV3Admin ? [
      mode,
      `账号 ${fmtNum(stats.account_available || 0)} / ${fmtNum(stats.account_total || 0)}`,
      `24h 请求 ${fmtNum(stats.requests_24h || 0)}`,
      `历史请求 ${fmtNum(stats.total_calls || 0)}`,
    ] : [
      mode,
      `Token ${fmtNum(stats.token_total || 0)}`,
      `Chat ${fmtNum(stats.chat_remaining || 0)}`,
      `总调用 ${fmtNum(stats.total_calls || 0)}`,
    ]).join(' · ')
    : [
      mode,
      `${keyScopeLabel} ${fmtNum(socialState.upstreamAvailableKeyCount)} 可调度 / ${fmtNum(socialState.upstreamApiKeyCount)} 总数`,
      `客户端 token ${fmtNum(socialState.acceptedTokenCount)}`,
      socialState.canProxySearch
        ? '已可转发搜索'
        : (isSocialModelCoolingDown(socialState) ? '上游模型额度冷却中' : '待补鉴权'),
    ].join(' · ');

  const syncMeta = document.getElementById('sync-meta-social');
  if (syncMeta) {
    syncMeta.textContent = social?.error ? `${syncLine} · 最近错误 ${social.error}` : syncLine;
  }

  if (socialState.level !== 'full') {
    document.getElementById('overview-social').innerHTML = `
      <div class="stat-box">
        <div class="label">工作模式</div>
        <div class="value">${escapeHtml(mode)}</div>
        <div class="hint">当前 Social / X 工作台的路由状态</div>
      </div>
      <div class="stat-box">
        <div class="label">可调度 ${social?.mode === 'local' ? '本地 Key' : '上游 Key'}</div>
        <div class="value">${fmtNum(socialState.upstreamAvailableKeyCount)} <span class="muted">/ ${fmtNum(socialState.upstreamApiKeyCount)}</span></div>
        <div class="hint">隔离 ${fmtNum(socialState.upstreamUnavailableKeyCount)}；429 自动冷却，额度或鉴权失败需手工替换</div>
      </div>
      <div class="stat-box">
        <div class="label">客户端 Token 数</div>
        <div class="value">${fmtNum(socialState.acceptedTokenCount)}</div>
        <div class="hint">可被 /social/search 接受的客户端 token 数量</div>
      </div>
      <div class="stat-box">
        <div class="label">Token 来源</div>
        <div class="value">${escapeHtml(source)}</div>
        <div class="hint">${escapeHtml(socialState.detail || '当前只有基础接线可视化，完整 token 统计需要后台 tokens 面板。')}</div>
      </div>
    `;
    return;
  }

  if (isV3Admin) {
    document.getElementById('overview-social').innerHTML = `
      <div class="stat-box">
        <div class="label">工作模式</div>
        <div class="value">${escapeHtml(mode)}</div>
        <div class="hint">v3 管理统计与 g2a_ 推理凭据相互独立</div>
      </div>
      <div class="stat-box">
        <div class="label">账号可用 / 总数</div>
        <div class="value">${fmtNum(stats.account_available || 0)} <span class="muted">/ ${fmtNum(stats.account_total || 0)}</span></div>
        <div class="hint">恢复中 ${fmtNum(stats.account_recovering || 0)} · 需处理 ${fmtNum(stats.account_attention || 0)}</div>
      </div>
      <div class="stat-box">
        <div class="label">24h 请求</div>
        <div class="value">${fmtNum(stats.requests_24h || 0)}</div>
        <div class="hint">成功 ${fmtNum(stats.successful_requests_24h || 0)} · 失败 ${fmtNum(stats.failed_requests_24h || 0)}</div>
      </div>
      <div class="stat-box">
        <div class="label">鉴权分工</div>
        <div class="value">v3 管理员会话</div>
        <div class="hint">推理仍使用 ${escapeHtml(source)}</div>
      </div>
    `;
    return;
  }

  document.getElementById('overview-social').innerHTML = `
    <div class="stat-box">
      <div class="label">工作模式</div>
      <div class="value">${escapeHtml(mode)}</div>
      <div class="hint">当前 Social / X 工作台的路由状态</div>
    </div>
    <div class="stat-box">
      <div class="label">Token 正常 / 总数</div>
      <div class="value">${fmtNum(stats.token_normal || 0)} <span class="muted">/ ${fmtNum(stats.token_total || 0)}</span></div>
      <div class="hint">兼容上游 token 池实时汇总</div>
    </div>
    <div class="stat-box">
      <div class="label">Chat 剩余</div>
      <div class="value">${fmtNum(stats.chat_remaining || 0)}</div>
      <div class="hint">Image ${fmtNum(stats.image_remaining || 0)} · Video ${stats.video_remaining === null ? '无法统计' : fmtNum(stats.video_remaining)}</div>
    </div>
    <div class="stat-box">
      <div class="label">Token 来源</div>
      <div class="value">${escapeHtml(source)}</div>
      <div class="hint">${social?.mode === 'local' ? '当前只使用本地 Key 池' : (social?.admin_connected ? '当前已接入上游管理后台' : '当前使用上游 client key')}</div>
    </div>
  `;
}

function renderApiExample(service) {
  document.getElementById(`base-url-${service}`).textContent = location.origin;
  document.getElementById(`curl-example-${service}`).textContent = buildCurlExample(service, 'YOUR_PROXY_TOKEN');
}

function renderTokenQuota(token) {
  return '<div class="table-note"><b style="color: var(--ok)">无限制</b><br><span class="muted">已关闭小时 / 日 / 月限流</span></div>';
}

function renderGlanceCard(label, value, hint = '', action = null) {
  const attrs = action
    ? ` role="button" tabindex="0" onclick="${action.onclick}" onkeydown="if (event.key === 'Enter' || event.key === ' ') { event.preventDefault(); ${action.onclick}; }" title="${escapeHtml(action.title || '')}"`
    : '';
  return `
    <div class="glance-card${action ? ' is-clickable' : ''}"${attrs}>
      <div class="label">${escapeHtml(label)}</div>
      <div class="value">${escapeHtml(value)}</div>
      <div class="hint">${escapeHtml(hint)}</div>
    </div>
  `;
}

function jumpToKeyTable(service, filter) {
  setKeyFilter(service, filter);
  const target = document.getElementById(`key-search-${service}`) || document.getElementById(`keys-body-${service}`);
  if (!target || typeof target.scrollIntoView !== 'function') return;
  const reduceMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches === true;
  target.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'center' });
}

function renderTableLegend(kind = 'token') {
  const items = kind === 'key'
    ? [
      ['danger', '同步异常'],
      ['warn', '额度偏低 / 失败偏多'],
      ['busy', '调用偏高'],
      ['off', '已停用'],
    ]
    : [
      ['danger', '失败偏多'],
      ['warn', '近期有失败'],
      ['busy', '调用偏高'],
    ];
  return `
    <div class="table-legend" aria-label="row state legend">
      ${items.map(([tone, label]) => `
        <span class="legend-chip is-${tone}">
          <span class="legend-dot"></span>
          <span>${escapeHtml(label)}</span>
        </span>
      `).join('')}
    </div>
  `;
}

function renderDrawerActionGroup(title, body, tone = 'neutral') {
  return `
    <div class="drawer-action-group ${tone === 'danger' ? 'is-danger' : ''}">
      <div class="drawer-action-kicker">${escapeHtml(title)}</div>
      <div class="drawer-action-row">${body}</div>
    </div>
  `;
}

function renderPoolGlance(service, payload = {}) {
  const tokenRoot = document.getElementById(`token-glance-${service}`);
  const tokens = payload?.tokens || [];
  if (tokenRoot) {
    const tokenStats = tokens.reduce((acc, token) => {
      const stats = token.stats || {};
      acc.today += Number(stats.today_success || 0) + Number(stats.today_failed || 0);
      acc.todaySuccess += Number(stats.today_success || 0);
      acc.todayFailed += Number(stats.today_failed || 0);
      acc.month += Number(stats.month_success || 0) + Number(stats.month_failed || 0);
      acc.hour += Number(stats.hour_count || 0);
      return acc;
    }, { today: 0, todaySuccess: 0, todayFailed: 0, month: 0, hour: 0 });
    const tokenRate = formatSuccessRate(tokenStats.todaySuccess, tokenStats.todayFailed);
    tokenRoot.innerHTML = [
      renderGlanceCard('Token 总数', fmtNum(tokens.length), `${getServiceDisplayLabel(service)} 当前可发放的访问凭证`),
      renderGlanceCard('今日调用', fmtNum(tokenStats.today), `${tokenRate ? `成功率 ${tokenRate} · ` : ''}小时 ${fmtNum(tokenStats.hour)} · 本月 ${fmtNum(tokenStats.month)}`, { onclick: `openUsageLogs({ service: '${service}', date: utcDateString(0) })`, title: '查看今日调用日志' }),
      renderGlanceCard('默认策略', '无限制', '当前保持开放限流策略'),
    ].join('');
  }

  const keyRoot = document.getElementById(`key-glance-${service}`);
  if (keyRoot) {
    const keys = payload?.keys || [];
    const activeKeys = keys.filter((key) => getKeyAvailability(key).schedulable).length;
    const limitedKeys = keys.filter((key) => !getKeyAvailability(key).schedulable).length;
    const syncedKeys = keys.filter((key) => Boolean(key.usage_synced_at)).length;
    const erroredKeys = keys.filter((key) => Boolean(key.usage_sync_error)).length;
    const lowQuotaKeys = keys.filter((key) => {
      const remaining = getKeyRemaining(key);
      return Number.isFinite(remaining) && remaining <= 100;
    }).length;
    const keyTotals = keys.reduce((acc, key) => {
      acc.success += Number(key.total_used || 0);
      acc.failed += Number(key.total_failed || 0);
      return acc;
    }, { success: 0, failed: 0 });
    const keyRate = formatSuccessRate(keyTotals.success, keyTotals.failed);
    keyRoot.innerHTML = [
      renderGlanceCard('可调度 Key', fmtNum(activeKeys), `隔离 ${fmtNum(limitedKeys)} · 总数 ${fmtNum(keys.length)}${keyRate ? ` · 累计成功率 ${keyRate}` : ''} · 低额度 ${fmtNum(lowQuotaKeys)}`, { onclick: `jumpToKeyTable('${service}', 'active')`, title: '筛选可调度 Key' }),
      renderGlanceCard('已同步', fmtNum(syncedKeys), '已有官方或账户级额度信息'),
      renderGlanceCard('同步异常', fmtNum(erroredKeys), erroredKeys ? '建议点击行检查失败原因' : '当前没有同步异常', { onclick: `jumpToKeyTable('${service}', 'error')`, title: '筛选同步异常 Key' }),
    ].join('');
  }
}

function formatSuccessRate(success, failed) {
  const total = Number(success || 0) + Number(failed || 0);
  return total > 0 ? `${Math.round((Number(success || 0) / total) * 100)}%` : '';
}

function successRateRatio(success, failed) {
  const total = Number(success || 0) + Number(failed || 0);
  return total > 0 ? Number(success || 0) / total : null;
}

function renderTokenSummary(token) {
  const stats = token.stats || {};
  const todayRate = formatSuccessRate(stats.today_success, stats.today_failed);
  const monthRate = formatSuccessRate(stats.month_success, stats.month_failed);
  const todayTotal = fmtNum(Number(stats.today_success || 0) + Number(stats.today_failed || 0));
  const monthTotal = fmtNum(Number(stats.month_success || 0) + Number(stats.month_failed || 0));
  return `
    <div class="table-note">今日 ${todayTotal}${todayRate ? ` · 成功率 ${todayRate}` : ''}</div>
    <div class="table-note">本月 ${monthTotal}${monthRate ? ` · 成功率 ${monthRate}` : ''}</div>
    <div class="table-note muted">小时 ${fmtNum(stats.hour_count || 0)}</div>
  `;
}

function renderKeyStatusSummary(service, key) {
  const availability = getKeyAvailability(key);
  return `
    <div class="key-status-head">
      <span class="tag ${availability.schedulable && !availability.restricted ? 'tag-ok' : availability.reason === 'manual' ? 'tag-neutral' : 'tag-off'}" title="${escapeHtml(availability.detail)}">${escapeHtml(availability.label)}</span>
    </div>
    ${!availability.schedulable || availability.restricted ? `<div class="key-row-meta" title="${escapeHtml(availability.detail)}">${escapeHtml(availability.detail)}</div>` : ''}
    ${key.usage_sync_error ? '<div class="key-row-meta danger">同步异常 · 详情可查</div>' : ''}
  `;
}

function renderKeyQuotaSummary(key) {
  const remain = key.usage_key_remaining ?? key.usage_account_remaining;
  const known = typeof remain === 'number' && Number.isFinite(remain);
  const stale = key.usage_sync_stale === true || Boolean(key.usage_sync_error);
  const syncLabel = key.usage_synced_at ? (stale ? '记录已过期' : '最近同步') : '尚未同步';
  return `<div class="key-quota ${known && remain <= 0 ? 'danger' : ''}">${known ? fmtNum(remain) : '<span class="muted">未知</span>'}</div>
    <div class="key-row-meta">${syncLabel}${known && remain <= 0 ? ' · 已耗尽' : ''}</div>
    ${key.usage_synced_at ? `<time class="key-row-meta key-sync-time" datetime="${escapeHtml(key.usage_synced_at)}" title="${escapeHtml(formatTime(key.usage_synced_at))}">${escapeHtml(formatTime(key.usage_synced_at))}</time>` : ''}`;
}

function renderKeyUsageSummary(key) {
  const rate = formatSuccessRate(key.total_used, key.total_failed);
  return `
    <div class="key-call-counts"><span>成功 <b>${fmtNum(key.total_used || 0)}</b></span><span class="muted">失败 <b>${fmtNum(key.total_failed || 0)}</b></span>${rate ? `<span class="muted">成功率 <b>${rate}</b></span>` : ''}</div>
    <div class="key-row-meta">${key.last_used_at ? `最近 ${escapeHtml(formatTime(key.last_used_at))}` : '尚无调用时间'}</div>
  `;
}

function renderKeyHealthEvidence(key) {
  const succeeded = Number(key.total_used || 0) > 0;
  const label = succeeded ? '有历史成功' : (Number(key.total_failed || 0) > 0 ? '仅有失败记录' : '尚无成功证据');
  return `<div class="table-note">${label}</div>`;
}

function syncTokenToolbar(service) {
  const state = getTokenTableState(service);
  const search = document.getElementById(`token-search-${service}`);
  if (search && search.value !== state.search) {
    search.value = state.search;
  }
  document.querySelectorAll(`[data-token-sort][data-service="${service}"]`).forEach((button) => {
    const active = button.dataset.tokenSort === state.sort;
    button.classList.toggle('is-active', active);
    button.setAttribute('aria-pressed', active ? 'true' : 'false');
    button.setAttribute('tabindex', active ? '0' : '-1');
  });
}

function syncKeyToolbar(service) {
  const state = getKeyTableState(service);
  const search = document.getElementById(`key-search-${service}`);
  if (search && search.value !== state.search) {
    search.value = state.search;
  }
  document.querySelectorAll(`[data-key-filter][data-service="${service}"]`).forEach((button) => {
    const active = button.dataset.keyFilter === state.filter;
    button.classList.toggle('is-active', active);
    button.setAttribute('aria-pressed', active ? 'true' : 'false');
    button.setAttribute('tabindex', active ? '0' : '-1');
  });
  document.querySelectorAll(`[data-key-sort][data-service="${service}"]`).forEach((button) => {
    const active = button.dataset.keySort === state.sort;
    button.classList.toggle('is-active', active);
    button.setAttribute('aria-pressed', active ? 'true' : 'false');
    button.setAttribute('tabindex', active ? '0' : '-1');
  });
}

function setTokenSearch(service, value) {
  getTokenTableState(service).search = value || '';
  renderTokens(service, getServicePayload(service).tokens || []);
}

function setTokenSort(service, value) {
  getTokenTableState(service).sort = value || 'risk';
  renderTokens(service, getServicePayload(service).tokens || []);
}

function setKeySearch(service, value) {
  const state = getKeyTableState(service);
  state.search = value || '';
  state.page = 1;
  renderKeys(service, getServicePayload(service).keys || []);
}

function setKeyFilter(service, value) {
  const state = getKeyTableState(service);
  state.filter = value || 'all';
  state.page = 1;
  renderKeys(service, getServicePayload(service).keys || []);
}

function setKeySort(service, value) {
  const state = getKeyTableState(service);
  state.sort = value || 'risk';
  state.page = 1;
  renderKeys(service, getServicePayload(service).keys || []);
}

function setKeyPage(service, page) {
  const state = getKeyTableState(service);
  state.page = Math.max(1, Number(page) || 1);
  renderKeys(service, getServicePayload(service).keys || []);
  document.getElementById(`key-search-${service}`)?.scrollIntoView({ behavior: 'smooth', block: 'nearest' });
}

function renderTokens(service, tokens) {
  const tbody = document.getElementById(`tokens-body-${service}`);
  syncTokenToolbar(service);
  if (!tokens || tokens.length === 0) {
    tbody.innerHTML = `<tr><td colspan="4"><div class="empty-state">
      <div class="empty-state-icon" aria-hidden="true"><svg class="icon" viewBox="0 0 24 24" width="22" height="22" focusable="false"><path d="M4 7a2 2 0 0 1 2-2h12a2 2 0 0 1 2 2v3a2 2 0 0 0 0 4v3a2 2 0 0 1-2 2H6a2 2 0 0 1-2-2v-3a2 2 0 0 0 0-4Z"/><path d="M9 9h6M9 13h4"/></svg></div>
      <strong>还没有 Token</strong>
      <p>创建一个 Token，下游 MCP / Agent 就能用它接入当前 service。</p>
      <button type="button" class="btn btn-soft btn-sm empty-state-cta" onclick="document.getElementById('token-name-${service}')?.focus()">去顶部创建 Token</button>
    </div></td></tr>`;
    return;
  }

  const filtered = getFilteredTokens(service, tokens);
  if (!filtered.length) {
    tbody.innerHTML = `<tr><td colspan="4"><div class="empty-state">
      <div class="empty-state-icon" aria-hidden="true"><svg class="icon" viewBox="0 0 24 24" width="22" height="22" focusable="false"><circle cx="11" cy="11" r="6"/><path d="m20 20-4.2-4.2"/></svg></div>
      <strong>没有符合当前筛选条件的 Token</strong>
      <p>调整上方"显示禁用"或筛选词，或者新建一个再试。</p>
    </div></td></tr>`;
    return;
  }

  tbody.innerHTML = filtered.map((token) => {
    const rowClass = getTokenRowClass(token);
    return `
      <tr
        class="table-row-clickable ${rowClass}"
        onclick="openTokenDetail('${service}', ${token.id})"
      >
        <td class="mono" data-label="Token">
          <button class="token-detail-button" type="button" aria-label="查看 ${escapeHtml(getServiceDisplayLabel(service))} token ${escapeHtml(token.name || String(token.id))} 详情" onclick="event.stopPropagation(); openTokenDetail('${service}', ${token.id})">
            <span class="token-value">${maskToken(token.token)}</span>
            <span class="row-meta">点击查看详情</span>
          </button>
        </td>
        <td data-label="名称">${escapeHtml(token.name || '-')}</td>
        <td data-label="运行摘要">${renderTokenSummary(token)}</td>
        <td data-label="操作">
          <div class="table-actions">
            <!-- r5 P0-2: 删除按钮已挪到抽屉的 Danger Zone（点击行展开），避免误删。 -->
            <button class="btn btn-sm" type="button" onclick="event.stopPropagation(); copyTokenById('${service}', ${token.id}, this)">复制</button>
          </div>
        </td>
      </tr>
    `;
  }).join('');
}

function formatSyncError(value) {
  const raw = String(value || '').trim();
  if (!raw) return '';
  let message = raw;
  if (raw.startsWith('{')) {
    try {
      const parsed = JSON.parse(raw);
      const candidate = parsed?.error ?? parsed?.message ?? parsed?.detail ?? parsed?.msg;
      if (typeof candidate === 'string' && candidate.trim()) {
        message = candidate.trim();
      } else if (parsed && typeof parsed === 'object') {
        const first = Object.values(parsed).find((item) => typeof item === 'string' && item.trim());
        if (first) message = first.trim();
      }
    } catch {
      // 上游 JSON 可能被截断，退而提取 "error": "..." 文案；仍失败则按原文显示。
      const matched = raw.match(/"error"\s*:\s*"([^"]+)/);
      if (matched) message = matched[1].trim();
    }
  }
  return message.length > 120 ? `${message.slice(0, 119)}…` : message;
}

function renderKeyQuota(service, key) {
  if (service === 'exa') {
    return `
      <div class="table-note muted">Exa 实时额度暂时无法查询。</div>
      <div class="table-note muted">当前只展示代理层调用统计。</div>
      ${key.usage_sync_error ? `<div class="table-note" style="color: var(--warn); margin-top: 6px">最近错误: ${escapeHtml(formatSyncError(key.usage_sync_error))}</div>` : ''}
    `;
  }

  if (key.usage_key_limit != null && key.usage_key_used != null) {
    const remain = key.usage_key_remaining ?? Math.max(0, key.usage_key_limit - key.usage_key_used);
    return `
      <div class="table-note">已用 ${fmtNum(key.usage_key_used)} / ${fmtNum(key.usage_key_limit)}</div>
      <div class="table-note"><b style="color:${remain > 0 ? 'var(--ok)' : 'var(--danger)'}">剩余 ${fmtNum(remain)}</b></div>
      ${quotaBar(key.usage_key_used, key.usage_key_limit)}
      <div class="table-note muted" style="margin-top:6px">同步 ${formatTime(key.usage_synced_at)}</div>
      ${key.usage_sync_error ? `<div class="table-note" style="color: var(--warn); margin-top: 6px">最近错误: ${escapeHtml(formatSyncError(key.usage_sync_error))}</div>` : ''}
    `;
  }

  if (service === 'firecrawl' && key.usage_synced_at) {
    return `
      <div class="table-note muted">Firecrawl 当前主要返回账户级 credits。</div>
      <div class="table-note muted">单 Key 独立限额请看右侧账户额度。</div>
      ${key.usage_sync_error ? `<div class="table-note" style="color: var(--warn); margin-top: 6px">最近错误: ${escapeHtml(formatSyncError(key.usage_sync_error))}</div>` : ''}
    `;
  }

  if (key.usage_sync_error) {
    return `<div class="table-note" style="color: var(--warn)">同步失败：${escapeHtml(formatSyncError(key.usage_sync_error))}</div>`;
  }

  return '<span class="muted">额度未知 · 尚未同步</span>';
}

function renderAccountQuota(service, key) {
  if (service === 'exa') {
    return '<span class="muted">Exa 账户实时额度暂时无法查询</span>';
  }

  if (key.usage_account_limit != null && key.usage_account_used != null) {
    const remain = key.usage_account_remaining ?? Math.max(0, key.usage_account_limit - key.usage_account_used);
    const plan = key.usage_account_plan || (service === 'firecrawl' ? 'Firecrawl Credits' : '未知计划');
    return `
      <div class="table-note">${escapeHtml(plan)}</div>
      <div class="table-note">已用 ${fmtNum(key.usage_account_used)} / ${fmtNum(key.usage_account_limit)}</div>
      <div class="table-note"><b style="color:${remain > 0 ? 'var(--ok)' : 'var(--danger)'}">剩余 ${fmtNum(remain)}</b></div>
      ${quotaBar(key.usage_account_used, key.usage_account_limit)}
    `;
  }
  return '<span class="muted">额度未知 · 上游未返回</span>';
}

function renderKeys(service, keys) {
  const tbody = document.getElementById(`keys-body-${service}`);
  const pagination = document.getElementById(`key-pagination-${service}`);
  syncKeyToolbar(service);
  const selected = getSelectedKeyIds(service);
  pruneKeySelection(service, keys);
  if (!keys || keys.length === 0) {
    if (pagination) pagination.innerHTML = '';
    syncKeyBulkBar(service, { selectedCount: 0, selectedOnPage: 0, allVisibleSelected: false, hasVisible: false });
    syncKeyFilterSelectButton(service, [], selected);
    tbody.innerHTML = `<tr><td colspan="5"><div class="empty-state">
      <div class="empty-state-icon" aria-hidden="true"><svg class="icon" viewBox="0 0 24 24" width="22" height="22" focusable="false"><circle cx="8" cy="16" r="4"/><path d="m10.8 13.2 8.2-8.2M15.5 8.5l2 2M18.5 5.5l2 2"/></svg></div>
      <strong>当前 service 还没有导入 Key</strong>
      <p>在上方输入框单条或批量导入上游 key，proxy 会自动做 round-robin。</p>
    </div></td></tr>`;
    return;
  }

  const filtered = getFilteredKeys(service, keys);
  if (!filtered.length) {
    if (pagination) pagination.innerHTML = '';
    syncKeyBulkBar(service, { selectedCount: selected.size, selectedOnPage: 0, allVisibleSelected: false, hasVisible: false });
    syncKeyFilterSelectButton(service, [], selected);
    tbody.innerHTML = `<tr><td colspan="5"><div class="empty-state">
      <div class="empty-state-icon" aria-hidden="true"><svg class="icon" viewBox="0 0 24 24" width="22" height="22" focusable="false"><circle cx="11" cy="11" r="6"/><path d="m20 20-4.2-4.2"/></svg></div>
      <strong>没有符合当前筛选条件的 Key</strong>
      <p>调整筛选词或切换"显示禁用"再试。</p>
    </div></td></tr>`;
    return;
  }

  const state = getKeyTableState(service);
  const pageSize = getKeyPageSize(service);
  const pageCount = Math.max(1, Math.ceil(filtered.length / pageSize));
  state.page = Math.min(Math.max(1, state.page || 1), pageCount);
  const pageStart = (state.page - 1) * pageSize;
  const visibleKeys = filtered.slice(pageStart, pageStart + pageSize);
  const selectedOnPage = visibleKeys.filter((key) => selected.has(Number(key.id))).length;
  const allVisibleSelected = visibleKeys.length > 0 && selectedOnPage === visibleKeys.length;
  syncKeyBulkBar(service, {
    selectedCount: selected.size,
    selectedOnPage,
    allVisibleSelected,
    hasVisible: visibleKeys.length > 0,
  });
  syncKeyFilterSelectButton(service, filtered, selected);

  tbody.innerHTML = visibleKeys.map((key) => {
    const availability = getKeyAvailability(key);
    const rowClass = getKeyRowClass(service, key);
    return `
      <tr
        class="table-row-clickable ${rowClass}"
        onclick="openKeyDetail('${service}', ${key.id})"
      >
        <td data-label="Key / 账号" class="key-identity-cell">
          <div class="key-identity-row">
            <input class="key-select" type="checkbox" data-key-id="${key.id}" aria-label="选择 Key #${fmtNum(key.id)}" ${selected.has(Number(key.id)) ? 'checked' : ''} onclick="event.stopPropagation()" onchange="toggleKeySelection('${service}', ${key.id}, this.checked)">
            <div class="key-identity-main">
              <button class="key-detail-button" type="button" aria-label="查看 ${escapeHtml(getServiceDisplayLabel(service))} Key ${key.id} 详情" onclick="event.stopPropagation(); openKeyDetail('${service}', ${key.id})">
                <span class="key-identity-line"><span class="key-id">#${fmtNum(key.id)}</span><span class="key-value mono">${escapeHtml(key.key_masked || maskToken(key.key))}</span></span>
                <span class="key-detail-link" aria-hidden="true">详情 →</span>
              </button>
              <span class="key-email" title="${escapeHtml(key.email || '未填写邮箱')}">${escapeHtml(key.email || '未填写邮箱')}</span>
            </div>
          </div>
        </td>
        <td data-label="调度状态">${renderKeyStatusSummary(service, key)}</td>
        <td data-label="剩余额度" class="key-quota-cell">${renderKeyQuotaSummary(key)}</td>
        <td data-label="调用统计">${renderKeyUsageSummary(key)}</td>
        <td data-label="操作" class="key-actions-cell">
          <div class="table-actions">
            <!-- r5 P0-2: 删除按钮已挪到抽屉的 Danger Zone，行内只保留启用/禁用。 -->
            <button class="btn btn-soft btn-sm" type="button" onclick="event.stopPropagation(); toggleKey('${service}', ${key.id}, ${availability.schedulable ? 0 : 1}, this)">${escapeHtml(availability.actionLabel)}</button>
            ${availability.restricted && availability.schedulable ? `<button class="btn btn-soft btn-sm" type="button" onclick="event.stopPropagation(); toggleKey('${service}', ${key.id}, 1, this)">恢复端点</button>` : ''}
          </div>
        </td>
      </tr>
    `;
  }).join('');

  if (pagination) {
    const pageSizeOptions = KEY_PAGE_SIZE_OPTIONS.map((size) => `<option value="${size}"${size === pageSize ? ' selected' : ''}>${size}</option>`).join('');
    pagination.innerHTML = `
      <span class="table-pagination-count">第 ${fmtNum(state.page)} / ${fmtNum(pageCount)} 页 · 共 ${fmtNum(filtered.length)} 个 Key</span>
      <div class="table-pagination-actions">
        <label class="table-page-size" for="key-page-size-${service}">每页
          <select id="key-page-size-${service}" aria-label="${escapeHtml(getServiceDisplayLabel(service))} Key 每页条数" onchange="setKeyPageSize('${service}', this.value)">${pageSizeOptions}</select>
        </label>
        <button class="btn btn-soft btn-sm" type="button" ${state.page <= 1 ? 'disabled' : ''} onclick="setKeyPage('${service}', ${state.page - 1})">上一页</button>
        <button class="btn btn-soft btn-sm" type="button" ${state.page >= pageCount ? 'disabled' : ''} onclick="setKeyPage('${service}', ${state.page + 1})">下一页</button>
      </div>
    `;
  }
}

let lastKeyPageSize = defaultKeyPageSize();
window.addEventListener('resize', () => {
  const nextPageSize = defaultKeyPageSize();
  if (nextPageSize === lastKeyPageSize) return;
  lastKeyPageSize = nextPageSize;
  Object.keys(tableControls.keys).forEach((service) => {
    const tbody = document.getElementById(`keys-body-${service}`);
    if (!tbody) return;
    const state = getKeyTableState(service);
    if (state.pageSize !== null && state.pageSize !== undefined) return;
    state.page = 1;
    renderKeys(service, getServicePayload(service).keys || []);
  });
});

function getTokenDetailNeighbors(service, tokenId) {
  const payload = getServicePayload(service);
  const filtered = getFilteredTokens(service, payload?.tokens || []);
  const index = filtered.findIndex((item) => Number(item.id) === Number(tokenId));
  if (index === -1) return { prev: null, next: null, index: -1, total: filtered.length };
  return {
    prev: index > 0 ? filtered[index - 1] : null,
    next: index < filtered.length - 1 ? filtered[index + 1] : null,
    index,
    total: filtered.length,
  };
}

function getKeyDetailNeighbors(service, keyId) {
  const payload = getServicePayload(service);
  const filtered = getFilteredKeys(service, payload?.keys || []);
  const index = filtered.findIndex((item) => Number(item.id) === Number(keyId));
  if (index === -1) return { prev: null, next: null, index: -1, total: filtered.length };
  return {
    prev: index > 0 ? filtered[index - 1] : null,
    next: index < filtered.length - 1 ? filtered[index + 1] : null,
    index,
    total: filtered.length,
  };
}

function renderDrawerNeighborNav(kind, service, neighbors, openFn) {
  if (neighbors.total <= 1 || neighbors.index < 0) return '';
  const label = kind === 'key' ? 'Key' : 'Token';
  return `
    <button class="btn btn-soft" type="button" ${neighbors.prev ? `onclick="${openFn}('${service}', ${neighbors.prev.id})"` : 'disabled'} title="${neighbors.prev ? `上一个 ${label}` : `已经是第一个 ${label}`}">← 上一个</button>
    <button class="btn btn-soft" type="button" ${neighbors.next ? `onclick="${openFn}('${service}', ${neighbors.next.id})"` : 'disabled'} title="${neighbors.next ? `下一个 ${label}` : `已经是最后一个 ${label}`}">下一个 →</button>
    <span class="drawer-nav-position">第 ${fmtNum(neighbors.index + 1)} / ${fmtNum(neighbors.total)} 个</span>
  `;
}

function openTokenDetail(service, tokenId) {
  const payload = getServicePayload(service);
  const token = (payload?.tokens || []).find((item) => Number(item.id) === Number(tokenId));
  if (!token) {
    showToast('没有找到这个 token 的最新数据。', 'warn');
    clearResourceHash();
    return false;
  }
  const stats = token.stats || {};
  const todayRate = formatSuccessRate(stats.today_success, stats.today_failed);
  const monthRate = formatSuccessRate(stats.month_success, stats.month_failed);
  const neighbors = getTokenDetailNeighbors(service, token.id);
  const label = getServiceDisplayLabel(service);
  ensureResourceWorkspace(service, 'tokens');
  openDetailDrawer({
    kind: 'token',
    resourceId: token.id,
    kicker: `${label} Token`,
    title: token.name || `${label} Token #${token.id}`,
    subtitle: `ID ${fmtNum(token.id)} · 给客户端分发的统一访问凭证`,
    tone: service === 'mysearch' ? 'info' : 'ok',
    summaryHtml: [
      drawerMetric('今日成功', fmtNum(stats.today_success || 0), `失败 ${fmtNum(stats.today_failed || 0)}${todayRate ? ` · 成功率 ${todayRate}` : ''}`),
      drawerMetric('本月成功', fmtNum(stats.month_success || 0), `失败 ${fmtNum(stats.month_failed || 0)}${monthRate ? ` · 成功率 ${monthRate}` : ''}`),
      drawerMetric('小时调用', fmtNum(stats.hour_count || 0), '当前 token 的近一小时请求量'),
    ].join(''),
    bodyHtml: [
      drawerSection('访问凭据', `
        <div class="secret-preview">
          <code class="mono">${escapeHtml(maskToken(token.token))}</code>
          <span>完整值默认隐藏。需要使用时，通过下方维护动作直接复制。</span>
        </div>
      `),
      drawerSection('备注名称', `
        <div class="form-row token-create-row">
          <input class="input-grow" type="text" id="token-name-input-${token.id}" maxlength="120" value="${escapeHtml(token.name || '')}" aria-label="Token 备注名称" placeholder="如 内容团队 / Claude Code">
          <button class="btn btn-soft btn-sm" type="button" onclick="renameToken('${service}', ${token.id}, this)">保存名称</button>
        </div>
      `),
      drawerSection('配额策略', renderTokenQuota(token)),
      drawerSection('最近调用', `<div id="token-recent-calls" class="token-recent-calls"><p class="hint">正在读取最近调用…</p></div>`),
      drawerSection('最近操作', `<div id="token-recent-events"><p class="hint">正在读取最近操作…</p></div>`),
      drawerSection('代理统计', `
        <div class="drawer-grid drawer-grid-compact">
          <div class="drawer-inline-card"><span>今日总调用</span><strong>${fmtNum(Number(stats.today_success || 0) + Number(stats.today_failed || 0))}</strong></div>
          <div class="drawer-inline-card"><span>本月总调用</span><strong>${fmtNum(Number(stats.month_success || 0) + Number(stats.month_failed || 0))}</strong></div>
          <div class="drawer-inline-card"><span>今日成功率</span><strong>${todayRate || '—'}</strong></div>
          <div class="drawer-inline-card"><span>本月成功率</span><strong>${monthRate || '—'}</strong></div>
        </div>
      `),
    ].join(''),
    actionsHtml: [
      renderDrawerActionGroup('维护动作', `
        ${renderDrawerNeighborNav('token', service, neighbors, 'openTokenDetail')}
        <button class="btn btn-soft" type="button" onclick="copyTokenById('${service}', ${token.id}, this)">复制 Token</button>
        <button class="btn btn-soft" type="button" onclick="copyCurrentViewLink()">复制链接</button>
        <button class="btn btn-soft" type="button" onclick="openUsageLogs({ service: '${service}', tokenId: ${token.id} })">查看调用日志</button>
        <button class="btn btn-soft" type="button" onclick="openUsageLogs({ service: '${service}', tokenId: ${token.id}, result: 'failed' })">查看失败日志</button>
      `),
      renderDrawerActionGroup('危险动作', `
        <button class="btn btn-danger" type="button" onclick="delToken('${service}', ${token.id}, this)">删除 Token</button>
      `, 'danger'),
    ].join(''),
  });
  syncResourceHash(service, 'token', token.id);
  loadTokenRecentCalls(token.id, service);
  loadTargetAdminEvents('token', service, token.id);
  return true;
}

let tokenRecentGeneration = 0;

function renderTokenRecentCalls(payload, tokenId, service = 'all', scope = 'token') {
  const isKey = scope === 'key';
  const container = document.getElementById(isKey ? 'key-recent-calls' : 'token-recent-calls');
  if (!container) return;
  const rows = Array.isArray(payload?.rows) ? payload.rows : [];
  if (!rows.length) {
    container.innerHTML = `<p class="hint">近 7 天没有该 ${isKey ? 'Key' : 'Token'} 的调用记录。</p>`;
    return;
  }
  const tokenIdValue = Number(tokenId);
  const hasToken = tokenId !== null && tokenId !== undefined && Number.isFinite(tokenIdValue);
  const scopeField = isKey ? 'keyId' : 'tokenId';
  const summaryParts = [];
  const total = Number(payload?.total);
  if (Number.isFinite(total) && total >= 0) summaryParts.push(`近 7 天共 <b>${fmtNum(total)}</b> 次`);
  if (typeof payload?.success_count === 'number' && Number.isFinite(payload.success_count)
    && typeof payload?.failed_count === 'number' && Number.isFinite(payload.failed_count)) {
    summaryParts.push(`成功 <b>${fmtNum(payload.success_count)}</b>`, `失败 <b>${fmtNum(payload.failed_count)}</b>`);
    const rate = formatSuccessRate(payload.success_count, payload.failed_count);
    if (rate) summaryParts.push(`成功率 <b>${rate}</b>`);
  }
  if (typeof payload?.p50_ms === 'number' && Number.isFinite(payload.p50_ms)) summaryParts.push(`p50 <b>${fmtNum(payload.p50_ms)}</b> ms`);
  if (typeof payload?.p95_ms === 'number' && Number.isFinite(payload.p95_ms)) summaryParts.push(`p95 <b>${fmtNum(payload.p95_ms)}</b> ms`);
  const summary = summaryParts.length
    ? `<div class="token-recent-summary">${summaryParts.map((part) => `<span>${part}</span>`).join('')}</div>`
    : '';
  container.innerHTML = `${summary}<div class="token-recent-list">${rows.map((row) => {
    const ok = row.success === true || row.success === 1;
    const latency = typeof row.latency_ms === 'number' && Number.isFinite(row.latency_ms) ? `${fmtNum(row.latency_ms)} ms` : '—';
    const reason = row.failure_reason
      ? (hasToken
        ? `<button type="button" class="usage-logs-cell-link mono token-recent-reason" title="在调用日志中按此失败原因筛选" onclick="openUsageLogs({ service: '${escapeHtml(service || 'all')}', ${scopeField}: ${tokenIdValue}, result: 'failed', reason: ${escapeHtml(JSON.stringify(String(row.failure_reason)))} })">${escapeHtml(row.failure_reason)}</button>`
        : `<span class="mono token-recent-reason">${escapeHtml(row.failure_reason)}</span>`)
      : '';
    const endpoint = row.endpoint && hasToken
      ? `<button type="button" class="usage-logs-cell-link mono token-recent-endpoint" title="在调用日志中按此端点筛选" onclick="openUsageLogs({ service: '${escapeHtml(service || 'all')}', ${scopeField}: ${tokenIdValue}, endpoint: ${escapeHtml(JSON.stringify(String(row.endpoint)))}, result: 'all' })">${escapeHtml(row.endpoint)}</button>`
      : `<span class="mono token-recent-endpoint">${escapeHtml(row.endpoint || '—')}</span>`;
    const status = hasToken
      ? `<button type="button" class="usage-logs-cell-link" title="在调用日志中按此结果筛选" onclick="openUsageLogs({ service: '${escapeHtml(service || 'all')}', ${scopeField}: ${tokenIdValue}, result: '${ok ? 'success' : 'failed'}' })"><span class="recent-usage-status ${ok ? 'is-ok' : 'is-fail'}">${ok ? '成功' : '失败'}</span></button>`
      : `<span class="recent-usage-status ${ok ? 'is-ok' : 'is-fail'}">${ok ? '成功' : '失败'}</span>`;
    return `<div class="token-recent-row">
      <span class="mono">${escapeHtml(formatTime(row.created_at))}</span>
      ${endpoint}
      ${status}
      <span>${latency}</span>
      ${reason}
    </div>`;
  }).join('')}</div>`;
}

async function loadTokenRecentCalls(tokenId, service = 'all', scope = 'token') {
  const isKey = scope === 'key';
  const containerId = isKey ? 'key-recent-calls' : 'token-recent-calls';
  const generation = ++tokenRecentGeneration;
  const container = document.getElementById(containerId);
  if (container) container.innerHTML = '<p class="hint">正在读取最近调用…</p>';
  try {
    const scopeQuery = `${isKey ? 'key_id' : 'token_id'}=${encodeURIComponent(tokenId)}`;
    const payload = await api('GET', `/api/usage/logs?hours=168&service=all&${scopeQuery}&sort=newest&page=1&page_size=5`);
    if (generation !== tokenRecentGeneration) return;
    renderTokenRecentCalls(payload, tokenId, service, scope);
  } catch (error) {
    if (generation !== tokenRecentGeneration || error.message === 'Unauthorized') return;
    const target = document.getElementById(containerId);
    if (target) target.innerHTML = '<p class="hint danger">读取最近调用失败，请重试。</p>';
  }
}

function openKeyDetail(service, keyId) {
  const payload = getServicePayload(service);
  const key = (payload?.keys || []).find((item) => Number(item.id) === Number(keyId));
  if (!key) {
    showToast('没有找到这个 Key 的最新数据。', 'warn');
    clearResourceHash();
    return false;
  }
  const availability = getKeyAvailability(key);
  const disabledDetail = formatDisabledDetail(key);
  const keyRate = formatSuccessRate(key.total_used, key.total_failed);
  const neighbors = getKeyDetailNeighbors(service, key.id);
  const label = getServiceDisplayLabel(service);
  ensureResourceWorkspace(service, 'keys');
  openDetailDrawer({
    kind: 'key',
    resourceId: key.id,
    kicker: `${label} Key`,
    title: `${label} Key #${key.id}`,
    subtitle: `${key.key_masked || maskToken(key.key)} · ${availability.label}`,
    tone: availability.schedulable && !availability.restricted ? 'ok' : 'danger',
    summaryHtml: [
      drawerMetric('Key 状态', availability.label, availability.detail),
      drawerMetric('成功调用', fmtNum(key.total_used || 0), `失败 ${fmtNum(key.total_failed || 0)}${keyRate ? ` · 成功率 ${keyRate}` : ''}`),
      drawerMetric('最近使用', formatTime(key.last_used_at), key.usage_sync_error ? '存在同步异常' : '统计正常'),
    ].join(''),
    bodyHtml: [
      drawerSection('账号邮箱', `
        <div class="form-row token-create-row">
          <input class="input-grow" type="text" id="key-email-input-${key.id}" maxlength="200" value="${escapeHtml(key.email || '')}" aria-label="Key 账号邮箱" placeholder="如 ops@example.com">
          <button class="btn btn-soft btn-sm" type="button" onclick="updateKeyEmail('${service}', ${key.id}, this)">保存邮箱</button>
        </div>
      `),
      drawerSection('验证依据', renderKeyHealthEvidence(key)),
      drawerSection('Key 配额', renderKeyQuota(service, key)),
      drawerSection('账户额度', renderAccountQuota(service, key)),
      disabledDetail ? drawerSection('调度原因', `<div class="table-note danger">${escapeHtml(disabledDetail)}</div>`) : '',
      drawerSection('最近调用', `<div id="key-recent-calls" class="token-recent-calls"><p class="hint">正在读取最近调用…</p></div>`),
      drawerSection('最近操作', `<div id="key-recent-events"><p class="hint">正在读取最近操作…</p></div>`),
      drawerSection('代理统计', `
        <div class="drawer-grid drawer-grid-compact">
          <div class="drawer-inline-card"><span>成功</span><strong>${fmtNum(key.total_used || 0)}</strong></div>
          <div class="drawer-inline-card"><span>失败</span><strong>${fmtNum(key.total_failed || 0)}</strong></div>
          <div class="drawer-inline-card"><span>成功率</span><strong>${keyRate || '—'}</strong></div>
          <div class="drawer-inline-card"><span>最近使用</span><strong>${escapeHtml(formatTime(key.last_used_at))}</strong></div>
        </div>
        ${key.usage_sync_error ? `<div class="table-note danger" style="margin-top: 10px;">同步异常：${escapeHtml(formatSyncError(key.usage_sync_error))}</div>` : ''}
      `),
    ].join(''),
    actionsHtml: [
      renderDrawerActionGroup('维护动作', `
        ${renderDrawerNeighborNav('key', service, neighbors, 'openKeyDetail')}
        ${SERVICE_META[service]?.syncSupported !== false ? `<button class="btn btn-soft" type="button" onclick="syncKeyUsage('${service}', ${key.id}, this)">同步此 Key 额度</button>` : ''}
        <button class="btn btn-soft" type="button" onclick="toggleKey('${service}', ${key.id}, ${availability.schedulable ? 0 : 1}, this)">${escapeHtml(availability.actionLabel)} Key</button>
        ${availability.restricted && availability.schedulable ? `<button class="btn btn-soft" type="button" onclick="toggleKey('${service}', ${key.id}, 1, this)">恢复端点</button>` : ''}
        <button class="btn btn-soft" type="button" onclick="copyCurrentViewLink()">复制链接</button>
        <button class="btn btn-soft" type="button" onclick="openUsageLogs({ service: '${service}', keyId: ${key.id} })">查看调用日志</button>
        <button class="btn btn-soft" type="button" onclick="openUsageLogs({ service: '${service}', keyId: ${key.id}, result: 'failed' })">查看失败日志</button>
      `),
      renderDrawerActionGroup('危险动作', `
        <button class="btn btn-danger" type="button" onclick="delKey('${service}', ${key.id}, this)">删除 Key</button>
      `, 'danger'),
    ].join(''),
  });
  syncResourceHash(service, 'key', key.id);
  loadTokenRecentCalls(key.id, service, 'key');
  loadTargetAdminEvents('key', service, key.id);
  return true;
}

function renderProviderWorkspace(service, servicePayload) {
  const payload = servicePayload || getBlankServicePayload();
  const meta = SERVICE_META[service];
  renderSyncMeta(service, payload);
  renderOverview(service, payload);
  renderUsageHeatmap(service, payload);
  renderUsageFailures(`failures-${service}`, payload.failures, { current: service });
  renderRecentUsage(service, payload.recent_usage);
  renderApiExample(service);
  renderTokens(service, payload.tokens || []);
  renderKeys(service, payload.keys || []);
  renderPoolGlance(service, payload);
  const syncButton = document.getElementById(`sync-btn-${service}`);
  if (syncButton) {
    const syncSupported = payload.usage_sync?.supported !== false && meta.syncSupported !== false;
    // 不支持同步时直接隐藏按钮（Live Status 文案已说明原因），不展示禁用的死控件。
    syncButton.classList.toggle('hidden', !syncSupported);
    syncButton.disabled = !syncSupported;
    syncButton.textContent = syncSupported ? meta.syncButton : '';
    syncButton.title = syncSupported ? '' : (payload.usage_sync?.detail || meta.quotaSource);
  }
}

function renderDashboardScope(scope) {
  const nextScope = normalizeRefreshScope(scope);
  if (nextScope.core) {
    if (PAGE_KIND === 'console') {
      renderGlobalSummary(latestServices, latestSocial);
      renderHeroFocus(latestServices, latestSocial);
      renderServiceSwitcher(latestServices, latestSocial);
    }
    renderSettingsSummaries();
  }
  if (nextScope.mysearch) {
    renderMySearchQuickstart(latestMySearch, latestSocial);
  }
  if (PAGE_KIND === 'console' && nextScope.social) {
    renderSocialBoard(latestSocial);
    renderSocialIntegration(latestSocial);
    renderSocialWorkspace(latestSocial);
  }
  if (PAGE_KIND === 'console') {
    nextScope.services.forEach((service) => {
      renderProviderWorkspace(service, latestServices[service] || getBlankServicePayload());
    });
    if (activeService === 'overview') renderSystemOverview(latestServices, latestSocial, latestMySearch);
    applyActiveService();
  }
}

async function refresh(options = {}) {
  const scope = normalizeRefreshScope(options.scope);
  const sections = [...scope.services, ...(scope.mysearch ? ['mysearch'] : []), ...(scope.social ? ['social'] : [])];
  if (!sections.length) {
    renderDashboardScope(scope);
    return;
  }
  const generation = ++statsRefreshGeneration;
  sections.forEach(section => { statsSectionRequests[section] = generation; });
  const params = new URLSearchParams();
  if (options.force) params.set('force', '1');
  if (options.scope) sections.forEach(section => params.append('service', section));
  const query = params.toString();
  const statsPromise = api('GET', `/api/stats${query ? `?${query}` : ''}`);
  // 全站趋势独立于 /api/stats 的顶层键契约；失败不阻塞主刷新。
  const overviewPromise = scope.core ? api('GET', '/api/overview').catch(() => null) : Promise.resolve(null);
  const payload = await statsPromise;
  const updated = { core: scope.core, mysearch: false, social: false, services: [] };
  sections.forEach(section => {
    if (statsSectionRequests[section] !== generation) return;
    if (SERVICE_META[section] && payload.services?.[section]) {
      latestServices = { ...latestServices, [section]: payload.services[section] };
      updated.services.push(section);
    } else if (section === 'mysearch' && payload.mysearch) {
      latestMySearch = payload.mysearch;
      updated.mysearch = true;
    } else if (section === 'social' && payload.social) {
      latestSocial = payload.social;
      updated.social = true;
    }
  });
  const overviewPayload = await overviewPromise;
  if (updated.services.length || updated.mysearch || updated.social) {
    if (overviewPayload && Array.isArray(overviewPayload.trend) && generation >= statsMetaGeneration) {
      latestOverview = overviewPayload;
    }
    if (payload.meta && generation >= statsMetaGeneration) {
      latestStatsMeta = payload.meta;
      statsMetaGeneration = generation;
    }
    renderDashboardScope(updated);
    lastStatsRefreshAt = Date.now();
  }
  if (isShellVisible('usage-logs')) loadUsageLogs();
}

async function forceRefreshConsole() {
  try {
    await refresh({ force: true });
    setDashboardError('');
    return true;
  } catch (error) {
    if (error.message === 'Unauthorized') {
      showLogin();
      return false;
    }
    showToast(`刷新失败：${error.message}`, 'error');
    return false;
  }
}

async function refreshFromStamp(button) {
  if (button?.disabled) return;
  const previousText = button ? button.textContent : '';
  if (button) {
    button.disabled = true;
    button.textContent = '刷新中…';
  }
  try {
    const ok = await forceRefreshConsole();
    if (!ok && button) button.textContent = previousText || '刷新失败';
  } finally {
    if (button) button.disabled = false;
  }
}

function maybeRefreshOnReturn() {
  if (typeof document !== 'undefined' && document.hidden) return;
  if (!lastStatsRefreshAt || Date.now() - lastStatsRefreshAt < 20000) return;
  if (typeof isShellVisible === 'function' && !isShellVisible('dashboard')) return;
  refresh().catch(() => {});
}

// 悬浮「回到顶部」：长页面滚动超过阈值后出现；按钮位于 #dashboard 内，弹层打开时随 inert 一起失效。
const BACK_TO_TOP_THRESHOLD = 600;
function syncBackToTop() {
  const button = document.getElementById('back-to-top');
  if (!button) return;
  const scrolled = (window.scrollY || window.pageYOffset || 0) > BACK_TO_TOP_THRESHOLD;
  button.classList.toggle('is-visible', scrolled);
}

function scrollToOverviewSection(id) {
  const target = document.getElementById(id);
  if (!target || typeof target.scrollIntoView !== 'function') return;
  const reduceMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches === true;
  target.scrollIntoView({ behavior: reduceMotion ? 'auto' : 'smooth', block: 'start' });
}

function scrollToTop() {
  const reduceMotion = window.matchMedia?.('(prefers-reduced-motion: reduce)').matches === true;
  window.scrollTo({ top: 0, behavior: reduceMotion ? 'auto' : 'smooth' });
}

function initBackToTop() {
  if (!document.getElementById('back-to-top')) return;
  window.addEventListener('scroll', syncBackToTop, { passive: true });
  syncBackToTop();
}

function autoRefreshIntervalLabel(seconds = autoRefreshIntervalSeconds) {
  return seconds >= 60 ? `${seconds / 60} 分钟` : `${seconds} 秒`;
}

function autoRefreshIntervalMs() {
  return autoRefreshIntervalSeconds * 1000;
}

function autoRefreshButtonHtml() {
  const active = autoRefreshEnabled;
  const intervalOptions = AUTO_REFRESH_INTERVAL_OPTIONS.map((seconds) => `<option value="${seconds}"${seconds === autoRefreshIntervalSeconds ? ' selected' : ''}>${autoRefreshIntervalLabel(seconds)}</option>`).join('');
  return `<button class="btn btn-soft auto-refresh-toggle${active ? ' is-active' : ''}" type="button" data-auto-refresh-toggle onclick="toggleAutoRefresh()" aria-pressed="${active}" title="每 ${autoRefreshIntervalLabel()}自动刷新一次；页面不可见时暂停"><span data-auto-refresh-label>${active ? '自动刷新中' : '自动刷新'}</span></button><select class="auto-refresh-interval" data-auto-refresh-interval aria-label="自动刷新间隔" onchange="setAutoRefreshInterval(this.value)" title="自动刷新间隔">${intervalOptions}</select>`;
}

function renderAutoRefreshButtons() {
  document.querySelectorAll('[data-auto-refresh-toggle]').forEach((button) => {
    button.setAttribute('aria-pressed', String(autoRefreshEnabled));
    button.classList.toggle('is-active', autoRefreshEnabled);
    const label = button.querySelector('[data-auto-refresh-label]');
    if (label) label.textContent = autoRefreshEnabled ? '自动刷新中' : '自动刷新';
  });
  document.querySelectorAll('[data-auto-refresh-interval]').forEach((select) => {
    select.value = String(autoRefreshIntervalSeconds);
  });
}

function runAutoRefreshTick() {
  if (!autoRefreshEnabled || autoRefreshInFlight) return;
  if (document.hidden) return;
  if (!isShellVisible('dashboard')) return;
  autoRefreshInFlight = true;
  Promise.resolve(forceRefreshConsole())
    .then(async () => {
      if (!isShellVisible('detail-drawer')) return;
      const drawer = document.getElementById('detail-drawer');
      if (drawer && drawer.dataset.kind === 'diagnostics') await loadRequestDiagnostics(diagnosticsService);
    })
    .finally(() => {
      autoRefreshInFlight = false;
    });
}

function setAutoRefresh(enabled) {
  autoRefreshEnabled = Boolean(enabled);
  try {
    localStorage.setItem(AUTO_REFRESH_KEY, autoRefreshEnabled ? '1' : '0');
  } catch (error) {
    // localStorage 不可用时只保留本次会话选择。
  }
  if (autoRefreshEnabled && !autoRefreshTimerId) {
    autoRefreshTimerId = window.setInterval(runAutoRefreshTick, autoRefreshIntervalMs());
  } else if (!autoRefreshEnabled && autoRefreshTimerId) {
    window.clearInterval(autoRefreshTimerId);
    autoRefreshTimerId = 0;
  }
  renderAutoRefreshButtons();
}

function setAutoRefreshInterval(value) {
  const seconds = Number(value);
  if (!AUTO_REFRESH_INTERVAL_OPTIONS.includes(seconds)) return;
  autoRefreshIntervalSeconds = seconds;
  try {
    localStorage.setItem(AUTO_REFRESH_INTERVAL_KEY, String(seconds));
  } catch (error) {
    // localStorage 不可用时只保留本次会话选择。
  }
  if (autoRefreshEnabled && autoRefreshTimerId) {
    window.clearInterval(autoRefreshTimerId);
    autoRefreshTimerId = window.setInterval(runAutoRefreshTick, autoRefreshIntervalMs());
  }
  renderAutoRefreshButtons();
  showToast(`自动刷新间隔已设为每 ${autoRefreshIntervalLabel()}`, 'success');
}

function toggleAutoRefresh() {
  setAutoRefresh(!autoRefreshEnabled);
  showToast(autoRefreshEnabled ? `已开启自动刷新（每 ${autoRefreshIntervalLabel()}）` : '已关闭自动刷新', 'success');
}

async function refreshAfterMutation(message, options) {
  try {
    await refresh(options);
    setDashboardError('');
    return true;
  } catch (error) {
    if (error.message !== 'Unauthorized') {
      const detail = `${message}，但界面刷新失败：${error.message}。请重试读取状态，勿重复提交。`;
      setDashboardError(detail);
      showToast(detail, 'warn');
    }
    return false;
  }
}

function toggleImport(service, button) {
  const shell = document.getElementById(`import-wrap-${service}`);
  if (!shell) return;
  const expanded = shell.classList.contains('hidden');
  shell.classList.toggle('hidden', !expanded);
  button?.setAttribute('aria-expanded', expanded ? 'true' : 'false');
  if (expanded) {
    document.getElementById(`import-text-${service}`)?.focus({ preventScroll: true });
  }
}

async function createToken(service, button) {
  if (button?.disabled) return;
  const input = document.getElementById(`token-name-${service}`);
  const tokenName = input.value.trim();
  try {
    await runWithBusyButton(button, {
      busyLabel: '创建中...',
      successLabel: '已创建',
      errorLabel: '创建失败',
      minBusyMs: service === 'mysearch' ? 560 : BUTTON_MIN_BUSY_MS,
    }, async () => {
      await api('POST', '/api/tokens', {
        service,
        name: tokenName,
      });
      input.value = '';
    });
  } catch (error) {
    showToast(`创建 Token 失败：${error.message}`, 'error');
    return;
  }
  await sleep(service === 'mysearch' ? 180 : 80);
  await refreshAfterMutation('Token 已创建', { force: true, scope: getRefreshScopeForService(service) });
}

async function renameToken(service, id, button) {
  const pendingKey = `token:${id}`;
  if (pendingMutations.has(pendingKey) || button?.disabled) return;
  const input = document.getElementById(`token-name-input-${id}`);
  const name = (input?.value || '').trim();
  if (name.length > 120) {
    showToast('Token 备注名称不能超过 120 个字符', 'warn');
    return;
  }
  pendingMutations.add(pendingKey);
  try {
    await runWithBusyButton(button, { busyLabel: '保存中...', successLabel: '已保存', errorLabel: '保存失败' }, () => api('PATCH', `/api/tokens/${id}`, { name }));
    showToast(name ? 'Token 名称已更新' : 'Token 名称已清空', 'success');
    const refreshed = await refreshAfterMutation('Token 名称已更新', { force: true, scope: getRefreshScopeForService(service) });
    if (refreshed && button?.isConnected && button.closest('.detail-drawer')) openTokenDetail(service, id);
  } catch (error) {
    showToast(`更新 Token 名称失败：${error.message}`, 'error');
  } finally {
    pendingMutations.delete(pendingKey);
  }
}

async function delToken(service, id, button) {
  const pendingKey = `token:${id}`;
  if (pendingMutations.has(pendingKey) || button?.disabled) return;
  pendingMutations.add(pendingKey);
  try {
    const confirmed = await showConfirmDialog({
      title: '删除 Token',
      message: '删除后这个 token 会立即失效，下游客户端会立刻无法继续调用。',
      confirmText: '确认删除',
      cancelText: '取消',
      tone: 'danger',
      kicker: 'Danger Zone',
    });
    if (!confirmed) return;
    await runWithBusyButton(button, { busyLabel: '删除中...', successLabel: '已删除', errorLabel: '删除失败' }, () => api('DELETE', `/api/tokens/${id}`));
    if (button?.isConnected && button.closest('.detail-drawer')) closeDetailDrawer();
    showToast('Token 已删除', 'success');
    await refreshAfterMutation('Token 已删除', { force: true, scope: getRefreshScopeForService(service) });
  } catch (error) {
    showToast(`删除 Token 失败：${error.message}`, 'error');
  } finally {
    pendingMutations.delete(pendingKey);
  }
}

async function addSingleKey(service, button) {
  if (button?.disabled) return;
  const input = document.getElementById(`single-key-${service}`);
  const key = input.value.trim();
  if (!key) return;
  let result;
  try {
    result = await runWithBusyButton(button, {
      busyLabel: '添加中...',
      successLabel: '已处理',
      errorLabel: '添加失败',
    }, async () => {
      const payload = await api('POST', '/api/keys', { service, key });
      input.value = '';
      return payload;
    });
  } catch (error) {
    showToast(`添加 API Key 失败：${error.message}`, 'error');
    return;
  }
  showToast(describeKeyIngestionResult(result, service), result.imported ? 'success' : 'warn');
  await refreshAfterMutation('API Key 已处理', { force: true, scope: getRefreshScopeForService(service) });
}

function describeKeyIngestionResult(result, service) {
  const label = SERVICE_META[service].label;
  const parts = [
    ['新增', Number(result.inserted || 0)],
    ['恢复', Number(result.reactivated || 0)],
    ['重复', Number(result.duplicates || 0)],
    ['仍停用', Number(result.disabled || 0)],
    ['格式无效', Number(result.invalid || 0)],
  ].filter(([, count]) => count > 0).map(([name, count]) => `${name} ${count}`);
  if (!parts.length) return `${label} Key 未发生变更`;
  return `${label} Key：${parts.join('，')}`;
}

async function importKeys(service, button) {
  if (button?.disabled) return;
  const textarea = document.getElementById(`import-text-${service}`);
  const text = textarea.value.trim();
  if (!text) return;
  let result;
  try {
    result = await runWithBusyButton(button, {
      busyLabel: '导入中...',
      successLabel: '已处理',
      errorLabel: '导入失败',
    }, async () => {
      return api('POST', '/api/keys', { service, file: text });
    });
  } catch (error) {
    showToast(`导入 API Key 失败：${error.message}`, 'error');
    return;
  }
  if (!(result.invalid || result.disabled)) {
    textarea.value = '';
    document.getElementById(`import-wrap-${service}`).classList.add('hidden');
  }
  showToast(describeKeyIngestionResult(result, service), result.imported ? 'success' : 'warn');
  await refreshAfterMutation('API Key 导入已处理', { force: true, scope: getRefreshScopeForService(service) });
}

async function delKey(service, id, button) {
  const pendingKey = `key:${id}`;
  if (pendingMutations.has(pendingKey) || button?.disabled) return;
  pendingMutations.add(pendingKey);
  try {
    const confirmed = await showConfirmDialog({
      title: '删除 API Key',
      message: '删除后这个上游 Key 会从当前服务池中移除，额度同步和代理调用都会停止使用它。',
      confirmText: '确认删除',
      cancelText: '取消',
      tone: 'danger',
      kicker: 'Danger Zone',
    });
    if (!confirmed) return;
    await runWithBusyButton(button, { busyLabel: '删除中...', successLabel: '已删除', errorLabel: '删除失败' }, () => api('DELETE', `/api/keys/${id}`));
    if (button?.isConnected && button.closest('.detail-drawer')) closeDetailDrawer();
    showToast('API Key 已删除', 'success');
    await refreshAfterMutation('API Key 已删除', { force: true, scope: getRefreshScopeForService(service) });
  } catch (error) {
    showToast(`删除 API Key 失败：${error.message}`, 'error');
  } finally {
    pendingMutations.delete(pendingKey);
  }
}

async function toggleKey(service, id, active, button) {
  const pendingKey = `key:${id}`;
  if (pendingMutations.has(pendingKey) || button?.disabled) return;
  pendingMutations.add(pendingKey);
  const label = active ? '启用' : '禁用';
  try {
    await runWithBusyButton(button, { busyLabel: `${label}中...`, successLabel: `已${label}`, errorLabel: `${label}失败` }, () => api('PUT', `/api/keys/${id}/toggle`, { active }));
    if (button?.isConnected && button.closest('.detail-drawer')) closeDetailDrawer();
    showToast(`API Key 已${label}`, 'success');
    await refreshAfterMutation(`API Key 已${label}`, { force: true, scope: getRefreshScopeForService(service) });
  } catch (error) {
    showToast(`${label} API Key 失败：${error.message}`, 'error');
  } finally {
    pendingMutations.delete(pendingKey);
  }
}

async function bulkKeyAction(service, action, button) {
  const pendingKey = `keys-bulk:${service}`;
  if (pendingMutations.has(pendingKey) || button?.disabled) return;
  const selected = getSelectedKeyIds(service);
  const ids = [...selected];
  if (!ids.length) return;
  const labels = { enable: '启用', disable: '禁用', delete: '删除' };
  const label = labels[action] || action;
  pendingMutations.add(pendingKey);
  try {
    if (action === 'delete') {
      const confirmed = await showConfirmDialog({
        title: `批量删除 ${ids.length} 个 API Key`,
        message: `将删除选中的 ${ids.length} 个 Key，删除后它们会从当前服务池中移除，额度同步和代理调用都会停止使用。`,
        confirmText: `确认删除 ${ids.length} 个`,
        cancelText: '取消',
        tone: 'danger',
        kicker: 'Danger Zone',
      });
      if (!confirmed) return;
    }
    const result = await runWithBusyButton(button, {
      busyLabel: `${label}中...`,
      successLabel: '已处理',
      errorLabel: `${label}失败`,
    }, () => api('POST', '/api/keys/bulk', { service, action, ids }));
    if (action === 'delete') selected.clear();
    const count = Number(action === 'delete' ? result?.deleted : result?.updated) || ids.length;
    showToast(`已${label} ${count} 个 API Key`, 'success');
    await refreshAfterMutation(`API Key 批量${label}已完成`, { force: true, scope: getRefreshScopeForService(service) });
  } catch (error) {
    showToast(`批量${label} API Key 失败：${error.message}`, 'error');
  } finally {
    pendingMutations.delete(pendingKey);
  }
}

async function updateKeyEmail(service, id, button) {
  const pendingKey = `key:${id}`;
  if (pendingMutations.has(pendingKey) || button?.disabled) return;
  const input = document.getElementById(`key-email-input-${id}`);
  const email = (input?.value || '').trim();
  if (email.length > 200) {
    showToast('Key 邮箱不能超过 200 个字符', 'warn');
    return;
  }
  pendingMutations.add(pendingKey);
  try {
    await runWithBusyButton(button, { busyLabel: '保存中...', successLabel: '已保存', errorLabel: '保存失败' }, () => api('PATCH', `/api/keys/${id}`, { email }));
    showToast(email ? 'Key 邮箱已更新' : 'Key 邮箱已清空', 'success');
    const refreshed = await refreshAfterMutation('Key 邮箱已更新', { force: true, scope: getRefreshScopeForService(service) });
    if (refreshed && button?.isConnected && button.closest('.detail-drawer')) openKeyDetail(service, id);
  } catch (error) {
    showToast(`更新 Key 邮箱失败：${error.message}`, 'error');
  } finally {
    pendingMutations.delete(pendingKey);
  }
}

async function syncKeyUsage(service, id, button) {
  if (SERVICE_META[service]?.syncSupported === false) {
    showToast(SERVICE_META[service].quotaSource, 'warn');
    return;
  }
  const pendingKey = `key-sync:${id}`;
  if (pendingMutations.has(pendingKey) || button?.disabled) return;
  pendingMutations.add(pendingKey);
  try {
    const payload = await runWithBusyButton(button, {
      busyLabel: '同步中...',
      successLabel: '已同步',
      errorLabel: '同步失败',
    }, () => api('POST', '/api/usage/sync', { service, force: true, key_id: id }));
    const summary = payload?.result || {};
    if (summary.supported === false) {
      showToast(summary.detail || '当前 Key 不支持额度同步', 'warn');
    } else {
      const synced = Number(summary.synced || 0);
      const skipped = Number(summary.skipped || 0);
      const errors = Number(summary.errors || 0);
      showToast(`Key #${id} 额度同步完成（成功 ${synced} · 跳过 ${skipped} · 错误 ${errors}）`, errors ? 'warn' : 'success');
    }
    const refreshed = await refreshAfterMutation('Key 额度同步已完成', { force: true, scope: getRefreshScopeForService(service) });
    if (refreshed && button?.isConnected && button.closest('.detail-drawer')) openKeyDetail(service, id);
  } catch (error) {
    showToast(`同步 Key 额度失败：${error.message}`, 'error');
  } finally {
    pendingMutations.delete(pendingKey);
  }
}

async function syncUsage(service, force, button) {
  if (SERVICE_META[service]?.syncSupported === false) {
    showToast(SERVICE_META[service].quotaSource, 'warn');
    return;
  }
  const actionButton = button || document.getElementById(`sync-btn-${service}`);
  if (actionButton?.disabled) return;
  let payload;
  try {
    payload = await runWithBusyButton(actionButton, {
      busyLabel: '同步中...',
      successLabel: '已同步',
      errorLabel: '同步失败',
    }, async () => api('POST', '/api/usage/sync', { service, force }));
  } catch (error) {
    showToast(`同步 ${SERVICE_META[service].label} 额度失败: ${error.message}`, 'error');
    return;
  }
  const summary = payload?.result || {};
  const label = SERVICE_META[service].label;
  if (summary.supported === false) {
    showToast(summary.detail || `${label} 额度同步不可用`, 'warn');
  } else {
    const synced = Number(summary.synced || 0);
    const skipped = Number(summary.skipped || 0);
    const errors = Number(summary.errors || 0);
    const requested = Number(summary.requested || 0);
    showToast(
      `${label} 额度同步完成（成功 ${fmtNum(synced)} · 跳过 ${fmtNum(skipped)} · 错误 ${fmtNum(errors)}${requested ? ` · 共 ${fmtNum(requested)} 个 Key` : ''}）`,
      errors ? 'warn' : 'success',
    );
  }
  await refreshAfterMutation(`${label} 额度同步已完成`, { force: true, scope: getRefreshScopeForService(service) });
}

// 重置界面偏好：只清本机浏览器里的界面偏好，不动密码、Token 与 Key；随后重载页面让偏好回到默认。
function resetUiPreferences(button) {
  const keys = [
    THEME_KEY, TREND_DAYS_KEY, TREND_MODE_KEY, USAGE_MIX_MODE_KEY, USAGE_MIX_HOURS_KEY, AUTO_REFRESH_KEY, AUTO_REFRESH_INTERVAL_KEY, PALETTE_RECENT_KEY, ACTIVE_SERVICE_KEY,
  ];
  try {
    keys.forEach((key) => localStorage.removeItem(key));
  } catch (error) {
    showToast(`重置界面偏好失败：${error.message}`, 'error');
    return;
  }
  showToast('已重置界面偏好，正在重新加载…', 'success');
  if (button) button.disabled = true;
  window.setTimeout(() => window.location.reload(), 350);
}

let systemInfoGeneration = 0;

function formatBytes(value) {
  const bytes = Number(value);
  if (!Number.isFinite(bytes) || bytes < 0) return '—';
  if (bytes >= 1024 ** 3) return `${(bytes / 1024 ** 3).toFixed(2)} GB`;
  if (bytes >= 1024 ** 2) return `${(bytes / 1024 ** 2).toFixed(1)} MB`;
  if (bytes >= 1024) return `${Math.round(bytes / 1024)} KB`;
  return `${Math.round(bytes)} B`;
}

function formatUptime(seconds) {
  const total = Math.max(0, Math.floor(Number(seconds) || 0));
  const days = Math.floor(total / 86400);
  const hours = Math.floor((total % 86400) / 3600);
  const minutes = Math.floor((total % 3600) / 60);
  if (days > 0) return `${days} 天 ${hours} 小时`;
  if (hours > 0) return `${hours} 小时 ${minutes} 分`;
  return `${minutes} 分钟`;
}

function renderSystemInfo(payload) {
  const grid = document.getElementById('settings-system-grid');
  if (!grid) return;
  const dbInfo = payload?.db || {};
  const counts = dbInfo.counts || {};
  const backups = payload?.backups || {};
  const runtime = payload?.runtime || {};
  const revision = String(runtime.revision || '').trim().slice(0, 7);
  const runtimeHint = `Python ${runtime.python || '?'} · ${runtime.platform || '?'} · 启动于 ${formatTime(runtime.started_at)}${revision ? ` · 版本 ${revision}` : ''}`;
  const latest = backups.latest;
  const backupValue = backups.available === false
    ? '目录不可用'
    : (latest ? formatTime(latest.created_at) : '暂无备份');
  const backupTotal = Number(backups.total_bytes) > 0 ? ` · 合计 ${formatBytes(backups.total_bytes)}` : '';
  const backupHint = backups.available === false
    ? '当前数据目录下没有 backups 文件夹'
    : (latest
      ? `${latest.name} · ${formatBytes(latest.size_bytes)} · 共 ${fmtNum(backups.count)} 个${backupTotal}`
      : '数据目录 backups 下暂无 .db 备份');
  grid.innerHTML = [
    summaryCard(
      '数据库大小',
      formatBytes(dbInfo.size_bytes),
      `usage_logs ${fmtNum(counts.usage_logs || 0)} 行 · tokens ${fmtNum(counts.tokens || 0)} · keys ${fmtNum(counts.api_keys || 0)}`,
    ),
    summaryCard(
      '请求诊断记录',
      `${fmtNum(counts.tool_requests || 0)} 次调用`,
      `tool_requests ${fmtNum(counts.tool_requests || 0)} · attempts ${fmtNum(counts.request_attempts || 0)}`,
    ),
    summaryCard('最近备份', backupValue, backupHint),
    summaryCard(
      '运行时长',
      formatUptime(runtime.uptime_seconds),
      runtimeHint,
    ),
  ].join('');
  const backupList = document.getElementById('settings-backup-list');
  if (backupList) {
    const items = Array.isArray(backups.items) ? backups.items : [];
    backupList.innerHTML = items.length
      ? `<div class="settings-backup-title">最近备份文件（最多 5 个）</div><ul class="settings-backup-rows">${items.map((item) => `<li class="settings-backup-row"><span class="mono">${escapeHtml(item.name)}</span><span class="settings-backup-meta">${formatBytes(item.size_bytes)} · ${escapeHtml(formatTime(item.created_at))}</span></li>`).join('')}</ul>`
      : '';
  }
}

async function loadSystemInfo() {
  const generation = ++systemInfoGeneration;
  const grid = document.getElementById('settings-system-grid');
  if (!grid) return;
  grid.setAttribute('aria-busy', 'true');
  setStatus('settings-system-status', '正在读取系统信息…');
  try {
    const payload = await api('GET', '/api/system');
    if (generation !== systemInfoGeneration) return;
    renderSystemInfo(payload);
    setStatus('settings-system-status', '');
  } catch (error) {
    if (generation !== systemInfoGeneration || error.message === 'Unauthorized') return;
    setStatus('settings-system-status', '读取系统信息失败，请重试。', true);
  } finally {
    if (generation === systemInfoGeneration) grid.setAttribute('aria-busy', 'false');
  }
}

async function createSystemBackup(button) {
  if (button) button.disabled = true;
  setStatus('settings-system-status', '正在创建备份…');
  try {
    const payload = await api('POST', '/api/system/backup');
    await loadSystemInfo();
    const name = payload?.backup?.name || '';
    const message = name ? `已创建备份 ${name}。` : '已创建备份。';
    setStatus('settings-system-status', message);
    showToast(message, 'success');
  } catch (error) {
    if (error.message === 'Unauthorized') return;
    setStatus('settings-system-status', '创建备份失败，请重试。', true);
  } finally {
    if (button) button.disabled = false;
  }
}

const SYSTEM_BACKUP_KEEP = 30;

async function pruneSystemBackups(button) {
  const confirmed = await showConfirmDialog({
    title: '清理旧备份',
    message: `将保留最近 ${SYSTEM_BACKUP_KEEP} 个备份，删除 backups 目录中更早的 .db 备份文件（含旁文件，不可恢复）。`,
    confirmText: '清理旧备份',
    cancelText: '取消',
    tone: 'danger',
    kicker: 'Backup Cleanup',
  });
  if (!confirmed) return;
  if (button) button.disabled = true;
  setStatus('settings-system-status', '正在清理旧备份…');
  try {
    const payload = await api('POST', '/api/system/backups/prune', { keep: SYSTEM_BACKUP_KEEP });
    await loadSystemInfo();
    const removed = Number(payload?.removed) || 0;
    const freed = Number(payload?.freed_bytes) || 0;
    const failed = Number(payload?.failed) || 0;
    let message = removed > 0
      ? `已删除 ${fmtNum(removed)} 个旧备份，释放 ${formatBytes(freed)}。`
      : '没有需要清理的旧备份。';
    if (failed > 0) message += `另有 ${fmtNum(failed)} 个删除失败。`;
    setStatus('settings-system-status', message);
    showToast(message, failed > 0 ? 'error' : 'success');
  } catch (error) {
    if (error.message === 'Unauthorized') return;
    setStatus('settings-system-status', '清理旧备份失败，请重试。', true);
  } finally {
    if (button) button.disabled = false;
  }
}

async function changePwd(event) {
  event?.preventDefault?.();
  const button = event?.submitter;
  const fields = document.getElementById('settings-console-fields');
  if (fields.disabled || button?.disabled) return;
  const generation = settingsLoadGeneration;
  const input = document.getElementById('settings-new-pwd');
  const password = input.value.trim();
  if (password.length < 4) {
    setStatus('settings-password-status', '密码至少 4 位。', true);
    return;
  }
  fields.disabled = true;
  try {
    await runWithBusyButton(button, {
      busyLabel: '保存中...',
      successLabel: '已保存',
      errorLabel: '保存失败',
    }, async () => {
      await api('PUT', '/api/password', { password });
      PWD = '';
      clearStoredPasswords();
      if (generation === settingsLoadGeneration) {
        input.value = '';
        setStatus('settings-password-status', '密码已更新，当前会话也已同步。');
      }
    });
  } catch (error) {
    if (generation === settingsLoadGeneration) setStatus('settings-password-status', `保存密码失败：${error.message}`, true);
  } finally {
    if (generation === settingsLoadGeneration) fields.disabled = false;
  }
}

async function saveSocialSettings(event) {
  event?.preventDefault?.();
  const button = event?.submitter;
  const fields = document.getElementById('settings-social-fields');
  if (fields.disabled || button?.disabled) return;
  const generation = settingsLoadGeneration;
  const body = collectSocialSettingsForm();
  clearSettingsProbe('social');
  fields.disabled = true;

  try {
    await runWithBusyButton(button, {
      busyLabel: '保存中...',
      successLabel: '已保存',
      errorLabel: '保存失败',
    }, async () => {
      const payload = await api('PUT', '/api/settings/social', body);
      if (generation === settingsLoadGeneration) {
        latestSettings.social = payload.social;
        fillSocialSettingsForm(latestSettings.social);
        renderSettingsSummaries(latestSettings);
        setStatus('settings-social-status', 'Social / X 设置已保存。');
      }
    });
  } catch (error) {
    if (generation === settingsLoadGeneration) setStatus('settings-social-status', `保存 Social / X 设置失败：${error.message}`, true);
    return;
  } finally {
    if (generation === settingsLoadGeneration) fields.disabled = false;
  }
  await refreshAfterMutation('Social / X 设置已保存', { force: true, scope: getRefreshScopeForService('social') });
}

async function resumeSocialUpstreamKey(keyId, button) {
  const fields = document.getElementById('settings-social-fields');
  if (fields.disabled || button?.disabled) return;
  const generation = settingsLoadGeneration;
  fields.disabled = true;
  try {
    await runWithBusyButton(button, {
      busyLabel: '恢复中...',
      successLabel: '已恢复',
      errorLabel: '恢复失败',
    }, async () => {
      const payload = await api('PUT', `/api/settings/social/keys/${encodeURIComponent(keyId)}/resume`);
      if (generation === settingsLoadGeneration) {
        latestSettings.social = payload.social;
        renderSocialSettingsMeta(latestSettings.social);
        renderSettingsSummaries(latestSettings);
        setStatus('settings-social-status', 'Social / X Key 已恢复。');
      }
    });
  } catch (error) {
    if (generation === settingsLoadGeneration) setStatus('settings-social-status', `恢复 Social / X key 失败：${error.message}`, true);
    return;
  } finally {
    if (generation === settingsLoadGeneration) fields.disabled = false;
  }
  await refreshAfterMutation('Social / X Key 已恢复', { force: true, scope: getRefreshScopeForService('social') });
}

function sleep(ms) {
  return new Promise((resolve) => setTimeout(resolve, Math.max(0, ms || 0)));
}

function ensureButtonLabel(button) {
  if (!button) return '';
  if (!button.dataset.originalLabel) {
    button.dataset.originalLabel = button.textContent.trim();
  }
  return button.dataset.originalLabel;
}

function resetButtonState(button, label = '') {
  if (!button) return;
  const original = ensureButtonLabel(button);
  button.disabled = false;
  button.removeAttribute('aria-busy');
  button.classList.remove('is-busy', 'is-success', 'is-error');
  button.textContent = label || original;
}

function flashButtonState(button, label, state = 'success', duration = 1400) {
  if (!button) return;
  const original = ensureButtonLabel(button);
  button.disabled = true;
  button.classList.remove('is-busy', 'is-success', 'is-error');
  button.classList.add(`is-${state}`);
  button.textContent = label;
  setTimeout(() => {
    resetButtonState(button, original);
  }, duration);
}

async function runWithBusyButton(button, {
  busyLabel = '处理中...',
  successLabel = '已完成',
  errorLabel = '失败',
  minBusyMs = BUTTON_MIN_BUSY_MS,
} = {}, task) {
  if (!button) {
    return task();
  }
  const original = ensureButtonLabel(button);
  const startedAt = Date.now();
  button.disabled = true;
  button.setAttribute('aria-busy', 'true');
  button.classList.remove('is-success', 'is-error');
  button.classList.add('is-busy');
  button.textContent = busyLabel;
  try {
    const result = await task();
    const remaining = minBusyMs - (Date.now() - startedAt);
    if (remaining > 0) {
      await sleep(remaining);
    }
    if (button.isConnected) {
      flashButtonState(button, successLabel, 'success');
    }
    return result;
  } catch (error) {
    const remaining = minBusyMs - (Date.now() - startedAt);
    if (remaining > 0) {
      await sleep(remaining);
    }
    if (button.isConnected) {
      flashButtonState(button, errorLabel, 'error');
    }
    throw error;
  } finally {
    button.removeAttribute('aria-busy');
    if (button.classList.contains('is-busy')) {
      resetButtonState(button, original);
    }
  }
}

async function writeClipboardText(text) {
  const value = String(text ?? '');

  if (navigator.clipboard?.writeText && window.isSecureContext) {
    try {
      await navigator.clipboard.writeText(value);
      return true;
    } catch (error) {
      console.warn('Clipboard API failed, falling back to execCommand copy.', error);
    }
  }

  const textarea = document.createElement('textarea');
  textarea.value = value;
  textarea.setAttribute('readonly', '');
  textarea.style.position = 'fixed';
  textarea.style.top = '0';
  textarea.style.left = '-9999px';
  textarea.style.opacity = '0';
  textarea.style.pointerEvents = 'none';

  document.body.appendChild(textarea);

  const selection = document.getSelection();
  const ranges = [];
  if (selection) {
    for (let index = 0; index < selection.rangeCount; index += 1) {
      ranges.push(selection.getRangeAt(index).cloneRange());
    }
  }

  textarea.focus({ preventScroll: true });
  textarea.select();
  textarea.setSelectionRange(0, textarea.value.length);

  let copied = false;
  try {
    copied = document.execCommand('copy');
  } finally {
    textarea.remove();
    if (selection) {
      selection.removeAllRanges();
      ranges.forEach((range) => selection.addRange(range));
    }
  }

  if (!copied) {
    throw new Error('Clipboard copy command was rejected');
  }

  return true;
}

async function copyCode(elementId, button) {
  const source = document.getElementById(elementId);
  if (!source) {
    flashButtonState(button, '未找到', 'error');
    return;
  }

  try {
    await writeClipboardText(source.textContent);
    flashButtonState(button, '已复制', 'success');
  } catch (error) {
    console.error(`Copy failed for #${elementId}`, error);
    flashButtonState(button, '复制失败', 'error');
  }
}

async function copyMySearchEnv(button) {
  try {
    const value = buildMySearchEnv(latestMySearch || {}, latestSocial || {}, { includeSecret: true });
    await writeClipboardText(value);
    flashButtonState(button, '已复制', 'success');
  } catch (error) {
    console.error('Copy failed for MySearch .env', error);
    flashButtonState(button, '复制失败', 'error');
  }
}

async function copyEnvAndRevealInstall(button) {
  const installBlock = document.getElementById('mysearch-install-cmd');
  try {
    const value = buildMySearchEnv(latestMySearch || {}, latestSocial || {}, { includeSecret: true });
    await writeClipboardText(value);
    if (installBlock) {
      setQuickstartTab('install', false);
      installBlock.scrollIntoView({ behavior: 'smooth', block: 'center' });
    }
    flashButtonState(button, '已复制并定位', 'success');
  } catch (error) {
    console.error('Copy-and-scroll failed for MySearch quickstart', error);
    flashButtonState(button, '操作失败', 'error');
  }
}

async function copyText(value, button) {
  try {
    await writeClipboardText(value);
    flashButtonState(button, '已复制', 'success');
  } catch (error) {
    console.error('Copy failed for inline value', error);
    flashButtonState(button, '复制失败', 'error');
  }
}

async function copyTokenById(service, tokenId, button) {
  const token = (getServicePayload(service)?.tokens || []).find((item) => Number(item.id) === Number(tokenId));
  if (!token?.token) {
    flashButtonState(button, '未找到', 'error');
    return;
  }
  await copyText(token.token, button);
}

document.addEventListener('keydown', (event) => {
  if ((event.metaKey || event.ctrlKey) && !event.altKey && (event.key === 'k' || event.key === 'K')) {
    event.preventDefault();
    toggleCommandPalette();
    return;
  }
  if (event.key === '?' && !event.metaKey && !event.ctrlKey && !event.altKey && !isEditableTarget(event.target)) {
    event.preventDefault();
    toggleShortcutHelp();
    return;
  }
  if ((event.key === 'l' || event.key === 'L') && !event.metaKey && !event.ctrlKey && !event.altKey && !isEditableTarget(event.target)) {
    if (!isShellVisible('dashboard') || OVERLAY_PRIORITY.some((id) => isShellVisible(id))) return;
    event.preventDefault();
    openUsageLogs();
    return;
  }
  if ((event.key === 'd' || event.key === 'D') && !event.metaKey && !event.ctrlKey && !event.altKey && !isEditableTarget(event.target)) {
    if (!isShellVisible('dashboard') || OVERLAY_PRIORITY.some((id) => isShellVisible(id))) return;
    event.preventDefault();
    openRequestDiagnostics();
    return;
  }
  if (event.key === '/' && !event.metaKey && !event.ctrlKey && !event.altKey && !isEditableTarget(event.target)) {
    if (focusOverlaySearch()) event.preventDefault();
    return;
  }
  if (handleSegmentedControlKey(event)) {
    return;
  }
  if (trapOverlayFocus(event)) {
    return;
  }
  if (event.key !== 'Escape') return;
  if (isShellVisible('command-palette')) {
    closeCommandPalette();
    return;
  }
  if (isShellVisible('shortcut-help')) {
    closeShortcutHelp();
    return;
  }
  if (isShellVisible('app-dialog')) {
    closeAppDialog(false);
    return;
  }
  if (isShellVisible('usage-logs')) {
    closeUsageLogs();
    return;
  }
  if (isShellVisible('detail-drawer')) {
    closeDetailDrawer();
    return;
  }
  if (isShellVisible('settings-modal')) {
    closeSettingsModal();
  }
});

window.addEventListener('focus', () => {
  refreshAutoThemeFromClock();
  maybeRefreshOnReturn();
});

document.addEventListener('visibilitychange', () => {
  if (!document.hidden) {
    refreshAutoThemeFromClock();
    maybeRefreshOnReturn();
  }
});

applyTheme(activeTheme);
renderServiceShells();
setAutoRefresh(autoRefreshEnabled);
initBackToTop();
document.querySelectorAll('.palette-kbd').forEach((node) => {
  node.textContent = isMacPlatform() ? '⌘K' : 'Ctrl K';
});
initWorkspaceHash();
window.addEventListener('popstate', () => {
  applyHash(window.location.hash);
});
window.addEventListener('hashchange', () => {
  applyHash(window.location.hash);
});

async function initConsole() {
  if (INITIAL_AUTHENTICATED) {
    PWD = '';
    clearStoredPasswords();
    showDashboard();
    try {
      await refresh();
    } catch (error) {
      if (error.message === 'Unauthorized') {
        showLogin();
        return;
      }
      setDashboardError(`控制台加载失败：${error.message}`);
    }
    applyInitialLogsHash();
    return;
  }

  const migrated = await migrateStoredPasswordIfNeeded();
  const hasSession = migrated || await hasServerSession();
  if (!hasSession) {
    showLogin();
    return;
  }
  showDashboard();
  try {
    await refresh();
  } catch (error) {
    if (error.message === 'Unauthorized') {
      showLogin();
      return;
    }
    setDashboardError(`控制台加载失败：${error.message}`);
  }
  applyInitialLogsHash();
}

initConsole();

function setActiveSettingsTab(tabName) {
  document.querySelectorAll('.settings-tab').forEach(btn => {
    btn.classList.toggle('is-active', btn.dataset.settingsTab === tabName);
    btn.setAttribute('aria-selected', btn.dataset.settingsTab === tabName ? 'true' : 'false');
    btn.setAttribute('tabindex', btn.dataset.settingsTab === tabName ? '0' : '-1');
  });
  document.querySelectorAll('.settings-tab-panel').forEach(panel => {
    const isActive = panel.dataset.settingsPanel === tabName;
    panel.classList.toggle('hidden', !isActive);
    panel.classList.toggle('is-active', isActive);
    panel.setAttribute('aria-hidden', isActive ? 'false' : 'true');
  });
}

function setQuickstartTab(tabName, focus = true) {
  const allowed = ['config', 'install', 'tokens'];
  const nextTab = allowed.includes(tabName) ? tabName : 'config';
  activeQuickstartTab = nextTab;
  document.querySelectorAll('.quickstart-tab').forEach((button) => {
    const isActive = button.dataset.quickstartTab === nextTab;
    button.classList.toggle('is-active', isActive);
    button.setAttribute('aria-selected', isActive ? 'true' : 'false');
    button.setAttribute('tabindex', isActive ? '0' : '-1');
    if (isActive && focus) button.focus({ preventScroll: true });
  });
  document.querySelectorAll('[data-quickstart-panel]').forEach((panel) => {
    const isActive = panel.dataset.quickstartPanel === nextTab;
    panel.classList.toggle('hidden', !isActive);
    panel.setAttribute('aria-hidden', isActive ? 'false' : 'true');
  });
  syncQuickstartHash(nextTab);
}


function maskToken(token) {
  if (!token) return '';
  if (token.length <= 12) return '****';
  return token.slice(0, 5) + '****' + token.slice(-4);
}


async function saveTavilySettings(event) {
  event?.preventDefault?.();
  const button = event?.submitter;
  const fields = document.getElementById('settings-tavily-fields');
  if (fields.disabled || button?.disabled) return;
  const generation = settingsLoadGeneration;
  const body = collectTavilySettingsForm();
  clearSettingsProbe('tavily');
  fields.disabled = true;

  try {
    await runWithBusyButton(button, {
      busyLabel: '保存中...',
      successLabel: '已保存',
      errorLabel: '保存失败',
    }, async () => {
      const payload = await api('PUT', '/api/settings/tavily', body);
      if (generation === settingsLoadGeneration) {
        latestSettings.tavily = payload.tavily;
        fillTavilySettingsForm(latestSettings.tavily);
        renderSettingsSummaries(latestSettings);
        setStatus('settings-tavily-status', 'Tavily 设置已保存。');
      }
    });
  } catch (error) {
    if (generation === settingsLoadGeneration) setStatus('settings-tavily-status', `保存失败：${error.message}`, true);
    return;
  } finally {
    if (generation === settingsLoadGeneration) fields.disabled = false;
  }
  await refreshAfterMutation('Tavily 设置已保存', { force: true, scope: getRefreshScopeForService('tavily') });
}
