declare const Plotly: {
  newPlot(
    element: HTMLElement,
    data: unknown[],
    layout: Record<string, unknown>,
    config?: Record<string, unknown>,
  ): Promise<unknown>;
  purge(element: HTMLElement): void;
};

interface DatasetSummary {
  id: string;
  name: string;
  created_at: string;
  row_count: number;
  column_count: number;
  chart_count: number;
  question_limit: number;
}

interface KeyValue {
  label: string;
  value: unknown;
  unit?: unknown;
  tier?: string;
  caption?: string;
}

interface StatusChip {
  label: string;
  severity?: string;
}

interface InsightItem {
  text: string;
  category?: string;
  severity?: string;
}

type InsightCategory =
  | "trend"
  | "outlier"
  | "correlation"
  | "concentration"
  | "quality"
  | "summary";

type InsightSeverity = "ok" | "info" | "attention";
type ChipSeverity = "ok" | "info" | "attention";

interface ChartFigure {
  data?: unknown[];
  layout?: Record<string, unknown>;
}

interface ChartItem {
  id: string;
  title: string;
  question?: string;
  section?: string;
  takeaway?: string;
  figure?: ChartFigure | null;
}

interface DashboardDef {
  id: string;
  section: string;
  title: string;
  description: string;
  chart_ids: string[];
  headline?: string;
  status_chips?: StatusChip[];
  kpi_labels?: string[];
}

interface ColumnProfile {
  name: string;
  dtype: string;
  semantic_type: string;
  count: number;
  missing: number;
  missing_pct: number;
  distinct: number;
  examples: unknown;
  min: unknown;
  max: unknown;
  mean: unknown;
}

interface CleaningAction {
  rule: string;
  column?: string | null;
  rows_affected: number;
  detail: string;
}

interface DashboardPayload {
  id: string;
  name: string;
  created_at: string;
  summary: {
    row_count: number;
    column_count: number;
    duplicate_rows: number;
    rows_removed_by_cleaning: number;
    chart_count: number;
  };
  key_values: KeyValue[];
  charts: ChartItem[];
  insights: string[];
  insight_items?: InsightItem[];
  profile: {
    row_count: number;
    column_count: number;
    duplicate_rows: number;
    columns: ColumnProfile[];
  };
  cleaning_log: CleaningAction[];
  ai: {
    default_question: string;
    question_limit: number;
  };
  dashboards?: DashboardDef[];
}

interface QuestionAnswer {
  conversation_id: string;
  question: string;
  answer: string;
  sources: string[];
  grounded: boolean;
  question_count: number;
  question_limit: number;
  remaining: number;
  is_default: boolean;
}

interface LimitError {
  detail: string;
  limit: number;
  question_count: number;
}

interface FetchResult {
  status: number;
  body: unknown;
}

interface Account {
  id: string;
  role: string;
  role_label?: string;
}

interface AccountsResponse {
  accounts: Account[];
}

type SettingsSectionId = "account" | "ai-questions" | "design" | "data-workspace" | "about";
type ThemeId = "dark" | "light";

interface SettingsSectionDef {
  id: SettingsSectionId;
  title: string;
  group: string;
}

const SETTINGS_SECTIONS: SettingsSectionDef[] = [
  { id: "account", title: "Account", group: "Preferences" },
  { id: "ai-questions", title: "AI & questions", group: "Preferences" },
  { id: "design", title: "Design", group: "Preferences" },
  { id: "data-workspace", title: "Data & workspace", group: "Workspace" },
  { id: "about", title: "About", group: "Workspace" },
];

const DEFAULT_SETTINGS_SECTION: SettingsSectionId = "account";

interface DatasetListResponse {
  datasets: DatasetSummary[];
}

interface TableCell {
  text: string;
  className?: string;
}

// Chart data palette (semantic roles stay in CSS/UI):
// yellow, orange, coral, purple rotate per chart/dashboard; multi-series / color-coded
// traces use distinct palette entries; single-series bars use per-category palette colors.
// Each theme supplies its own readable palette and Plotly tokens (dark default / Look-A light).
interface ChartThemeSpec {
  palette: string[];
  oldColors: Record<string, string>;
  text: string;
  muted: string;
  grid: string;
  hoverBg: string;
  hoverBorder: string;
  markerLine: string;
  heatmapTextScale: Array<[number, string]>;
  heatmapCountScale: Array<[number, string]>;
  heatmapTextColor: string;
}

const CHART_THEMES: Record<ThemeId, ChartThemeSpec> = {
  dark: {
    palette: ["#FFC233", "#FF8A3D", "#E8644A", "#B58CF5"],
    oldColors: {
      "#e0a800": "#FFC233",
      "#e8740c": "#FF8A3D",
      "#d64545": "#E8644A",
      "#ef5b5b": "#E8644A",
      "#7e57c2": "#B58CF5",
      "#a98bd8": "#C7A8FA",
      "#8a6d3b": "#C9BCAB",
      "#b5651d": "#E8644A",
      "#6e6962": "#A89F93",
      "#ffffff": "#14110E",
      "#f3f1ee": "#29241E",
      "#ededed": "#29241E",
      "#1c1a17": "#F3EEE7",
    },
    text: "#F3EEE7",
    muted: "#A89F93",
    grid: "#3A332B",
    hoverBg: "#29241E",
    hoverBorder: "#3A332B",
    markerLine: "#14110E",
    heatmapTextScale: [
      [0, "#9270D0"],
      [0.35, "#A89F93"],
      [0.75, "#FFC233"],
      [1, "#E8644A"],
    ],
    heatmapCountScale: [
      [0, "#29241E"],
      [0.55, "#A89F93"],
      [0.8, "#FFC233"],
      [1, "#E8644A"],
    ],
    heatmapTextColor: "#14110E",
  },
  light: {
    palette: ["#E0A800", "#E8740C", "#D64545", "#7E57C2"],
    oldColors: {
      "#e0a800": "#E0A800",
      "#e8740c": "#E8740C",
      "#d64545": "#D64545",
      "#ef5b5b": "#D64545",
      "#7e57c2": "#7E57C2",
      "#a98bd8": "#A98BD8",
      "#8a6d3b": "#8A6D3B",
      "#b5651d": "#B5651D",
      "#6e6962": "#6E6962",
      "#ffffff": "#FFFFFF",
      "#f3f1ee": "#EDEDED",
      "#ededed": "#EDEDED",
      "#1c1a17": "#1C1A17",
    },
    text: "#1C1A17",
    muted: "#6E6962",
    grid: "#D6D3CE",
    hoverBg: "#FFFFFF",
    hoverBorder: "#D6D3CE",
    markerLine: "#FFFFFF",
    heatmapTextScale: [
      [0, "#7E57C2"],
      [0.35, "#A98BD8"],
      [0.75, "#E0A800"],
      [1, "#D64545"],
    ],
    heatmapCountScale: [
      [0, "#EDEDED"],
      [0.55, "#A98BD8"],
      [0.8, "#E0A800"],
      [1, "#D64545"],
    ],
    heatmapTextColor: "#1C1A17",
  },
};

function currentChartTheme(): ChartThemeSpec {
  return activeTheme === "light" ? CHART_THEMES.light : CHART_THEMES.dark;
}

const STORAGE_ACCOUNT_KEY = "company.account";
const STORAGE_THEME_KEY = "company.theme";

let currentDataset: DashboardPayload | null = null;
let conversationId = "";
let asking = false;
let limitReached = false;
let defaultQuestionText = "";
let defaultQuestion = "";
let defaultAnswered = false;
let activeAccount = "user1";
let activeTheme: ThemeId = "dark";
let activeDashboardId: string | null = null;
let settingsActive = false;
let activeSettingsSection: SettingsSectionId = DEFAULT_SETTINGS_SECTION;
let conversationCollapsed = false;
let aiWindowHidden = false;
let loadEpoch = 0;
let accountsCache: Account[] | null = null;
let accountsPromise: Promise<Account[]> | null = null;

function byId<T extends HTMLElement>(id: string): T {
  const node = document.getElementById(id);
  if (!node) {
    throw new Error(`Missing element #${id}`);
  }
  return node as T;
}

function createEl<K extends keyof HTMLElementTagNameMap>(
  tag: K,
  className?: string,
  text?: string,
): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (className) {
    node.className = className;
  }
  if (text !== undefined) {
    node.textContent = text;
  }
  return node;
}

function showError(message: string): void {
  const banner = byId<HTMLDivElement>("error-banner");
  banner.textContent = message;
  banner.hidden = false;
}

function hideError(): void {
  const banner = byId<HTMLDivElement>("error-banner");
  banner.hidden = true;
  banner.textContent = "";
}

function extractDetail(body: unknown, fallback: string): string {
  if (body && typeof body === "object" && "detail" in body) {
    const detail = (body as { detail?: unknown }).detail;
    if (typeof detail === "string" && detail.trim()) {
      return detail;
    }
    if (Array.isArray(detail)) {
      const parts = detail
        .map((item) => {
          if (item && typeof item === "object" && "msg" in item) {
            const msg = (item as { msg?: unknown }).msg;
            return typeof msg === "string" ? msg : "";
          }
          return String(item);
        })
        .filter((part) => part.trim() !== "");
      if (parts.length > 0) {
        return parts.join("; ");
      }
    } else if (detail !== undefined) {
      return JSON.stringify(detail);
    }
  }
  return fallback;
}

async function fetchJson(url: string, init: RequestInit = {}): Promise<FetchResult> {
  const headers = new Headers(init.headers);
  headers.set("Accept", "application/json");
  headers.set("X-COMPANY-ACCOUNT", activeAccount);
  if (init.body !== undefined && init.body !== null) {
    headers.set("Content-Type", "application/json");
  }
  const response = await fetch(url, { ...init, headers });
  const text = await response.text();
  let body: unknown = null;
  if (text) {
    try {
      body = JSON.parse(text);
    } catch {
      body = { detail: text.slice(0, 500) };
    }
  }
  return { status: response.status, body };
}

function readStoredAccount(): string | null {
  try {
    const value = window.localStorage.getItem(STORAGE_ACCOUNT_KEY);
    return value && value.trim() ? value.trim() : null;
  } catch {
    return null;
  }
}

function storeAccount(accountId: string): void {
  try {
    window.localStorage.setItem(STORAGE_ACCOUNT_KEY, accountId);
  } catch {
    // localStorage unavailable: keep the in-memory account for this page.
  }
}

function clearStoredAccount(): void {
  try {
    window.localStorage.removeItem(STORAGE_ACCOUNT_KEY);
  } catch {
    // localStorage unavailable: nothing to clear.
  }
}

function readStoredTheme(): ThemeId {
  try {
    const value = window.localStorage.getItem(STORAGE_THEME_KEY);
    return value === "light" ? "light" : "dark";
  } catch {
    return "dark";
  }
}

function storeTheme(theme: ThemeId): void {
  try {
    window.localStorage.setItem(STORAGE_THEME_KEY, theme);
  } catch {
    // localStorage unavailable: keep the in-memory theme for this page.
  }
}

function applyTheme(theme: ThemeId, persist = true): void {
  activeTheme = theme === "light" ? "light" : "dark";
  document.documentElement.dataset.theme = activeTheme;
  if (persist) {
    storeTheme(activeTheme);
  }
  if (!settingsActive && currentDataset && activeDashboardId) {
    const dashboards = normalizeDashboards(currentDataset);
    const selected =
      dashboards.find((dashboard) => dashboard.id === activeDashboardId) ?? dashboards[0];
    if (selected) {
      void renderActiveDashboard(currentDataset, selected);
    }
  }
}

function roleLabel(role: string, providedLabel?: string): string {
  const fromServer = (providedLabel ?? "").trim();
  if (fromServer) {
    return fromServer;
  }
  const clean = (role ?? "").trim();
  if (!clean) {
    return "—";
  }
  const known: Record<string, string> = {
    ceo: "CEO",
    leader: "Leader",
    data_analyst: "Data Analyst",
  };
  const mapped = known[clean.toLowerCase()];
  if (mapped) {
    return mapped;
  }
  return clean
    .replace(/[_-]+/g, " ")
    .split(/\s+/)
    .filter(Boolean)
    .map((word) => word.charAt(0).toUpperCase() + word.slice(1).toLowerCase())
    .join(" ");
}

function accountInitials(accountId: string): string {
  const clean = (accountId ?? "").trim();
  const match = /^user(\d+)$/i.exec(clean);
  if (match && match[1]) {
    return `U${match[1]}`;
  }
  const letters = clean.replace(/[^a-zA-Z0-9]/g, "");
  if (!letters) {
    return "?";
  }
  return letters.slice(0, 2).toUpperCase();
}

function roleBadgeClass(role: string): string {
  const clean = (role ?? "").trim().toLowerCase();
  return clean === "ceo"
    ? "role-badge role-badge--highlight"
    : "role-badge role-badge--neutral";
}

function findAccount(accountId: string): Account | undefined {
  return accountsCache?.find((account) => account.id === accountId);
}

function accountRoleText(): string {
  const account = findAccount(activeAccount);
  if (account) {
    return roleLabel(account.role, account.role_label);
  }
  return accountsCache ? "Unknown" : "Account";
}

function updateAccountChrome(): void {
  const roleText = accountRoleText();
  byId<HTMLSpanElement>("account-avatar").textContent = accountInitials(activeAccount);
  byId<HTMLSpanElement>("account-button-id").textContent = activeAccount;
  byId<HTMLSpanElement>("account-button-role").textContent = roleText;
  byId<HTMLSpanElement>("account-menu-avatar").textContent = accountInitials(activeAccount);
  byId<HTMLSpanElement>("account-menu-id").textContent = activeAccount;
  byId<HTMLSpanElement>("account-menu-role").textContent = roleText;
}

async function fetchAccounts(force = false): Promise<Account[]> {
  if (accountsCache && !force) {
    return accountsCache;
  }
  if (accountsPromise && !force) {
    return accountsPromise;
  }
  const request = (async (): Promise<Account[]> => {
    const response = await fetchJson("/api/accounts");
    if (response.status !== 200) {
      const detail = extractDetail(response.body, `HTTP ${response.status}`);
      throw new Error(`Could not load accounts (${response.status}): ${detail}`);
    }
    const body = response.body as Partial<AccountsResponse> | null;
    const rawList: unknown[] = body && Array.isArray(body.accounts) ? body.accounts : [];
    const accounts: Account[] = [];
    for (const item of rawList) {
      if (item && typeof item === "object") {
        const record = item as Record<string, unknown>;
        if (typeof record.id === "string" && typeof record.role === "string") {
          accounts.push({
            id: record.id,
            role: record.role,
            role_label:
              typeof record.role_label === "string" ? record.role_label : undefined,
          });
        }
      }
    }
    accountsCache = accounts;
    updateAccountChrome();
    return accounts;
  })();
  accountsPromise = request;
  try {
    return await request;
  } finally {
    if (accountsPromise === request) {
      accountsPromise = null;
    }
  }
}

function formatNumber(value: number, maxFractionDigits = 2): string {
  if (!Number.isFinite(value)) {
    return "—";
  }
  if (Number.isInteger(value)) {
    return value.toLocaleString("en-US", { maximumFractionDigits: 0 });
  }
  const abs = Math.abs(value);
  const digits = abs > 0 && abs < 0.01 ? Math.max(maxFractionDigits, 4) : maxFractionDigits;
  return value.toLocaleString("en-US", { maximumFractionDigits: digits });
}

function groupIntegerDigits(digits: string): string {
  return digits.replace(/\B(?=(\d{3})+(?!\d))/g, ",");
}

function formatInlineNumberToken(token: string, fraction?: string): string {
  const negative = token.startsWith("-");
  const unsigned = negative ? token.slice(1) : token;
  const hadGrouping = unsigned.includes(",");
  const digits = unsigned.replace(/,/g, "");
  if (/^0\d/.test(digits)) {
    return token;
  }
  if (!fraction) {
    if (hadGrouping || digits.length < 5) {
      return token;
    }
    return `${negative ? "-" : ""}${groupIntegerDigits(digits)}`;
  }
  if (hadGrouping && fraction.length <= 2) {
    return `${token}.${fraction}`;
  }
  const numeric = Number(`${negative ? "-" : ""}${digits}.${fraction}`);
  if (!Number.isFinite(numeric)) {
    return token;
  }
  const abs = Math.abs(numeric);
  const maxDigits = abs > 0 && abs < 0.01 ? 4 : 2;
  const rounded = Number(numeric.toFixed(maxDigits));
  if (digits.length === 4 && /^(?:19|20)\d{2}$/.test(digits)) {
    return rounded.toString();
  }
  return rounded.toLocaleString("en-US", { maximumFractionDigits: maxDigits });
}

function humanizeInlineNumbers(text: string): string {
  if (!text) {
    return text;
  }
  const withPercents = text.replace(
    /(^|[^\w.,/-])(-?\d+(?:,\d{3})*(?:\.\d+)?)%/g,
    (match: string, prefix: string, numberText: string): string => {
      const numeric = Number(numberText.replace(/,/g, ""));
      if (!Number.isFinite(numeric)) {
        return match;
      }
      return `${prefix}${formatNumber(numeric, 1)}%`;
    },
  );
  return withPercents.replace(
    /(^|[^\w.,/-])(-?\d{1,3}(?:,\d{3})+|-?\d+)(?:\.(\d+))?(?![\w./-])/g,
    (match: string, prefix: string, token: string, fraction?: string): string =>
      prefix + formatInlineNumberToken(token, fraction),
  );
}

function formatValue(value: unknown): string {
  if (value === null || value === undefined) {
    return "—";
  }
  if (typeof value === "number") {
    if (!Number.isFinite(value)) {
      return "—";
    }
    return formatNumber(value);
  }
  if (typeof value === "boolean") {
    return value ? "true" : "false";
  }
  if (Array.isArray(value)) {
    return value.length === 0 ? "—" : value.map((item) => formatValue(item)).join(", ");
  }
  if (typeof value === "object") {
    return JSON.stringify(value);
  }
  const text = String(value);
  return text.trim() === "" ? "—" : text;
}

function formatPercent(value: unknown): string {
  if (typeof value === "number" && Number.isFinite(value)) {
    return `${formatNumber(value, 1)}%`;
  }
  return formatValue(value);
}

function formatKpiDisplay(value: unknown, unit: unknown): { value: string; unit: string } {
  const unitText = unit === null || unit === undefined ? "" : String(unit).trim();
  if (typeof value === "number" && Number.isFinite(value)) {
    if (unitText === "%") {
      return { value: `${formatNumber(value, 1)}%`, unit: "" };
    }
    return { value: formatNumber(value), unit: unitText };
  }
  return { value: formatValue(value), unit: unitText };
}

function formatDateTime(value: string): string {
  const date = new Date(value);
  if (Number.isNaN(date.getTime())) {
    return value || "—";
  }
  return date.toLocaleString("en-US", { dateStyle: "medium", timeStyle: "short" });
}

function generateId(): string {
  if (typeof crypto !== "undefined" && typeof crypto.randomUUID === "function") {
    return crypto.randomUUID();
  }
  const random = Math.random().toString(16).slice(2);
  return `conv-${Date.now().toString(16)}-${random}`;
}

function initConversation(accountId: string, datasetId: string): void {
  const key = `company.conv.${accountId}.${datasetId}`;
  let stored: string | null = null;
  try {
    stored = window.sessionStorage.getItem(key);
  } catch {
    stored = null;
  }
  if (!stored) {
    stored = generateId();
    try {
      window.sessionStorage.setItem(key, stored);
    } catch {
      // sessionStorage unavailable: keep the in-memory id for this page.
    }
  }
  conversationId = stored;
}

function cloneJson<T>(value: T): T {
  return JSON.parse(JSON.stringify(value)) as T;
}

function mapOldPalette(
  value: unknown,
  mapping: Record<string, string> = currentChartTheme().oldColors,
): unknown {
  if (typeof value === "string") {
    const mapped = mapping[value.trim().toLowerCase()];
    return mapped ?? value;
  }
  if (Array.isArray(value)) {
    return value.map((item) => mapOldPalette(item, mapping));
  }
  if (value && typeof value === "object") {
    const result: Record<string, unknown> = {};
    for (const [key, item] of Object.entries(value as Record<string, unknown>)) {
      result[key] = mapOldPalette(item, mapping);
    }
    return result;
  }
  return value;
}

function asRecord(value: unknown): Record<string, unknown> {
  if (value && typeof value === "object" && !Array.isArray(value)) {
    return { ...(value as Record<string, unknown>) };
  }
  return {};
}

function isTemporalBarLabel(value: unknown): boolean {
  return typeof value === "string" && /^\d{4}(?:-\d{2}){1,2}$/.test(value.trim());
}

function paletteColorAt(index: number, offset = 0): string {
  const palette = currentChartTheme().palette;
  return palette[(index + offset) % palette.length] ?? palette[0] ?? "#E8644A";
}

function chartPaletteOffset(seed?: string): number {
  const paletteLength = currentChartTheme().palette.length;
  if (!seed) {
    return 0;
  }
  const match = /(\d+)\s*$/.exec(seed);
  if (match && match[1]) {
    const parsed = Number.parseInt(match[1], 10);
    if (Number.isFinite(parsed)) {
      return Math.max(parsed - 1, 0) % paletteLength;
    }
  }
  let hash = 0;
  for (let index = 0; index < seed.length; index += 1) {
    hash = (hash * 31 + seed.charCodeAt(index)) >>> 0;
  }
  return hash % paletteLength;
}

function darkenTrace(
  rawTrace: unknown,
  traceIndex: number,
  traceCount: number,
  offset: number,
): Record<string, unknown> {
  const theme = currentChartTheme();
  const trace = mapOldPalette(rawTrace, theme.oldColors) as Record<string, unknown>;
  if (!trace || typeof trace !== "object") {
    return {};
  }
  const singleSeries = traceCount <= 1;
  const traceColor = singleSeries
    ? paletteColorAt(0, offset)
    : paletteColorAt(traceIndex, offset);
  if (trace.type === "heatmap") {
    const hasCellText =
      typeof trace.texttemplate === "string" || Array.isArray(trace.text);
    trace.colorscale = hasCellText
      ? theme.heatmapTextScale.map(([position, color]) => [position, color])
      : theme.heatmapCountScale.map(([position, color]) => [position, color]);
    if (hasCellText) {
      trace.textfont = { ...asRecord(trace.textfont), color: theme.heatmapTextColor };
    }
    return trace;
  }

  const marker = asRecord(trace.marker);
  if (trace.type === "bar") {
    const xValues = Array.isArray(trace.x) ? trace.x : [];
    const categoryBars =
      singleSeries &&
      xValues.length > 1 &&
      xValues.every((value) => !isTemporalBarLabel(value));
    marker.color = categoryBars
      ? xValues.map((_, index) => paletteColorAt(index, offset))
      : traceColor;
    if (marker.line && typeof marker.line === "object") {
      marker.line = { ...asRecord(marker.line), color: theme.markerLine };
    }
    trace.marker = marker;
    return trace;
  }

  if (trace.type === "histogram") {
    marker.color = traceColor;
    if (marker.line && typeof marker.line === "object") {
      marker.line = { ...asRecord(marker.line), color: theme.markerLine };
    }
    trace.marker = marker;
    return trace;
  }

  if (trace.type === "scatter") {
    const line = asRecord(trace.line);
    line.color = traceColor;
    trace.line = line;
    const mappedMarkerColor = marker.color;
    if (Array.isArray(mappedMarkerColor) && mappedMarkerColor.length > 1) {
      // Keep explicit color-encoded scatter points; mapOldPalette already converted them.
    } else {
      marker.color = traceColor;
    }
    if (marker.line && typeof marker.line === "object") {
      marker.line = { ...asRecord(marker.line), color: theme.markerLine };
    }
    trace.marker = marker;
    return trace;
  }

  if (trace.type === "box") {
    marker.color = traceColor;
    if (marker.line && typeof marker.line === "object") {
      marker.line = { ...asRecord(marker.line), color: theme.markerLine };
    }
    trace.marker = marker;
    trace.line = { ...asRecord(trace.line), color: traceColor };
    return trace;
  }

  if (Object.keys(marker).length > 0) {
    marker.color = traceColor;
    trace.marker = marker;
  }
  if (trace.line && typeof trace.line === "object") {
    trace.line = { ...asRecord(trace.line), color: traceColor };
  }
  return trace;
}

function buildThemedFigure(
  figure: ChartFigure | null | undefined,
  seed?: string,
): {
  data: Array<Record<string, unknown>>;
  layout: Record<string, unknown>;
} {
  const theme = currentChartTheme();
  const offset = chartPaletteOffset(seed);
  const rawData = figure && Array.isArray(figure.data) ? figure.data : [];
  const data = rawData.map((trace, index) =>
    darkenTrace(trace, index, rawData.length, offset),
  );
  const baseLayout =
    figure && figure.layout && typeof figure.layout === "object"
      ? cloneJson(figure.layout)
      : {};
  const layout: Record<string, unknown> = { ...baseLayout };

  layout.template = {
    layout: {
      paper_bgcolor: "rgba(0,0,0,0)",
      plot_bgcolor: "rgba(0,0,0,0)",
      font: { color: theme.text, family: "Noto Sans, Inter, sans-serif", size: 13 },
      title: { font: { color: theme.text } },
      colorway: [...theme.palette],
      xaxis: {
        gridcolor: theme.grid,
        zerolinecolor: theme.grid,
        linecolor: theme.grid,
        tickfont: { color: theme.muted },
        title: { font: { color: theme.muted } },
        automargin: true,
      },
      yaxis: {
        gridcolor: theme.grid,
        zerolinecolor: theme.grid,
        linecolor: theme.grid,
        tickfont: { color: theme.muted },
        title: { font: { color: theme.muted } },
        automargin: true,
      },
      legend: {
        bgcolor: "rgba(0,0,0,0)",
        font: { color: theme.text },
        orientation: "h",
      },
      hoverlabel: {
        bgcolor: theme.hoverBg,
        bordercolor: theme.hoverBorder,
        font: { color: theme.text },
      },
    },
  };
  layout.paper_bgcolor = "rgba(0,0,0,0)";
  layout.plot_bgcolor = "rgba(0,0,0,0)";
  layout.colorway = [...theme.palette];
  layout.autosize = true;
  layout.font = { ...asRecord(layout.font), color: theme.text };

  // The chart card already shows the title, so drop Plotly's duplicate title.
  delete layout.title;
  layout.margin = { ...asRecord(layout.margin), t: 32 };

  const legend = asRecord(layout.legend);
  layout.legend = {
    ...legend,
    bgcolor: "rgba(0,0,0,0)",
    font: { ...asRecord(legend.font), color: theme.text },
  };
  layout.hoverlabel = {
    bgcolor: theme.hoverBg,
    bordercolor: theme.hoverBorder,
    font: { color: theme.text },
  };

  for (const key of Object.keys(layout)) {
    if (!/^[xy]axis\d*$/.test(key)) {
      continue;
    }
    const axis = asRecord(layout[key]);
    axis.tickfont = { ...asRecord(axis.tickfont), color: theme.muted };
    if (axis.title && typeof axis.title === "object") {
      const axisTitle = asRecord(axis.title);
      axis.title = {
        ...axisTitle,
        font: { ...asRecord(axisTitle.font), color: theme.muted },
      };
    } else if (typeof axis.title === "string") {
      axis.title = { text: axis.title, font: { color: theme.muted } };
    } else {
      axis.title = { font: { color: theme.muted } };
    }
    axis.gridcolor = theme.grid;
    axis.zerolinecolor = theme.grid;
    axis.linecolor = theme.grid;
    axis.tickcolor = theme.grid;
    axis.automargin = true;
    layout[key] = axis;
  }

  if (Array.isArray(layout.annotations)) {
    layout.annotations = layout.annotations.map((annotation) => {
      if (!annotation || typeof annotation !== "object") {
        return annotation;
      }
      const ann = asRecord(annotation);
      return { ...ann, font: { ...asRecord(ann.font), color: theme.muted } };
    });
  }

  return { data, layout };
}

function normalizeDashboards(payload: DashboardPayload): DashboardDef[] {
  const rawDashboards: unknown[] = Array.isArray(payload.dashboards)
    ? payload.dashboards
    : [];
  const dashboards: DashboardDef[] = [];
  const seen = new Set<string>();
  for (const item of rawDashboards) {
    if (!item || typeof item !== "object") {
      continue;
    }
    const record = item as Record<string, unknown>;
    const id = typeof record.id === "string" ? record.id.trim() : "";
    if (!id || seen.has(id)) {
      continue;
    }
    seen.add(id);
    const rawChartIds: unknown[] = Array.isArray(record.chart_ids) ? record.chart_ids : [];
    const rawChips: unknown[] = Array.isArray(record.status_chips)
      ? record.status_chips
      : [];
    const statusChips: StatusChip[] = [];
    for (const chip of rawChips) {
      if (chip && typeof chip === "object") {
        const chipRecord = chip as Record<string, unknown>;
        const label = typeof chipRecord.label === "string" ? chipRecord.label.trim() : "";
        if (label) {
          statusChips.push({
            label,
            severity:
              typeof chipRecord.severity === "string" ? chipRecord.severity : "info",
          });
        }
      }
    }
    const rawKpiLabels: unknown[] = Array.isArray(record.kpi_labels)
      ? record.kpi_labels
      : [];
    const kpiLabels = rawKpiLabels
      .map((label) => (typeof label === "string" ? label.trim() : ""))
      .filter((label) => label !== "");
    dashboards.push({
      id,
      section:
        typeof record.section === "string" && record.section.trim()
          ? record.section
          : "Dashboards",
      title:
        typeof record.title === "string" && record.title.trim() ? record.title : id,
      description: typeof record.description === "string" ? record.description : "",
      chart_ids: rawChartIds.filter((value): value is string => typeof value === "string"),
      headline:
        typeof record.headline === "string" && record.headline.trim()
          ? record.headline.trim()
          : undefined,
      status_chips: statusChips,
      kpi_labels: kpiLabels,
    });
  }
  if (dashboards.length > 0) {
    return dashboards;
  }
  const chartIds = (payload.charts ?? [])
    .map((chart) => chart.id)
    .filter((id): id is string => typeof id === "string");
  return [
    {
      id: "all-charts",
      section: "Dashboards",
      title: "All charts",
      description: "All generated charts for this dataset.",
      chart_ids: chartIds,
    },
  ];
}

function setSidebarOpen(open: boolean): void {
  const sidebar = byId<HTMLElement>("sidebar");
  const toggle = byId<HTMLButtonElement>("sidebar-toggle");
  const backdrop = byId<HTMLDivElement>("sidebar-backdrop");
  sidebar.classList.toggle("open", open);
  backdrop.classList.toggle("open", open);
  toggle.setAttribute("aria-expanded", String(open));
  toggle.setAttribute("aria-label", open ? "Close navigation" : "Open navigation");
}

function setupSidebar(): void {
  const sidebar = byId<HTMLElement>("sidebar");
  const toggle = byId<HTMLButtonElement>("sidebar-toggle");
  const backdrop = byId<HTMLDivElement>("sidebar-backdrop");
  toggle.addEventListener("click", () => {
    setSidebarOpen(!sidebar.classList.contains("open"));
  });
  backdrop.addEventListener("click", () => {
    setSidebarOpen(false);
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      setSidebarOpen(false);
    }
  });
}

function updateDashboardUrl(datasetId: string, dashboardId: string): void {
  window.history.replaceState(
    null,
    "",
    `?dataset=${encodeURIComponent(datasetId)}&dashboard=${encodeURIComponent(dashboardId)}`,
  );
}

function normalizeSettingsSection(value: string | null | undefined): SettingsSectionId {
  const match = SETTINGS_SECTIONS.find((section) => section.id === value);
  return match ? match.id : DEFAULT_SETTINGS_SECTION;
}

function updateSettingsUrl(sectionId: SettingsSectionId): void {
  const params = new URLSearchParams();
  if (currentDataset) {
    params.set("dataset", currentDataset.id);
  }
  if (activeDashboardId) {
    params.set("dashboard", activeDashboardId);
  }
  params.set("view", "settings");
  params.set("section", sectionId);
  window.history.replaceState(null, "", `?${params.toString()}`);
}

function updateSidebarActive(): void {
  for (const link of document.querySelectorAll<HTMLButtonElement>(
    ".nav-link[data-dashboard-id]",
  )) {
    const isActive = link.dataset.dashboardId === activeDashboardId;
    link.classList.toggle("active", isActive);
    if (isActive) {
      link.setAttribute("aria-current", "page");
    } else {
      link.removeAttribute("aria-current");
    }
  }
}

function renderSidebarNav(payload: DashboardPayload): void {
  const nav = byId<HTMLElement>("sidebar-nav");
  nav.setAttribute("aria-label", "Decision dashboards");
  nav.replaceChildren();
  const dashboards = normalizeDashboards(payload);
  const groups: Array<{ section: string; dashboards: DashboardDef[] }> = [];
  for (const dashboard of dashboards) {
    let group = groups.find((entry) => entry.section === dashboard.section);
    if (!group) {
      group = { section: dashboard.section, dashboards: [] };
      groups.push(group);
    }
    group.dashboards.push(dashboard);
  }
  if (groups.length === 0) {
    nav.append(createEl("p", "sidebar-nav-placeholder", "No dashboards available."));
    return;
  }
  for (const group of groups) {
    const sectionEl = createEl("div", "nav-section");
    const head = createEl("div", "nav-section-head");
    const title = createEl("p", "nav-section-title", group.section);
    const count = createEl("span", "nav-section-count", String(group.dashboards.length));
    count.setAttribute("aria-label", `${group.dashboards.length} dashboards`);
    head.append(title, count);
    const items = createEl("div", "nav-section-items");
    for (const dashboard of group.dashboards) {
      const button = createEl("button", "nav-link");
      button.type = "button";
      button.dataset.dashboardId = dashboard.id;
      button.textContent = dashboard.title;
      button.title = dashboard.title;
      button.addEventListener("click", () => {
        selectDashboard(dashboard.id);
        setSidebarOpen(false);
      });
      items.append(button);
    }
    sectionEl.append(head, items);
    nav.append(sectionEl);
  }
  updateSidebarActive();
}

function selectDashboard(dashboardId: string): void {
  if (!currentDataset) {
    return;
  }
  const dashboards = normalizeDashboards(currentDataset);
  const selected =
    dashboards.find((dashboard) => dashboard.id === dashboardId) ?? dashboards[0];
  if (!selected) {
    return;
  }
  activeDashboardId = selected.id;
  updateDashboardUrl(currentDataset.id, selected.id);
  updateSidebarActive();
  void renderActiveDashboard(currentDataset, selected);
  window.scrollTo({ top: 0 });
}

function setAccountMenuOpen(open: boolean): void {
  const menu = byId<HTMLDivElement>("account-menu");
  const button = byId<HTMLButtonElement>("account-button");
  menu.hidden = !open;
  button.setAttribute("aria-expanded", String(open));
}

function refreshBodyLock(): void {
  const locked = !byId<HTMLDivElement>("account-picker").hidden;
  document.body.classList.toggle("overlay-open", locked);
}

function updateSettingsSidebarActive(): void {
  for (const button of document.querySelectorAll<HTMLButtonElement>(
    ".nav-link[data-settings-section]",
  )) {
    const isActive = button.dataset.settingsSection === activeSettingsSection;
    button.classList.toggle("active", isActive);
    if (isActive) {
      button.setAttribute("aria-current", "page");
    } else {
      button.removeAttribute("aria-current");
    }
  }
}

function renderSettingsNav(): void {
  const nav = byId<HTMLElement>("sidebar-nav");
  nav.setAttribute("aria-label", "Settings sections");
  nav.replaceChildren();
  const groups: Array<{ section: string; items: SettingsSectionDef[] }> = [];
  for (const setting of SETTINGS_SECTIONS) {
    let group = groups.find((entry) => entry.section === setting.group);
    if (!group) {
      group = { section: setting.group, items: [] };
      groups.push(group);
    }
    group.items.push(setting);
  }
  for (const group of groups) {
    const sectionEl = createEl("div", "nav-section");
    const head = createEl("div", "nav-section-head");
    const title = createEl("p", "nav-section-title", group.section);
    const count = createEl("span", "nav-section-count", String(group.items.length));
    count.setAttribute("aria-label", `${group.items.length} settings`);
    head.append(title, count);
    const items = createEl("div", "nav-section-items");
    for (const setting of group.items) {
      const button = createEl("button", "nav-link");
      button.type = "button";
      button.dataset.settingsSection = setting.id;
      button.textContent = setting.title;
      button.title = setting.title;
      button.addEventListener("click", () => {
        selectSettingsSection(setting.id);
        setSidebarOpen(false);
      });
      items.append(button);
    }
    sectionEl.append(head, items);
    nav.append(sectionEl);
  }
  updateSettingsSidebarActive();
}

function selectSettingsSection(sectionId: string): void {
  if (!settingsActive) {
    return;
  }
  activeSettingsSection = normalizeSettingsSection(sectionId);
  updateSettingsUrl(activeSettingsSection);
  updateSettingsSidebarActive();
  renderSettingsContent();
  window.scrollTo({ top: 0 });
}

function createSettingsRow(
  label: string,
  value: string | HTMLElement,
  mono = false,
): HTMLDivElement {
  const row = createEl("div", "settings-row");
  const dt = createEl("dt", undefined, label);
  const dd = createEl("dd", mono ? "mono" : undefined);
  if (typeof value === "string") {
    dd.textContent = value;
  } else {
    dd.append(value);
  }
  row.append(dt, dd);
  return row;
}

function renderSettingsContent(): void {
  const section =
    SETTINGS_SECTIONS.find((entry) => entry.id === activeSettingsSection) ??
    SETTINGS_SECTIONS[0];
  const container = byId<HTMLDivElement>("settings-content");
  container.replaceChildren();
  document.title = `${section.title} · Settings · Data Analysis System`;

  const sectionEl = createEl("section", "settings-section");
  const head = createEl("div", "section-head");
  head.append(createEl("h2", undefined, section.title));
  sectionEl.append(head);

  if (section.id === "account") {
    const account = findAccount(activeAccount);
    const roleText = account
      ? roleLabel(account.role, account.role_label)
      : accountRoleText();
    const roleBadge = createEl(
      "span",
      account ? roleBadgeClass(account.role) : "role-badge",
      roleText,
    );
    const logoutButton = createEl("button", "settings-action", "Log out");
    logoutButton.type = "button";
    logoutButton.id = "settings-logout-btn";
    logoutButton.addEventListener("click", () => {
      logoutToAccountPicker();
    });
    const logoutValue = createEl("dd");
    logoutValue.append(logoutButton);
    const logoutRow = createEl("div", "settings-row");
    logoutRow.append(createEl("dt", undefined, "Session"), logoutValue);
    const list = createEl("dl", "settings-list");
    list.append(
      createSettingsRow("User id", activeAccount, true),
      createSettingsRow("Role", roleBadge),
      logoutRow,
    );
    const card = createEl("div", "card settings-card");
    card.append(list);
    sectionEl.append(card);
  } else if (section.id === "ai-questions") {
    const list = createEl("dl", "settings-list");
    const card = createEl("div", "card settings-card");
    if (currentDataset) {
      const limit = currentDataset.ai.question_limit;
      list.append(
        createSettingsRow("Default question", currentDataset.ai.default_question || "—"),
        createSettingsRow(
          "Question limit",
          `${limit} question${limit === 1 ? "" : "s"} per conversation`,
        ),
      );
      card.append(list);
      sectionEl.append(
        card,
        createEl(
          "p",
          "settings-note",
          "The default question is free and does not count toward the per-conversation " +
            `question limit. Up to ${limit} user question${limit === 1 ? "" : "s"} are ` +
            "allowed per conversation; when the limit is reached, the input is disabled " +
            "until a new conversation starts.",
        ),
      );
    } else {
      list.append(
        createSettingsRow("Default question", "No dataset loaded yet."),
        createSettingsRow("Question limit", "No dataset loaded yet."),
      );
      card.append(list);
      sectionEl.append(
        card,
        createEl(
          "p",
          "settings-note",
          "The default question is free and does not count toward the per-conversation " +
            "question limit. Load a dataset to see its configured default question and " +
            "question limit.",
        ),
      );
    }
  } else if (section.id === "data-workspace") {
    const list = createEl("dl", "settings-list");
    if (currentDataset) {
      const summary = currentDataset.summary;
      const cleaningCount = Array.isArray(currentDataset.cleaning_log)
        ? currentDataset.cleaning_log.length
        : 0;
      list.append(
        createSettingsRow("Dataset", currentDataset.name || "—"),
        createSettingsRow("Rows", formatValue(summary.row_count)),
        createSettingsRow("Columns", formatValue(summary.column_count)),
        createSettingsRow("Charts", formatValue(summary.chart_count)),
        createSettingsRow("Cleaning actions", formatValue(cleaningCount)),
      );
    } else {
      list.append(createSettingsRow("Dataset", "No dataset loaded yet."));
    }
    const card = createEl("div", "card settings-card");
    card.append(list);
    sectionEl.append(card);
  } else if (section.id === "design") {
    const card = createEl("div", "card settings-card settings-design-card");
    const intro = createEl(
      "p",
      "settings-design-intro",
      "Choose the dashboard appearance for this browser. Dark is the default; Light switches to clean light surfaces and light-mode charts.",
    );
    const group = createEl("div", "theme-options");
    group.setAttribute("role", "radiogroup");
    group.setAttribute("aria-label", "Appearance");
    const choices: Array<{ value: ThemeId; title: string; caption: string }> = [
      { value: "dark", title: "Dark", caption: "Warm dark surfaces (default)" },
      { value: "light", title: "Light", caption: "Clean light surfaces" },
    ];
    for (const choice of choices) {
      const optionLabel = createEl("label", "theme-option");
      const radio = createEl("input", "theme-radio");
      radio.type = "radio";
      radio.name = "theme";
      radio.value = choice.value;
      radio.checked = activeTheme === choice.value;
      radio.addEventListener("change", () => {
        if (radio.checked) {
          applyTheme(choice.value, true);
        }
      });
      const body = createEl("span", "theme-option-body");
      body.append(
        createEl("span", "theme-option-title", choice.title),
        createEl("span", "theme-option-caption", choice.caption),
      );
      optionLabel.append(radio, body);
      group.append(optionLabel);
    }
    card.append(intro, group);
    const note = createEl(
      "p",
      "settings-note",
      "The theme is saved in localStorage (company.theme) and applied to the dashboard and charts.",
    );
    sectionEl.append(card, note);
  } else {
    const card = createEl("div", "card settings-card settings-about-card");
    card.append(
      createEl("p", "settings-about-name", "Data Analysis System"),
      createEl(
        "p",
        "settings-about-text",
        "Turns a dataset into decision dashboards, charts, insights, and grounded AI answers.",
      ),
    );
    sectionEl.append(card);
  }

  container.append(sectionEl);
}

function openSettingsView(
  sectionValue: string | null = null,
  options: { updateUrl?: boolean } = {},
): void {
  activeSettingsSection = normalizeSettingsSection(sectionValue ?? activeSettingsSection);
  settingsActive = true;
  setAccountMenuOpen(false);
  byId<HTMLDivElement>("app").hidden = true;
  byId<HTMLDivElement>("settings-view").hidden = false;
  byId<HTMLButtonElement>("settings-back-btn").hidden = false;
  byId<HTMLElement>("sidebar").setAttribute("aria-label", "Settings navigation");
  document.body.classList.add("view-settings");
  renderSettingsNav();
  renderSettingsContent();
  if (options.updateUrl !== false) {
    updateSettingsUrl(activeSettingsSection);
  }
  setSidebarOpen(false);
  window.scrollTo({ top: 0 });
}

function deactivateSettingsView(): void {
  settingsActive = false;
  byId<HTMLDivElement>("settings-view").hidden = true;
  byId<HTMLButtonElement>("settings-back-btn").hidden = true;
  byId<HTMLElement>("sidebar").setAttribute("aria-label", "Dashboard navigation");
  document.body.classList.remove("view-settings");
}

function returnToDashboards(): void {
  if (!settingsActive) {
    return;
  }
  deactivateSettingsView();
  if (currentDataset) {
    byId<HTMLDivElement>("app").hidden = false;
    renderSidebarNav(currentDataset);
    const dashboards = normalizeDashboards(currentDataset);
    const selected =
      dashboards.find((dashboard) => dashboard.id === activeDashboardId) ?? dashboards[0];
    if (selected) {
      activeDashboardId = selected.id;
      updateDashboardUrl(currentDataset.id, selected.id);
      void renderActiveDashboard(currentDataset, selected);
    }
  } else {
    window.history.replaceState(null, "", "?");
  }
  setSidebarOpen(false);
  window.scrollTo({ top: 0 });
}

async function openAccountPicker(): Promise<void> {
  const overlay = byId<HTMLDivElement>("account-picker");
  const list = byId<HTMLDivElement>("account-list");
  const errorEl = byId<HTMLParagraphElement>("picker-error");
  const retry = byId<HTMLButtonElement>("picker-retry");
  overlay.hidden = false;
  refreshBodyLock();
  errorEl.hidden = true;
  errorEl.textContent = "";
  retry.hidden = true;
  list.replaceChildren(createEl("p", "picker-loading", "Loading accounts…"));
  try {
    const accounts = await fetchAccounts(true);
    list.replaceChildren();
    if (accounts.length === 0) {
      list.append(createEl("p", "empty-note", "No accounts are configured."));
      return;
    }
    for (const account of accounts) {
      const option = createEl("button", "account-option");
      option.type = "button";
      option.append(
        createEl("span", "account-avatar", accountInitials(account.id)),
        createEl("span", "account-option-id", account.id),
        createEl(
          "span",
          roleBadgeClass(account.role),
          roleLabel(account.role, account.role_label),
        ),
      );
      option.addEventListener("click", () => {
        void selectAccount(account.id);
      });
      list.append(option);
    }
    list.querySelector<HTMLButtonElement>(".account-option")?.focus({ preventScroll: true });
  } catch (error) {
    list.replaceChildren();
    const message = error instanceof Error ? error.message : String(error);
    errorEl.textContent = message;
    errorEl.hidden = false;
    retry.hidden = false;
  }
}

function logoutToAccountPicker(): void {
  clearStoredAccount();
  loadEpoch += 1;
  void openAccountPicker();
}

async function selectAccount(accountId: string): Promise<void> {
  activeAccount = accountId;
  storeAccount(accountId);
  updateAccountChrome();
  byId("account-picker").hidden = true;
  refreshBodyLock();
  await loadDashboardForAccount(null);
}

function setupAccountUi(): void {
  const button = byId<HTMLButtonElement>("account-button");
  const menu = byId<HTMLDivElement>("account-menu");
  button.addEventListener("click", (event) => {
    event.stopPropagation();
    setAccountMenuOpen(menu.hidden !== false);
  });
  document.addEventListener("click", (event) => {
    if (menu.hidden) {
      return;
    }
    const target = event.target as Node | null;
    if (target && (menu.contains(target) || button.contains(target))) {
      return;
    }
    setAccountMenuOpen(false);
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape" && !menu.hidden) {
      setAccountMenuOpen(false);
      button.focus({ preventScroll: true });
    }
  });
  byId("open-settings-btn").addEventListener("click", () => {
    setAccountMenuOpen(false);
    openSettingsView(settingsActive ? activeSettingsSection : DEFAULT_SETTINGS_SECTION);
  });
  byId("logout-btn").addEventListener("click", () => {
    setAccountMenuOpen(false);
    logoutToAccountPicker();
  });
  byId("settings-back-btn").addEventListener("click", () => {
    returnToDashboards();
  });

  byId("picker-retry").addEventListener("click", () => {
    void openAccountPicker();
  });
}

interface KpiCardData {
  label: string;
  value: unknown;
  unit?: unknown;
  caption?: string;
}

interface NormalizedInsight {
  text: string;
  category: InsightCategory;
  severity: InsightSeverity;
}

const INSIGHT_GROUP_ORDER: Array<{ category: InsightCategory; label: string }> = [
  { category: "trend", label: "Trend" },
  { category: "outlier", label: "Outliers" },
  { category: "correlation", label: "Correlation" },
  { category: "concentration", label: "Concentration" },
  { category: "quality", label: "Quality" },
  { category: "summary", label: "Summary" },
];

function normalizeSeverity(value: unknown, fallback: InsightSeverity): InsightSeverity {
  const clean = typeof value === "string" ? value.trim().toLowerCase() : "";
  if (clean === "ok" || clean === "info" || clean === "attention") {
    return clean;
  }
  return fallback;
}

function keyValueList(payload: DashboardPayload): KeyValue[] {
  return Array.isArray(payload.key_values) ? payload.key_values : [];
}

function findKeyValue(values: KeyValue[], label: string): KeyValue | undefined {
  const wanted = label.trim().toLowerCase();
  return values.find(
    (kv) =>
      kv &&
      typeof kv.label === "string" &&
      kv.label.trim().toLowerCase() === wanted,
  );
}

function keyValueToKpi(kv: KeyValue, fallbackCaption?: string): KpiCardData {
  const caption =
    typeof kv.caption === "string" && kv.caption.trim()
      ? kv.caption.trim()
      : fallbackCaption;
  return {
    label: typeof kv.label === "string" ? kv.label : "—",
    value: kv.value,
    unit: kv.unit,
    caption,
  };
}

function diagnosticKpis(payload: DashboardPayload): KpiCardData[] {
  const values = keyValueList(payload);
  const columns = Array.isArray(payload.profile?.columns) ? payload.profile.columns : [];
  const missingTotal = columns.reduce((sum, column) => {
    const missing =
      typeof column.missing === "number" && Number.isFinite(column.missing)
        ? column.missing
        : 0;
    return sum + missing;
  }, 0);
  const rowsKv = findKeyValue(values, "Rows");
  const columnsKv = findKeyValue(values, "Columns");
  const duplicatesKv = findKeyValue(values, "Duplicate rows");
  const missingKv = findKeyValue(values, "Missing cells");
  return [
    rowsKv
      ? keyValueToKpi(rowsKv, "rows after cleaning")
      : {
          label: "Rows",
          value: payload.profile?.row_count ?? payload.summary?.row_count,
          caption: "rows after cleaning",
        },
    columnsKv
      ? keyValueToKpi(columnsKv, "columns in dataset")
      : {
          label: "Columns",
          value: payload.profile?.column_count ?? payload.summary?.column_count,
          caption: "columns in dataset",
        },
    duplicatesKv
      ? keyValueToKpi(duplicatesKv, "exact duplicates in raw data")
      : {
          label: "Duplicate rows",
          value: payload.summary?.duplicate_rows,
          caption: "exact duplicates in raw data",
        },
    missingKv
      ? keyValueToKpi(missingKv, "missing values across columns")
      : {
          label: "Missing cells",
          value: missingTotal,
          caption: "missing values across columns",
        },
  ];
}

function selectKpis(payload: DashboardPayload, dashboard: DashboardDef): KpiCardData[] {
  const values = keyValueList(payload);
  if (dashboard.id === "analyst-data-quality") {
    const labels = Array.isArray(dashboard.kpi_labels) ? dashboard.kpi_labels : [];
    const selected: KpiCardData[] = [];
    for (const label of labels) {
      if (selected.length >= 4) {
        break;
      }
      const match = findKeyValue(values, label);
      if (match) {
        selected.push(keyValueToKpi(match));
      }
    }
    return selected.length > 0 ? selected : diagnosticKpis(payload);
  }

  const selected: KpiCardData[] = [];
  const labels = Array.isArray(dashboard.kpi_labels) ? dashboard.kpi_labels : [];
  for (const label of labels) {
    if (selected.length >= 4) {
      break;
    }
    const match = findKeyValue(values, label);
    if (
      match &&
      !selected.some((item) => item.label.trim().toLowerCase() === match.label.trim().toLowerCase())
    ) {
      selected.push(keyValueToKpi(match));
    }
  }
  if (selected.length > 0) {
    return selected;
  }
  const primary = values.filter(
    (kv) =>
      typeof kv.tier === "string" && kv.tier.trim().toLowerCase() === "primary",
  );
  const fallback = primary.length > 0 ? primary : values;
  return fallback.slice(0, 4).map((kv) => keyValueToKpi(kv));
}

function headlineFor(payload: DashboardPayload, dashboard: DashboardDef): string {
  if (typeof dashboard.headline === "string" && dashboard.headline.trim()) {
    return dashboard.headline.trim();
  }
  const insightItems = Array.isArray(payload.insight_items)
    ? payload.insight_items
    : [];
  for (const item of insightItems) {
    if (item && typeof item.text === "string" && item.text.trim()) {
      return item.text.trim();
    }
  }
  const legacyInsights = Array.isArray(payload.insights) ? payload.insights : [];
  for (const insight of legacyInsights) {
    if (typeof insight === "string" && insight.trim()) {
      return insight.trim();
    }
  }
  return dashboard.description || "Key metrics and charts for this dashboard.";
}

function statusChipsFor(
  payload: DashboardPayload,
  dashboard: DashboardDef,
): Array<{ label: string; severity: ChipSeverity }> {
  const provided = Array.isArray(dashboard.status_chips) ? dashboard.status_chips : [];
  const chips: Array<{ label: string; severity: ChipSeverity }> = [];
  for (const chip of provided) {
    if (!chip || typeof chip.label !== "string" || !chip.label.trim()) {
      continue;
    }
    chips.push({
      label: chip.label.trim(),
      severity: normalizeSeverity(chip.severity, "info"),
    });
  }
  if (chips.length > 0) {
    return chips.slice(0, 6);
  }

  // Fallback status chips derived from existing payload until backend chips land.
  const summary = payload.summary;
  const duplicateRows = summary?.duplicate_rows;
  if (typeof duplicateRows === "number" && Number.isFinite(duplicateRows)) {
    chips.push(
      duplicateRows > 0
        ? {
            label: `${formatValue(duplicateRows)} duplicate rows`,
            severity: "attention",
          }
        : { label: "No duplicate rows", severity: "ok" },
    );
  }
  const cleaned = summary?.rows_removed_by_cleaning;
  if (typeof cleaned === "number" && Number.isFinite(cleaned) && cleaned > 0) {
    chips.push({ label: `${formatValue(cleaned)} rows cleaned`, severity: "info" });
  }
  const columns = Array.isArray(payload.profile?.columns) ? payload.profile.columns : [];
  if (columns.length > 0) {
    const missingTotal = columns.reduce((sum, column) => {
      const missing =
        typeof column.missing === "number" && Number.isFinite(column.missing)
          ? column.missing
          : 0;
      return sum + missing;
    }, 0);
    chips.push(
      missingTotal > 0
        ? {
            label: `${formatValue(missingTotal)} missing cells`,
            severity: "attention",
          }
        : { label: "No missing cells", severity: "ok" },
    );
  }
  const chartCount = summary?.chart_count;
  if (typeof chartCount === "number" && Number.isFinite(chartCount)) {
    chips.push({
      label: `${formatValue(chartCount)} chart${chartCount === 1 ? "" : "s"} ready`,
      severity: "info",
    });
  }
  return chips;
}

function renderDashboardHero(payload: DashboardPayload, dashboard: DashboardDef): void {
  const headlineEl = byId<HTMLParagraphElement>("dashboard-headline");
  const headline = humanizeInlineNumbers(headlineFor(payload, dashboard));
  headlineEl.textContent = headline;
  headlineEl.hidden = !headline;

  const chipsWrap = byId<HTMLDivElement>("status-chips");
  chipsWrap.replaceChildren();
  const chips = statusChipsFor(payload, dashboard);
  for (const chip of chips) {
    chipsWrap.append(
      createEl("span", `status-chip status-chip--${chip.severity}`, chip.label),
    );
  }
  chipsWrap.hidden = chips.length === 0;
}

function renderKpis(payload: DashboardPayload, dashboard: DashboardDef): void {
  const section = byId<HTMLElement>("kpi-section");
  const grid = byId<HTMLDivElement>("kpi-grid");
  grid.replaceChildren();
  const kpis = selectKpis(payload, dashboard);
  if (kpis.length === 0) {
    section.hidden = true;
    return;
  }
  section.hidden = false;
  for (const kv of kpis) {
    const card = createEl("article", "card kpi-card");
    const row = createEl("div", "kpi-value-row");
    const display = formatKpiDisplay(kv.value, kv.unit);
    row.append(createEl("span", "kpi-value", display.value));
    if (display.unit !== "") {
      row.append(createEl("span", "kpi-unit", display.unit));
    }
    card.append(createEl("p", "kpi-label", kv.label), row);
    const caption = humanizeInlineNumbers((kv.caption ?? "").trim());
    if (caption) {
      card.append(createEl("p", "kpi-caption", caption));
    }
    grid.append(card);
  }
}

function classifyInsightText(text: string): InsightCategory {
  const lower = text.toLowerCase();
  if (/\boutliers?\b/.test(lower)) {
    return "outlier";
  }
  if (/correlat|strong\s+(positive|negative)|r\s*=\s*-?\d/.test(lower)) {
    return "correlation";
  }
  if (
    /\btrend|rose|risen|increased|decreased|declined|grew|fell|\bover time\b|monthly|first half|second half/.test(
      lower,
    )
  ) {
    return "trend";
  }
  if (
    /most common|highest|lowest|concentrat|share|\bshare\b|account(?:s|ed)? for|\btop\b|dominant|\bleads?\b/.test(
      lower,
    )
  ) {
    return "concentration";
  }
  if (/missing|duplicat|clean|null|quality|incomplete/.test(lower)) {
    return "quality";
  }
  return "summary";
}

function normalizeInsightCategory(
  value: unknown,
  text: string,
): InsightCategory {
  if (typeof value !== "string" || !value.trim()) {
    return classifyInsightText(text);
  }
  const clean = value.trim().toLowerCase();
  const aliases: Record<string, InsightCategory> = {
    trend: "trend",
    trends: "trend",
    outlier: "outlier",
    outliers: "outlier",
    correlation: "correlation",
    correlations: "correlation",
    concentration: "concentration",
    concentrations: "concentration",
    quality: "quality",
    summary: "summary",
  };
  return aliases[clean] ?? classifyInsightText(text);
}

function inferLegacySeverity(
  text: string,
  category: InsightCategory,
): InsightSeverity {
  const lower = text.trim().toLowerCase();
  if (/^no\b/.test(lower)) {
    return "ok";
  }
  if (
    category === "outlier" ||
    /\b(risk|decline|declined|drop|dropped|exceed|beyond|problem)\b/.test(lower)
  ) {
    return "attention";
  }
  return "info";
}

function normalizeInsightItems(payload: DashboardPayload): NormalizedInsight[] {
  const items: NormalizedInsight[] = [];
  const rawItems: unknown[] = Array.isArray(payload.insight_items)
    ? payload.insight_items
    : [];
  for (const raw of rawItems) {
    if (!raw || typeof raw !== "object") {
      continue;
    }
    const record = raw as Record<string, unknown>;
    const text = typeof record.text === "string" ? record.text.trim() : "";
    if (!text) {
      continue;
    }
    items.push({
      text,
      category: normalizeInsightCategory(record.category, text),
      severity: normalizeSeverity(record.severity, "info"),
    });
  }
  if (items.length > 0) {
    return items;
  }
  const legacy = Array.isArray(payload.insights) ? payload.insights : [];
  for (const raw of legacy) {
    const text = typeof raw === "string" ? raw.trim() : String(raw ?? "").trim();
    if (!text) {
      continue;
    }
    const category = classifyInsightText(text);
    items.push({
      text,
      category,
      severity: inferLegacySeverity(text, category),
    });
  }
  return items;
}

function renderInsights(payload: DashboardPayload): void {
  const container = byId<HTMLDivElement>("insights-groups");
  container.replaceChildren();
  const items = normalizeInsightItems(payload);
  byId("insights-count").textContent =
    `${items.length} insight${items.length === 1 ? "" : "s"}`;
  if (items.length === 0) {
    container.append(
      createEl("p", "empty-note", "No insights were produced for this dataset."),
    );
    return;
  }
  for (const group of INSIGHT_GROUP_ORDER) {
    const groupItems = items.filter((item) => item.category === group.category);
    if (groupItems.length === 0) {
      continue;
    }
    const card = createEl("section", "card insight-group-card");
    card.dataset.category = group.category;
    const head = createEl("div", "insight-group-head");
    head.append(
      createEl("h3", "insight-group-title", group.label),
      createEl("span", "insight-group-count", String(groupItems.length)),
    );
    const list = createEl("ul", "insight-list");
    for (const item of groupItems) {
      const li = createEl("li", `insight-item insight-item--${item.severity}`);
      const dot = createEl("span", "insight-severity-dot");
      dot.setAttribute("role", "img");
      dot.setAttribute("aria-label", `Severity: ${item.severity}`);
      li.append(dot, createEl("span", "insight-text", item.text));
      list.append(li);
    }
    card.append(head, list);
    container.append(card);
  }
}

function capitalizeFirst(text: string): string {
  if (!text) {
    return text;
  }
  return text.charAt(0).toUpperCase() + text.slice(1);
}

function lowerFirst(text: string): string {
  if (!text) {
    return text;
  }
  return text.charAt(0).toLowerCase() + text.slice(1);
}

function cleanMetricLabel(label: string): string {
  return label
    .trim()
    .replace(/^sum\s+of\s+/i, "")
    .replace(/^count\s+of\s+/i, "")
    .trim();
}

function axisTitle(layout: Record<string, unknown>, key: string): string {
  const axis = asRecord(layout[key]);
  const title = axis.title;
  if (typeof title === "string") {
    return title.trim();
  }
  if (title && typeof title === "object") {
    const text = (title as Record<string, unknown>).text;
    if (typeof text === "string") {
      return text.trim();
    }
  }
  return "";
}

function toFiniteNumber(value: unknown): number | null {
  if (typeof value === "number" && Number.isFinite(value)) {
    return value;
  }
  if (typeof value === "string" && value.trim() !== "") {
    const parsed = Number(value);
    if (Number.isFinite(parsed)) {
      return parsed;
    }
  }
  return null;
}

function numericList(value: unknown): number[] {
  if (!Array.isArray(value)) {
    return [];
  }
  const numbers: number[] = [];
  for (const item of value) {
    const parsed = toFiniteNumber(item);
    if (parsed !== null) {
      numbers.push(parsed);
    }
  }
  return numbers;
}

function medianOf(values: number[]): number | null {
  if (values.length === 0) {
    return null;
  }
  const sorted = [...values].sort((a, b) => a - b);
  const middle = Math.floor(sorted.length / 2);
  if (sorted.length % 2 === 1) {
    return sorted[middle] ?? null;
  }
  const left = sorted[middle - 1];
  const right = sorted[middle];
  return left !== undefined && right !== undefined ? (left + right) / 2 : null;
}

function pearsonCorrelation(xs: number[], ys: number[]): number | null {
  if (xs.length === 0 || xs.length !== ys.length) {
    return null;
  }
  let sumX = 0;
  let sumY = 0;
  for (let i = 0; i < xs.length; i += 1) {
    sumX += xs[i] ?? 0;
    sumY += ys[i] ?? 0;
  }
  const meanX = sumX / xs.length;
  const meanY = sumY / ys.length;
  let covariance = 0;
  let varianceX = 0;
  let varianceY = 0;
  for (let i = 0; i < xs.length; i += 1) {
    const dx = (xs[i] ?? 0) - meanX;
    const dy = (ys[i] ?? 0) - meanY;
    covariance += dx * dy;
    varianceX += dx * dx;
    varianceY += dy * dy;
  }
  if (varianceX === 0 || varianceY === 0) {
    return null;
  }
  return covariance / Math.sqrt(varianceX * varianceY);
}

function chartQuestionTitle(chart: ChartItem): string {
  const question = typeof chart.question === "string" ? chart.question.trim() : "";
  if (question) {
    return question;
  }
  const title = typeof chart.title === "string" ? chart.title.trim() : "";
  return title || chart.id || "Untitled chart";
}

function chartSectionTitle(chart: ChartItem): string {
  const section = typeof chart.section === "string" ? chart.section.trim() : "";
  return section || "Charts";
}

function chartTakeawayTitle(chart: ChartItem): string {
  const original = typeof chart.title === "string" ? chart.title.trim() : "";
  if (typeof chart.takeaway === "string" && chart.takeaway.trim()) {
    return chart.takeaway.trim();
  }
  const figure = chart.figure;
  const rawData = figure && Array.isArray(figure.data) ? figure.data : [];
  const traces = rawData.filter(
    (trace): trace is Record<string, unknown> =>
      !!trace && typeof trace === "object" && !Array.isArray(trace),
  );
  if (traces.length === 0) {
    return original || chart.id || "Untitled chart";
  }
  const layout =
    figure && figure.layout && typeof figure.layout === "object"
      ? figure.layout
      : {};
  const first = traces[0];
  const type = typeof first?.type === "string" ? first.type : "";

  if (type === "bar" && first) {
    const horizontal = first.orientation === "h";
    const labelsRaw = horizontal ? first.y : first.x;
    const valuesRaw = horizontal ? first.x : first.y;
    if (Array.isArray(labelsRaw) && Array.isArray(valuesRaw)) {
      let maxIndex = -1;
      let maxValue = -Infinity;
      let minIndex = -1;
      let minValue = Infinity;
      for (let i = 0; i < Math.min(labelsRaw.length, valuesRaw.length); i += 1) {
        const value = toFiniteNumber(valuesRaw[i]);
        if (value === null) {
          continue;
        }
        if (value > maxValue) {
          maxValue = value;
          maxIndex = i;
        }
        if (value < minValue) {
          minValue = value;
          minIndex = i;
        }
      }
      const maxLabel =
        maxIndex >= 0 ? String(labelsRaw[maxIndex] ?? "").trim() : "";
      const minLabel =
        minIndex >= 0 ? String(labelsRaw[minIndex] ?? "").trim() : "";
      if (maxLabel) {
        const traceName = typeof first.name === "string" ? first.name : "";
        const metric =
          lowerFirst(
            cleanMetricLabel(traceName) ||
              cleanMetricLabel(axisTitle(layout, horizontal ? "xaxis" : "yaxis")),
          ) || "value";
        let sentence = `${maxLabel} leads ${metric} at ${formatValue(maxValue)}`;
        if (minLabel && minIndex !== maxIndex) {
          sentence += `; ${minLabel} is lowest at ${formatValue(minValue)}`;
        }
        return `${sentence}.`;
      }
    }
  }

  if (type === "scatter" && first) {
    const mode = typeof first.mode === "string" ? first.mode : "";
    const xRaw = Array.isArray(first.x) ? first.x : [];
    const yNumbers = numericList(first.y);
    const traceName = typeof first.name === "string" ? first.name : "";
    const yMetric =
      cleanMetricLabel(axisTitle(layout, "yaxis")) ||
      cleanMetricLabel(traceName) ||
      "value";
    const xMetric = cleanMetricLabel(axisTitle(layout, "xaxis")) || "x";
    if (
      mode.includes("lines") &&
      xRaw.length === yNumbers.length &&
      yNumbers.length >= 2
    ) {
      const firstValue = yNumbers[0];
      const lastValue = yNumbers[yNumbers.length - 1];
      if (firstValue !== undefined && lastValue !== undefined) {
        const firstLabel = String(xRaw[0] ?? "").trim();
        const lastLabel = String(xRaw[xRaw.length - 1] ?? "").trim();
        if (firstValue === lastValue) {
          return `${capitalizeFirst(lowerFirst(yMetric))} held flat at ${formatValue(firstValue)} from ${firstLabel} to ${lastLabel}.`;
        }
        const direction = lastValue > firstValue ? "rose" : "fell";
        return `${capitalizeFirst(lowerFirst(yMetric))} ${direction} from ${formatValue(firstValue)} (${firstLabel}) to ${formatValue(lastValue)} (${lastLabel}).`;
      }
    }
    const xNumbersRaw = numericList(first.x);
    if (!mode.includes("lines") && xNumbersRaw.length === yNumbers.length) {
      const r = pearsonCorrelation(xNumbersRaw, yNumbers);
      if (r !== null) {
        const abs = Math.abs(r);
        const strength = abs >= 0.7 ? "strong" : abs >= 0.4 ? "moderate" : "weak";
        const direction = r >= 0 ? "positive" : "negative";
        return `${capitalizeFirst(lowerFirst(yMetric))} and ${lowerFirst(xMetric)} show a ${strength} ${direction} correlation (r = ${r.toFixed(2)}).`;
      }
    }
  }

  if (type === "histogram" && first) {
    const values = numericList(first.x);
    if (values.length >= 2) {
      const min = Math.min(...values);
      const max = Math.max(...values);
      const mean =
        values.reduce((sum, value) => sum + value, 0) / values.length;
      const traceName = typeof first.name === "string" ? first.name : "";
      const metric =
        cleanMetricLabel(traceName) ||
        cleanMetricLabel(axisTitle(layout, "xaxis")) ||
        "values";
      return `${capitalizeFirst(lowerFirst(metric))} spans ${formatValue(min)} to ${formatValue(max)} across ${formatValue(values.length)} values (mean ${formatValue(mean)}).`;
    }
  }

  if (type === "box") {
    const boxes = traces.filter((trace) => trace.type === "box");
    if (boxes.length > 0) {
      let bestName = "";
      let bestMedian: number | null = null;
      for (let index = 0; index < boxes.length; index += 1) {
        const box = boxes[index];
        if (!box) {
          continue;
        }
        const values = numericList(Array.isArray(box.y) ? box.y : box.x);
        const median = medianOf(values);
        if (median === null) {
          continue;
        }
        if (bestMedian === null || median > bestMedian) {
          bestMedian = median;
          const name =
            typeof box.name === "string" && box.name.trim()
              ? box.name.trim()
              : `Group ${index + 1}`;
          bestName = name;
        }
      }
      if (bestName && bestMedian !== null) {
        const metric =
          cleanMetricLabel(axisTitle(layout, "yaxis")) ||
          cleanMetricLabel(axisTitle(layout, "xaxis")) ||
          "value";
        return `${bestName} has the highest median ${lowerFirst(metric)} at ${formatValue(bestMedian)}.`;
      }
    }
  }

  if (type === "heatmap" && first) {
    const zRaw = Array.isArray(first.z) ? first.z : [];
    const xLabels = Array.isArray(first.x) ? first.x : [];
    const yLabels = Array.isArray(first.y) ? first.y : [];
    let best: { row: string; column: string; value: number } | null = null;
    const matrix: Array<Array<number | null>> = zRaw.map((row) =>
      Array.isArray(row) ? row.map((cell) => toFiniteNumber(cell)) : [],
    );
    for (let i = 0; i < matrix.length; i += 1) {
      const row = matrix[i] ?? [];
      for (let j = 0; j < row.length; j += 1) {
        const value = row[j];
        if (value === null || value === undefined) {
          continue;
        }
        const rowLabel = String(yLabels[i] ?? "").trim();
        const columnLabel = String(xLabels[j] ?? "").trim();
        if (
          rowLabel &&
          columnLabel &&
          rowLabel.toLowerCase() === columnLabel.toLowerCase()
        ) {
          continue;
        }
        if (!best || Math.abs(value) > Math.abs(best.value)) {
          best = { row: rowLabel, column: columnLabel, value };
        }
      }
    }
    if (best && best.row && best.column) {
      const allUnitScale = matrix.every((row) =>
        row.every((value) => value === null || Math.abs(value) <= 1.001),
      );
      const sameLabels =
        xLabels.length === yLabels.length &&
        xLabels.every(
          (label, index) =>
            String(label).trim().toLowerCase() ===
            String(yLabels[index] ?? "").trim().toLowerCase(),
        );
      if (allUnitScale && sameLabels) {
        return `Strongest correlation: ${best.row} and ${best.column} (r = ${formatValue(best.value)}).`;
      }
      return `Highest cell: ${best.row} / ${best.column} at ${formatValue(best.value)}.`;
    }
  }

  return original || chart.id || "Untitled chart";
}

async function renderPlot(container: HTMLElement, chart: ChartItem): Promise<void> {
  const { data, layout } = buildThemedFigure(chart.figure, chart.id);
  if (data.length === 0) {
    container.append(
      createEl("p", "empty-note chart-empty", "No plot data was produced for this chart."),
    );
    return;
  }
  if (typeof Plotly === "undefined") {
    container.append(createEl("p", "empty-note chart-empty", "Plotly library failed to load."));
    return;
  }
  try {
    await Plotly.newPlot(container, data, layout, {
      displaylogo: false,
      responsive: true,
    });
  } catch (error) {
    console.error("Chart render failed", chart.id, error);
    container.replaceChildren(
      createEl("p", "empty-note chart-empty", "Could not render this chart."),
    );
  }
}

function purgeDashboardCharts(): void {
  if (typeof Plotly === "undefined") {
    return;
  }
  const grid = byId<HTMLDivElement>("dashboard-charts");
  for (const plot of grid.querySelectorAll<HTMLElement>(".chart-plot")) {
    try {
      Plotly.purge(plot);
    } catch {
      // Ignore purge errors for plots that were never fully rendered.
    }
  }
}

async function renderActiveDashboard(
  payload: DashboardPayload,
  dashboard: DashboardDef,
): Promise<void> {
  activeDashboardId = dashboard.id;
  document.title = `${dashboard.title} · ${payload.name} · Data Analysis System`;
  byId("dashboard-title").textContent = dashboard.title;
  byId("dashboard-description").textContent = humanizeInlineNumbers(
    dashboard.description || "No description provided for this dashboard.",
  );
  byId("dataset-meta").textContent =
    `Section: ${dashboard.section} · Dataset: ${payload.name} · ` +
    `Created ${formatDateTime(payload.created_at)}`;
  renderDashboardHero(payload, dashboard);
  renderKpis(payload, dashboard);
  renderInsights(payload);
  updateSidebarActive();

  const chartsGrid = byId<HTMLDivElement>("dashboard-charts");
  const qualityView = byId<HTMLDetailsElement>("quality-view");
  const contentTitle = byId("dashboard-content-title");
  const contentCount = byId("dashboard-content-count");
  const qualityNote = byId("quality-view-note");
  const qualitySummary = byId("quality-details-summary");
  const chartIds = Array.isArray(dashboard.chart_ids) ? dashboard.chart_ids : [];
  const isQualityDashboard = dashboard.id === "analyst-data-quality";
  const logCount = (payload.cleaning_log ?? []).length;
  const columnCount = (payload.profile?.columns ?? []).length;

  const chartById = new Map<string, ChartItem>();
  for (const chart of payload.charts ?? []) {
    if (chart && typeof chart.id === "string") {
      chartById.set(chart.id, chart);
    }
  }
  const charts: ChartItem[] = [];
  const seenChartIds = new Set<string>();
  for (const chartId of chartIds) {
    if (seenChartIds.has(chartId)) {
      continue;
    }
    seenChartIds.add(chartId);
    const chart = chartById.get(chartId);
    if (chart) {
      charts.push(chart);
    }
  }
  const hasCharts = charts.length > 0;
  const actionWord = logCount === 1 ? "action" : "actions";
  const columnWord = columnCount === 1 ? "column" : "columns";
  if (isQualityDashboard) {
    qualityView.hidden = false;
    qualityView.open = !hasCharts;
    qualitySummary.textContent = `(${logCount} cleaning ${actionWord}, ${columnCount} ${columnWord})`;
    qualityNote.textContent = hasCharts
      ? "Cleaning log and column profile for this dataset."
      : "No charts are available for this dataset — showing the cleaning log and column profile instead.";
    contentTitle.textContent = hasCharts ? "Charts" : "Data quality";
    contentCount.textContent = hasCharts
      ? `${charts.length} chart${charts.length === 1 ? "" : "s"}`
      : `${logCount} cleaning ${actionWord} · ${columnCount} ${columnWord}`;
  } else {
    qualityView.hidden = true;
    qualityView.open = false;
    contentTitle.textContent = "Charts";
    contentCount.textContent = `${charts.length} chart${charts.length === 1 ? "" : "s"}`;
  }
  chartsGrid.hidden = !hasCharts;

  purgeDashboardCharts();
  chartsGrid.replaceChildren();
  chartsGrid.dataset.chartCount = String(charts.length);
  if (!hasCharts) {
    if (!isQualityDashboard) {
      chartsGrid.hidden = false;
      chartsGrid.append(
        createEl("p", "empty-note dashboard-empty", "No charts in this dashboard yet"),
      );
    }
    return;
  }

  const sections: Array<{ title: string; charts: ChartItem[] }> = [];
  for (const chart of charts) {
    const title = chartSectionTitle(chart);
    const last = sections[sections.length - 1];
    if (last && last.title === title) {
      last.charts.push(chart);
    } else {
      sections.push({ title, charts: [chart] });
    }
  }

  const tasks: Array<Promise<void>> = [];
  for (const section of sections) {
    const sectionEl = createEl("section", "chart-section");
    const sectionHead = createEl("div", "chart-section-head");
    const count = section.charts.length;
    sectionHead.append(
      createEl("h3", "chart-section-title", section.title),
      createEl("span", "chart-section-count", `${count} chart${count === 1 ? "" : "s"}`),
    );
    const grid = createEl("div", "chart-section-grid");
    grid.dataset.chartCount = String(count);
    for (const chart of section.charts) {
      const card = createEl("article", "card chart-card");
      const technicalTitle =
        typeof chart.title === "string" ? chart.title.trim() : "";
      const questionTitle = chartQuestionTitle(chart);
      const caption = chartTakeawayTitle(chart);
      const head = createEl("div", "chart-head");
      head.append(
        createEl("h3", "chart-title chart-question", questionTitle),
        createEl("span", "chart-id", chart.id || ""),
      );
      const plot = createEl("div", "chart-plot");
      plot.setAttribute("role", "img");
      plot.setAttribute("aria-label", questionTitle);
      card.append(head);
      if (caption && caption !== questionTitle) {
        const captionEl = createEl("p", "chart-takeaway", caption);
        captionEl.title = caption;
        card.append(captionEl);
      }
      if (
        technicalTitle &&
        technicalTitle.toLowerCase() !== questionTitle.toLowerCase()
      ) {
        card.append(
          createEl("p", "chart-technical-title", technicalTitle),
        );
      }
      card.append(plot);
      grid.append(card);
      tasks.push(renderPlot(plot, chart));
    }
    sectionEl.append(sectionHead, grid);
    chartsGrid.append(sectionEl);
  }
  await Promise.all(tasks);
}

function buildTable(
  table: HTMLTableElement,
  headers: string[],
  rows: TableCell[][],
  emptyMessage = "No entries",
): void {
  table.replaceChildren();
  const thead = createEl("thead");
  const headRow = createEl("tr");
  for (const header of headers) {
    headRow.append(createEl("th", undefined, header));
  }
  thead.append(headRow);

  const tbody = createEl("tbody");
  if (rows.length === 0) {
    const row = createEl("tr");
    const cell = createEl("td", "table-empty", emptyMessage);
    cell.colSpan = headers.length;
    row.append(cell);
    tbody.append(row);
  } else {
    for (const cells of rows) {
      const row = createEl("tr");
      for (const cell of cells) {
        const td = createEl("td", cell.className, cell.text);
        row.append(td);
      }
      tbody.append(row);
    }
  }
  table.append(thead, tbody);
}

const qualityData: { log: CleaningAction[]; columns: ColumnProfile[] } = {
  log: [],
  columns: [],
};
const qualityFilters = { search: "", rule: "all", profile: "all" };

function cleaningRowCells(action: CleaningAction): TableCell[] {
  return [
    { text: String(action.rule ?? "—"), className: "mono" },
    { text: action.column ? String(action.column) : "—", className: "mono" },
    { text: formatValue(action.rows_affected), className: "mono" },
    { text: String(action.detail ?? "—"), className: "cell-wrap" },
  ];
}

function profileRowCells(column: ColumnProfile): TableCell[] {
  return [
    { text: String(column.name ?? "—"), className: "mono" },
    { text: String(column.dtype ?? "—"), className: "mono" },
    { text: String(column.semantic_type ?? "—") },
    { text: formatValue(column.count) },
    { text: formatValue(column.missing) },
    { text: formatPercent(column.missing_pct) },
    { text: formatValue(column.distinct) },
    { text: formatValue(column.min) },
    { text: formatValue(column.max) },
    { text: formatValue(column.mean) },
    { text: formatValue(column.examples), className: "cell-wrap" },
  ];
}

function rowMatchesCells(cells: TableCell[], query: string): boolean {
  if (!query) {
    return true;
  }
  return cells.some((cell) => cell.text.toLowerCase().includes(query));
}

function profileMatchesFilter(column: ColumnProfile, filter: string): boolean {
  const semantic = String(column.semantic_type ?? "").toLowerCase();
  const dtype = String(column.dtype ?? "").toLowerCase();
  if (filter === "numeric") {
    return semantic === "numeric";
  }
  if (filter === "categorical") {
    return semantic === "categorical";
  }
  if (filter === "date") {
    return semantic === "datetime" || semantic === "date" || dtype.includes("date");
  }
  if (filter === "missing") {
    return Number(column.missing) > 0;
  }
  return true;
}

function updateQualityTables(): void {
  const query = qualityFilters.search.trim().toLowerCase();
  const log = qualityData.log;
  const columns = qualityData.columns;

  const filteredLog = log.filter((action) => {
    if (
      qualityFilters.rule !== "all" &&
      String(action.rule ?? "") !== qualityFilters.rule
    ) {
      return false;
    }
    return rowMatchesCells(cleaningRowCells(action), query);
  });
  const filteredColumns = columns.filter((column) => {
    if (!profileMatchesFilter(column, qualityFilters.profile)) {
      return false;
    }
    return rowMatchesCells(profileRowCells(column), query);
  });

  byId("cleaning-log-count").textContent =
    `${filteredLog.length} of ${log.length} row${log.length === 1 ? "" : "s"}`;
  byId("profile-count").textContent =
    `${filteredColumns.length} of ${columns.length} row${columns.length === 1 ? "" : "s"}`;

  buildTable(
    byId<HTMLTableElement>("cleaning-table"),
    ["Rule", "Column", "Rows affected", "Detail"],
    filteredLog.map(cleaningRowCells),
    log.length === 0
      ? "No cleaning actions recorded."
      : "No cleaning actions match your search and filters.",
  );
  buildTable(
    byId<HTMLTableElement>("profile-table"),
    [
      "Column",
      "dtype",
      "Semantic type",
      "Count",
      "Missing",
      "Missing %",
      "Distinct",
      "Min",
      "Max",
      "Mean",
      "Examples",
    ],
    filteredColumns.map(profileRowCells),
    columns.length === 0
      ? "No column profile entries."
      : "No columns match your search and filters.",
  );
}

function renderQualityTables(payload: DashboardPayload): void {
  qualityData.log = payload.cleaning_log ?? [];
  qualityData.columns = payload.profile?.columns ?? [];
  qualityFilters.search = "";
  qualityFilters.rule = "all";
  qualityFilters.profile = "all";

  const searchInput = byId<HTMLInputElement>("quality-search-input");
  searchInput.value = "";
  const profileFilter = byId<HTMLSelectElement>("quality-profile-filter");
  profileFilter.value = "all";
  const ruleFilter = byId<HTMLSelectElement>("quality-rule-filter");
  ruleFilter.replaceChildren();
  const allRules = document.createElement("option");
  allRules.value = "all";
  allRules.textContent = "All rules";
  ruleFilter.append(allRules);
  const seenRules = new Set<string>();
  for (const action of qualityData.log) {
    const rule = String(action.rule ?? "").trim();
    if (!rule || seenRules.has(rule)) {
      continue;
    }
    seenRules.add(rule);
    const option = document.createElement("option");
    option.value = rule;
    option.textContent = rule;
    ruleFilter.append(option);
  }
  ruleFilter.value = "all";

  const searchForm = byId<HTMLFormElement>("quality-search-form");
  searchForm.onsubmit = (event) => {
    event.preventDefault();
    qualityFilters.search = searchInput.value;
    updateQualityTables();
  };
  searchInput.oninput = () => {
    qualityFilters.search = searchInput.value;
    updateQualityTables();
  };
  ruleFilter.onchange = () => {
    qualityFilters.rule = ruleFilter.value;
    updateQualityTables();
  };
  profileFilter.onchange = () => {
    qualityFilters.profile = profileFilter.value;
    updateQualityTables();
  };
  byId<HTMLButtonElement>("quality-clear-button").onclick = () => {
    qualityFilters.search = "";
    qualityFilters.rule = "all";
    qualityFilters.profile = "all";
    searchInput.value = "";
    ruleFilter.value = "all";
    profileFilter.value = "all";
    updateQualityTables();
  };

  updateQualityTables();
}

function resetConversationUi(): void {
  const conversation = byId<HTMLDivElement>("ai-conversation");
  conversation.replaceChildren(
    createEl("p", "ai-conversation-empty", "Ask a question with the input below."),
  );
  byId("ai-answer-counter").textContent = "—";
  byId("ai-bar-counter").textContent = "—";
  const cardNote = byId<HTMLParagraphElement>("ai-limit-note");
  cardNote.hidden = true;
  cardNote.textContent = "";
  const barNote = byId<HTMLSpanElement>("ai-bar-limit-note");
  barNote.hidden = true;
  barNote.textContent = "";
  const barLastAnswer = byId<HTMLParagraphElement>("ai-bar-last-answer");
  barLastAnswer.hidden = true;
  barLastAnswer.textContent = "";
  barLastAnswer.title = "";
}

function renderDatasetShell(payload: DashboardPayload): void {
  const idBadge = byId("dataset-id-badge");
  idBadge.textContent = `id ${payload.id.slice(0, 12)}`;
  idBadge.title = payload.id;
  const topbarDataset = byId("topbar-dataset-name");
  topbarDataset.textContent = payload.name;
  topbarDataset.title = payload.name;

  renderQualityTables(payload);
  renderSidebarNav(payload);
  resetConversationUi();
}

function syncBarControls(): void {
  const input = byId<HTMLInputElement>("ai-input");
  const send = byId<HTMLButtonElement>("ai-send");
  const hint = byId<HTMLSpanElement>("ai-bar-hint");
  const ready = currentDataset !== null && !limitReached;
  const trimmed = input.value.trim();
  const unchangedDefault =
    defaultAnswered && defaultQuestion !== "" && trimmed === defaultQuestion;
  input.disabled = !ready;
  send.disabled = !ready || asking || trimmed === "" || unchangedDefault;
  send.textContent = asking ? "Sending…" : "Send";
  if (asking) {
    send.setAttribute("aria-busy", "true");
  } else {
    send.removeAttribute("aria-busy");
  }

  const defaultDoneHint = "Default question already answered — type your own question";
  let hintText = "Default question is free.";
  if (limitReached) {
    hintText = "Question limit reached.";
  } else if (asking) {
    hintText = "Answering…";
  } else if (unchangedDefault) {
    hintText = defaultDoneHint;
  }
  hint.textContent = hintText;
  if (unchangedDefault || limitReached) {
    hint.dataset.state = "notice";
  } else {
    delete hint.dataset.state;
  }

  if (limitReached) {
    send.title = "Question limit reached — start a new conversation to ask more.";
  } else if (unchangedDefault) {
    send.title = defaultDoneHint;
    input.title = defaultDoneHint;
  } else if (asking) {
    send.title = "Sending your question…";
  } else {
    send.removeAttribute("title");
    if (input.title === defaultDoneHint) {
      input.removeAttribute("title");
    }
  }
}

function setLimitReached(note: string): void {
  limitReached = true;
  const cardNote = byId<HTMLParagraphElement>("ai-limit-note");
  cardNote.textContent = note;
  cardNote.hidden = false;
  const barNote = byId<HTMLSpanElement>("ai-bar-limit-note");
  barNote.textContent = note;
  barNote.hidden = false;
  syncBarControls();
}

interface PendingMessageRef {
  article: HTMLElement;
  textEl: HTMLElement;
  sourcesEl: HTMLElement;
}

function scrollConversationToBottom(): void {
  const conversation = byId<HTMLDivElement>("ai-conversation");
  window.requestAnimationFrame(() => {
    conversation.scrollTop = conversation.scrollHeight;
  });
}

function appendBulletText(container: HTMLElement, text: string): void {
  const colonIndex = text.indexOf(":");
  const before = colonIndex > 0 ? text[colonIndex - 1] : "";
  const after = colonIndex >= 0 ? text[colonIndex + 1] : "";
  const looksLikeTime =
    /\d/.test(before) && /\d/.test(after);
  if (colonIndex > 0 && !looksLikeTime) {
    const label = text.slice(0, colonIndex + 1);
    const value = text.slice(colonIndex + 1).replace(/^\s+/, "");
    container.append(createEl("span", "ai-answer-bullet-label", label));
    if (value !== "") {
      container.append(createEl("span", "ai-answer-bullet-value", ` ${value}`));
    }
    return;
  }
  const leadMatch = /^([-+]?[$€£]?\d[\d,]*(?:\.\d+)?%?|[^\s—–:]+)(?=\s|$)/.exec(text);
  if (leadMatch && leadMatch[0]) {
    const lead = leadMatch[0];
    const rest = text.slice(lead.length);
    container.append(createEl("span", "ai-answer-bullet-label", lead));
    if (rest !== "") {
      container.append(createEl("span", "ai-answer-bullet-value", rest));
    }
    return;
  }
  container.append(createEl("span", "ai-answer-bullet-value", text));
}

function renderAnswerProse(container: HTMLElement, text: string): void {
  container.replaceChildren();
  const trimmed = text.trim();
  if (trimmed === "") {
    container.append(createEl("p", "ai-answer-paragraph", "—"));
    return;
  }

  const lines = trimmed.split(/\r?\n/);
  let currentList: HTMLUListElement | null = null;

  for (const rawLine of lines) {
    const line = rawLine.trim();
    if (line === "") {
      currentList = null;
      continue;
    }
    const bulletMatch = /^[-*•]\s+(.+)$/.exec(line);
    if (bulletMatch && bulletMatch[1] && bulletMatch[1].trim() !== "") {
      if (!currentList) {
        currentList = createEl("ul", "ai-answer-list");
        container.append(currentList);
      }
      const item = createEl("li", "ai-answer-list-item");
      const content = createEl("span", "ai-answer-list-text");
      appendBulletText(content, bulletMatch[1].trim());
      item.append(content);
      currentList.append(item);
      continue;
    }
    currentList = null;
    container.append(createEl("p", "ai-answer-paragraph", line));
  }
}

function appendPendingMessage(question: string): PendingMessageRef {
  const conversation = byId<HTMLDivElement>("ai-conversation");
  conversation.querySelector(".ai-conversation-empty")?.remove();

  const article = createEl("article", "ai-message ai-message--pending");
  const questionBlock = createEl("h3", "ai-message-question", question);

  const answerWrap = createEl("div", "ai-message-answer");
  const textEl = createEl(
    "div",
    "ai-message-text ai-answer-loading",
    "Computing answer from the dataset…",
  );
  const sourcesEl = createEl("p", "ai-sources-line");
  sourcesEl.hidden = true;

  answerWrap.append(textEl, sourcesEl);
  article.append(questionBlock, answerWrap);
  conversation.append(article);
  scrollConversationToBottom();
  return { article, textEl, sourcesEl };
}

function removePendingMessage(ref: PendingMessageRef): void {
  ref.article.remove();
  const conversation = byId<HTMLDivElement>("ai-conversation");
  if (!conversation.querySelector(".ai-message")) {
    conversation.append(
      createEl("p", "ai-conversation-empty", "Ask a question with the input below."),
    );
  }
}

function finalizePendingMessage(ref: PendingMessageRef, answer: QuestionAnswer): void {
  const input = byId<HTMLInputElement>("ai-input");
  input.value = defaultQuestionText;
  ref.article.classList.remove("ai-message--pending");
  ref.textEl.classList.remove("ai-answer-loading");
  renderAnswerProse(ref.textEl, answer.answer);

  const sources = Array.isArray(answer.sources) ? answer.sources : [];
  ref.sourcesEl.textContent =
    sources.length > 0
      ? `Based on: ${sources.map((source) => String(source)).join(" · ")}`
      : "Based on: no data fields used";
  ref.sourcesEl.hidden = false;

  const counter =
    `${answer.question_count} of ${answer.question_limit} questions used · ` +
    `${answer.remaining} remaining`;
  byId("ai-answer-counter").textContent = counter;
  byId("ai-bar-counter").textContent = counter;

  const barLastAnswer = byId<HTMLParagraphElement>("ai-bar-last-answer");
  const compactAnswer = answer.answer.replace(/\s+/g, " ").trim();
  barLastAnswer.textContent = `Last answer: ${compactAnswer}`;
  barLastAnswer.title = answer.answer;
  barLastAnswer.hidden = false;

  if (answer.remaining <= 0) {
    setLimitReached(
      "Question limit reached — 0 questions remaining. Start a new conversation to ask more.",
    );
  } else {
    const cardNote = byId<HTMLParagraphElement>("ai-limit-note");
    cardNote.hidden = true;
    cardNote.textContent = "";
    const barNote = byId<HTMLSpanElement>("ai-bar-limit-note");
    barNote.hidden = true;
    barNote.textContent = "";
    syncBarControls();
  }
  if (settingsActive) {
    renderSettingsContent();
  }
  scrollConversationToBottom();
}

async function askQuestion(rawQuestion: string): Promise<void> {
  if (!currentDataset || asking || limitReached) {
    return;
  }
  const question = rawQuestion.trim();
  if (!question) {
    return;
  }
  if (defaultAnswered && defaultQuestion !== "" && question === defaultQuestion) {
    syncBarControls();
    return;
  }
  const dataset = currentDataset;
  const epoch = loadEpoch;
  asking = true;
  syncBarControls();
  const pending = appendPendingMessage(question);

  try {
    const response = await fetchJson(
      `/api/datasets/${encodeURIComponent(dataset.id)}/questions`,
      {
        method: "POST",
        body: JSON.stringify({ conversation_id: conversationId, question }),
      },
    );
    if (epoch !== loadEpoch) {
      return;
    }
    if (response.status === 200) {
      hideError();
      if (defaultQuestion !== "" && question === defaultQuestion) {
        defaultAnswered = true;
      }
      finalizePendingMessage(pending, response.body as QuestionAnswer);
    } else if (response.status === 429) {
      removePendingMessage(pending);
      const info = (response.body ?? {}) as Partial<LimitError>;
      const limit =
        typeof info.limit === "number" ? info.limit : dataset.ai.question_limit;
      const count = typeof info.question_count === "number" ? info.question_count : 0;
      const counter = `${count} of ${limit} questions used · 0 remaining`;
      byId("ai-answer-counter").textContent = counter;
      byId("ai-bar-counter").textContent = counter;
      setLimitReached(
        `Question limit reached — ${count} of ${limit} questions used. ` +
          "Start a new conversation to ask more.",
      );
    } else {
      const detail = extractDetail(response.body, `HTTP ${response.status}`);
      throw new Error(`Question request failed (${response.status}): ${detail}`);
    }
  } catch (error) {
    if (epoch !== loadEpoch) {
      return;
    }
    removePendingMessage(pending);
    const message = error instanceof Error ? error.message : String(error);
    showError(message);
  } finally {
    if (epoch === loadEpoch) {
      asking = false;
      syncBarControls();
    }
  }
}

function applyAiWindowVisibility(persist = true): void {
  const panel = byId<HTMLDivElement>("ai-conversation-panel");
  const bar = byId<HTMLDivElement>("ai-bar");
  const fab = byId<HTMLButtonElement>("ai-fab");
  const expandButton = byId<HTMLButtonElement>("ai-window-expand");
  const collapseButton = byId<HTMLButtonElement>("ai-bar-collapse");
  panel.hidden = conversationCollapsed;
  bar.hidden = aiWindowHidden;
  fab.hidden = !aiWindowHidden;
  expandButton.hidden = !conversationCollapsed || aiWindowHidden;
  collapseButton.setAttribute("aria-expanded", String(!conversationCollapsed));
  collapseButton.setAttribute(
    "aria-label",
    conversationCollapsed ? "Expand conversation" : "Collapse conversation",
  );
  collapseButton.setAttribute(
    "title",
    conversationCollapsed ? "Expand conversation" : "Collapse conversation",
  );
  document.body.classList.toggle("ai-bar-collapsed", conversationCollapsed);
  document.body.classList.toggle("ai-window-hidden", aiWindowHidden);
  if (persist && currentDataset) {
    try {
      window.sessionStorage.setItem(
        `company.aiBarCollapsed.${currentDataset.id}`,
        conversationCollapsed ? "1" : "0",
      );
      window.sessionStorage.setItem(
        `company.aiWindowHidden.${currentDataset.id}`,
        aiWindowHidden ? "1" : "0",
      );
    } catch {
      // sessionStorage unavailable: window state stays in memory for this page.
    }
  }
}

function setConversationCollapsed(collapsed: boolean, persist = true): void {
  conversationCollapsed = collapsed;
  applyAiWindowVisibility(persist);
  if (!collapsed && !aiWindowHidden) {
    scrollConversationToBottom();
  }
}

function setAiWindowHidden(hidden: boolean, persist = true): void {
  aiWindowHidden = hidden;
  applyAiWindowVisibility(persist);
  if (hidden) {
    byId<HTMLButtonElement>("ai-fab").focus({ preventScroll: true });
  }
}

function showFullAiWindow(): void {
  aiWindowHidden = false;
  conversationCollapsed = false;
  applyAiWindowVisibility(true);
  const input = byId<HTMLInputElement>("ai-input");
  if (!input.disabled) {
    input.focus({ preventScroll: true });
  }
  scrollConversationToBottom();
}

function restoreAiBarState(datasetId: string): void {
  let collapsed = false;
  let hidden = false;
  try {
    collapsed = window.sessionStorage.getItem(`company.aiBarCollapsed.${datasetId}`) === "1";
    hidden = window.sessionStorage.getItem(`company.aiWindowHidden.${datasetId}`) === "1";
  } catch {
    collapsed = false;
    hidden = false;
  }
  conversationCollapsed = collapsed;
  aiWindowHidden = hidden;
  applyAiWindowVisibility(false);
}

function setupAiBarCollapse(): void {
  byId<HTMLButtonElement>("ai-bar-collapse").addEventListener("click", () => {
    setConversationCollapsed(true);
  });
  byId<HTMLButtonElement>("ai-window-expand").addEventListener("click", () => {
    setConversationCollapsed(false);
  });
  byId<HTMLButtonElement>("ai-window-hide").addEventListener("click", () => {
    setAiWindowHidden(true);
  });
  byId<HTMLButtonElement>("ai-fab").addEventListener("click", () => {
    showFullAiWindow();
  });
}

function setupBar(): void {
  const form = byId<HTMLFormElement>("ai-form");
  const input = byId<HTMLInputElement>("ai-input");
  form.addEventListener("submit", (event) => {
    event.preventDefault();
    const value = input.value;
    if (!value.trim() || asking || limitReached) {
      syncBarControls();
      return;
    }
    void askQuestion(value);
  });
  input.addEventListener("input", () => {
    syncBarControls();
  });
  setupAiBarCollapse();
  syncBarControls();
}

function resetDashboardForLoad(): number {
  const epoch = ++loadEpoch;
  deactivateSettingsView();
  currentDataset = null;
  activeDashboardId = null;
  conversationId = "";
  asking = false;
  limitReached = false;
  defaultQuestionText = "";
  defaultQuestion = "";
  defaultAnswered = false;
  hideError();
  byId("loading").hidden = false;
  byId("app").hidden = true;
  byId("topbar-dataset-name").textContent = "Loading…";
  byId("sidebar-nav").replaceChildren(
    createEl("p", "sidebar-nav-placeholder", "Loading dashboards…"),
  );
  resetConversationUi();
  setAccountMenuOpen(false);
  syncBarControls();
  return epoch;
}

async function pickDatasetForAccount(): Promise<string> {
  const listResponse = await fetchJson("/api/datasets");
  if (listResponse.status !== 200) {
    const detail = extractDetail(listResponse.body, `HTTP ${listResponse.status}`);
    throw new Error(`Could not list datasets (${listResponse.status}): ${detail}`);
  }
  const body = listResponse.body as Partial<DatasetListResponse> | null;
  const datasets: DatasetSummary[] =
    body && Array.isArray(body.datasets) ? body.datasets : [];
  const first = datasets.find(
    (dataset) => dataset && typeof dataset.id === "string" && dataset.id.trim() !== "",
  );
  if (first) {
    return first.id;
  }
  const created = await fetchJson("/api/datasets/demo", {
    method: "POST",
    body: JSON.stringify({}),
  });
  if (created.status !== 201 && created.status !== 200) {
    const detail = extractDetail(created.body, `HTTP ${created.status}`);
    throw new Error(`Could not create the demo dataset (${created.status}): ${detail}`);
  }
  const summary = created.body as DatasetSummary;
  if (!summary || typeof summary.id !== "string" || !summary.id) {
    throw new Error("The demo dataset response did not include an id.");
  }
  return summary.id;
}

async function mountDatasetPayload(
  payload: DashboardPayload,
  requestedDashboardId: string | null,
  requestedSettingsSection: string | null = null,
): Promise<void> {
  currentDataset = payload;
  conversationId = "";
  limitReached = false;
  asking = false;
  defaultQuestionText = typeof payload.ai.default_question === "string" ? payload.ai.default_question : "";
  defaultQuestion = defaultQuestionText.trim();
  defaultAnswered = false;
  initConversation(activeAccount, payload.id);
  const dashboards = normalizeDashboards(payload);
  const requested = requestedDashboardId?.trim() || null;
  const selected = dashboards.find((dashboard) => dashboard.id === requested) ?? dashboards[0];
  activeDashboardId = selected.id;
  renderDatasetShell(payload);
  const input = byId<HTMLInputElement>("ai-input");
  input.value = defaultQuestionText;
  byId("loading").hidden = true;
  syncBarControls();
  if (requestedSettingsSection !== null) {
    openSettingsView(requestedSettingsSection, { updateUrl: true });
  } else {
    updateDashboardUrl(payload.id, activeDashboardId);
    byId("app").hidden = false;
    restoreAiBarState(payload.id);
    void renderActiveDashboard(payload, selected);
  }
  await askQuestion(defaultQuestionText);
}

async function loadDashboardForAccount(
  requestedDatasetId: string | null,
  requestedDashboardId: string | null = null,
  requestedSettingsSection: string | null = null,
): Promise<void> {
  const epoch = resetDashboardForLoad();
  try {
    try {
      await fetchAccounts();
    } catch {
      // Account roles stay unavailable, but the dashboard data can still load.
    }
    if (epoch !== loadEpoch) {
      return;
    }
    updateAccountChrome();

    let datasetId =
      requestedDatasetId && requestedDatasetId.trim() ? requestedDatasetId.trim() : null;
    let dashboardId =
      requestedDashboardId && requestedDashboardId.trim() ? requestedDashboardId.trim() : null;
    let payload: DashboardPayload | null = null;

    if (datasetId) {
      const detail = await fetchJson(`/api/datasets/${encodeURIComponent(datasetId)}`);
      if (epoch !== loadEpoch) {
        return;
      }
      if (detail.status === 200) {
        payload = detail.body as DashboardPayload;
      } else if (detail.status === 404) {
        datasetId = null;
        dashboardId = null;
      } else {
        const message = extractDetail(detail.body, `HTTP ${detail.status}`);
        throw new Error(`Could not load dataset ${datasetId} (${detail.status}): ${message}`);
      }
    }

    if (!payload) {
      datasetId = await pickDatasetForAccount();
      if (epoch !== loadEpoch) {
        return;
      }
      const detail = await fetchJson(`/api/datasets/${encodeURIComponent(datasetId)}`);
      if (epoch !== loadEpoch) {
        return;
      }
      if (detail.status !== 200) {
        const message = extractDetail(detail.body, `HTTP ${detail.status}`);
        throw new Error(`Could not load dataset ${datasetId} (${detail.status}): ${message}`);
      }
      payload = detail.body as DashboardPayload;
    }

    if (!payload) {
      throw new Error("The dataset response was empty.");
    }
    const finalId =
      typeof payload.id === "string" && payload.id ? payload.id : datasetId;
    if (!finalId) {
      throw new Error("The dataset response did not include an id.");
    }
    if (epoch !== loadEpoch) {
      return;
    }
    await mountDatasetPayload(payload, dashboardId, requestedSettingsSection);
  } catch (error) {
    if (epoch !== loadEpoch) {
      return;
    }
    byId("loading").hidden = true;
    byId("app").hidden = true;
    byId("topbar-dataset-name").textContent = "No dataset";
    byId("sidebar-nav").replaceChildren(
      createEl("p", "sidebar-nav-placeholder", "No dataset loaded"),
    );
    const message = error instanceof Error ? error.message : String(error);
    showError(
      message.includes("Failed to fetch")
        ? `Could not reach the dashboard API: ${message}`
        : message,
    );
    syncBarControls();
  }
}

async function main(): Promise<void> {
  applyTheme(readStoredTheme(), false);
  setupSidebar();
  setupBar();
  setupAccountUi();
  const storedAccount = readStoredAccount();
  activeAccount = storedAccount ?? "user1";
  if (!storedAccount) {
    storeAccount(activeAccount);
  }
  updateAccountChrome();
  const params = new URLSearchParams(window.location.search);
  const settingsSection =
    params.get("view") === "settings" ? (params.get("section") ?? "") : null;
  await loadDashboardForAccount(
    params.get("dataset"),
    params.get("dashboard"),
    settingsSection,
  );
}

void main();
