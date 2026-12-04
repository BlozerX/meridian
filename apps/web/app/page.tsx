"use client";

import { useEffect, useRef, useState } from "react";
import {
  Activity,
  BarChart3,
  BookOpen,
  Check,
  ChevronRight,
  Database,
  Download,
  FileText,
  LayoutDashboard,
  LoaderCircle,
  LogOut,
  Menu,
  Plus,
  Search,
  ShieldCheck,
  Sparkles,
  Square,
  X,
} from "lucide-react";
import {
  Area,
  AreaChart,
  CartesianGrid,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { API, formatNumber as fmt, parseSSE } from "../lib";

type Row = Record<string, unknown>;
type Trace = { node: string; summary: string; elapsed_ms?: number };
type Citation = {
  chunk_id: string;
  document_id: string;
  title: string;
  text: string;
  version: number;
};
type Evidence = {
  id: string;
  sql: string;
  rows: Row[];
  duration_ms: number;
  citation: string;
};
type Report = {
  status: string;
  scope: string;
  summary: string;
  findings: { text: string; citations: string[]; kind?: string }[];
  recommendations: string[];
  limitations: string[];
  analysis: Record<string, unknown>;
};
type Job = {
  id: string;
  question: string;
  status: string;
  events: Trace[];
  state: {
    report?: Report;
    plan?: Row;
    evidence?: Evidence[];
    citations?: Citation[];
    analysis?: Record<string, unknown>;
  };
};
const pages = [
  "Overview",
  "Investigations",
  "Data explorer",
  "Knowledge base",
  "Pipelines",
  "Observability",
];
const icons = [
  LayoutDashboard,
  Sparkles,
  Database,
  BookOpen,
  Activity,
  BarChart3,
];
const suggestions = [
  "Why did revenue decline in South India?",
  "Which supplier penalties apply in South India?",
  "Forecast product demand in South India",
  "Investigate product return rates",
];

function Table({ rows }: { rows: Row[] }) {
  if (!rows.length)
    return <p className="muted empty">No records in this scope.</p>;
  const columns = Object.keys(rows[0]);
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            {columns.map((c) => (
              <th key={c}>{c.replaceAll("_", " ")}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.slice(0, 100).map((r, i) => (
            <tr key={i}>
              {columns.map((c) => (
                <td key={c}>
                  {typeof r[c] === "object" && r[c] !== null
                    ? JSON.stringify(r[c])
                    : fmt(r[c])}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
      {rows.length > 100 && <p className="muted">Showing first 100 records.</p>}
    </div>
  );
}
function Trend({ rows, metric = "revenue" }: { rows: Row[]; metric?: string }) {
  return (
    <div className="chart" role="img" aria-label={`${metric} by period`}>
      <ResponsiveContainer width="100%" height="100%">
        <AreaChart data={rows}>
          <defs>
            <linearGradient id="fill" x1="0" y1="0" x2="0" y2="1">
              <stop offset="0%" stopColor="#437b69" stopOpacity={0.22} />
              <stop offset="100%" stopColor="#437b69" stopOpacity={0} />
            </linearGradient>
          </defs>
          <CartesianGrid vertical={false} stroke="#e8ecea" />
          <XAxis
            dataKey="period"
            tick={{ fontSize: 12 }}
            axisLine={false}
            tickLine={false}
            minTickGap={40}
          />
          <YAxis
            tick={{ fontSize: 12 }}
            axisLine={false}
            tickLine={false}
            width={62}
            tickFormatter={(v) =>
              Math.abs(v) >= 1e6 ? `${(v / 1e6).toFixed(0)}m` : fmt(v)
            }
          />
          <Tooltip formatter={(v) => fmt(v)} />
          <Area
            type="monotone"
            dataKey={metric}
            isAnimationActive={false}
            stroke="#346b58"
            strokeWidth={2}
            fill="url(#fill)"
          />
        </AreaChart>
      </ResponsiveContainer>
    </div>
  );
}

export default function Home() {
  const [token, setToken] = useState("");
  const [user, setUser] = useState<Row | null>(null);
  const [page, setPage] = useState("Investigations");
  const [username, setUsername] = useState("executive");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [question, setQuestion] = useState("");
  const [job, setJob] = useState<Job | null>(null);
  const [traces, setTraces] = useState<Trace[]>([]);
  const [history, setHistory] = useState<Row[]>([]);
  const [data, setData] = useState<Row[]>([]);
  const [metrics, setMetrics] = useState<Record<string, Row>>({});
  const [schema, setSchema] = useState<Record<string, Row[]>>({});
  const [sql, setSql] = useState(
    "SELECT region, SUM(revenue) AS revenue FROM fact_sales GROUP BY region",
  );
  const [search, setSearch] = useState("");
  const [selectedDoc, setSelectedDoc] = useState<Row | null>(null);
  const [mobile, setMobile] = useState(false);
  const [followUp, setFollowUp] = useState(false);
  const streamRef = useRef<AbortController | null>(null);

  async function api(path: string, options: RequestInit = {}, auth = token) {
    const response = await fetch(API + path, {
      ...options,
      headers: {
        ...(options.body instanceof FormData
          ? {}
          : { "Content-Type": "application/json" }),
        Authorization: `Bearer ${auth}`,
        ...options.headers,
      },
    });
    if (!response.ok) {
      const problem = await response.json().catch(() => ({}));
      throw new Error(
        typeof problem.detail === "string"
          ? problem.detail
          : `Request failed (${response.status})`,
      );
    }
    return response.json();
  }
  async function loadPage(target = page) {
    setError("");
    setData([]);
    try {
      if (target === "Overview") setData((await api("/overview")).rows);
      if (target === "Investigations") setHistory(await api("/investigations"));
      if (target === "Knowledge base") setData(await api("/documents"));
      if (target === "Data explorer") {
        setSchema(await api("/schema"));
        setMetrics(await api("/metrics"));
      }
      if (target === "Pipelines") setData(await api("/pipelines"));
      if (target === "Observability") setData([await api("/observability")]);
    } catch (e) {
      setError((e as Error).message);
    }
  }
  useEffect(() => {
    if (token)
      void loadPage(); /* Auth changes and tab changes refresh authorized data. */ // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [token, page]);
  useEffect(() => () => streamRef.current?.abort(), []);

  async function login(e: React.FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError("");
    try {
      const result = await api("/auth/login", {
        method: "POST",
        body: JSON.stringify({ username, password }),
      });
      setToken(result.access_token);
      setUser(result.user);
      setPassword("");
    } catch (e) {
      setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function investigate(e?: React.FormEvent) {
    e?.preventDefault();
    if (!question.trim()) return;
    setBusy(true);
    setError("");
    setTraces([]);
    const parent = followUp ? job?.id : undefined;
    setJob(null);
    try {
      const result = await api("/investigations", {
        method: "POST",
        body: JSON.stringify({ question, parent_id: parent }),
      });
      setJob({
        id: result.id,
        question,
        status: "running",
        events: [],
        state: {},
      });
      const controller = new AbortController();
      streamRef.current = controller;
      const response = await fetch(
        `${API}/investigations/${result.id}/events`,
        {
          headers: { Authorization: `Bearer ${token}` },
          signal: controller.signal,
        },
      );
      if (!response.ok || !response.body)
        throw new Error("Progress stream unavailable");
      const reader = response.body.getReader(),
        decoder = new TextDecoder();
      let buffer = "";
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const parsed = parseSSE(buffer);
        buffer = parsed.remainder;
        for (const event of parsed.events)
          if (event.event !== "done")
            setTraces((previous) => [...previous, event.data as Trace]);
      }
      setJob(await api(`/investigations/${result.id}`));
      setHistory(await api("/investigations"));
    } catch (e) {
      if ((e as Error).name !== "AbortError") setError((e as Error).message);
    } finally {
      setBusy(false);
    }
  }
  async function openHistory(id: string) {
    try {
      const previous = await api(`/investigations/${id}`);
      setJob(previous);
      setTraces(previous.events);
    } catch (e) {
      setError((e as Error).message);
    }
  }
  async function openDocument(id: string) {
    try {
      setSelectedDoc(await api(`/documents/${id}`));
    } catch (e) {
      setError((e as Error).message);
    }
  }
  function exportReport() {
    const blob = new Blob([JSON.stringify(job, null, 2)], {
      type: "application/json",
    });
    const url = URL.createObjectURL(blob),
      anchor = document.createElement("a");
    anchor.href = url;
    anchor.download = `meridian-${job?.id}.json`;
    anchor.click();
    URL.revokeObjectURL(url);
  }
  if (!token)
    return (
      <main className="login-shell">
        <div className="login-brand">
          <div className="brand-mark">M</div>
          <span>meridian</span>
        </div>
        <form className="login-card" onSubmit={login}>
          <span className="eyebrow">ENTERPRISE INTELLIGENCE</span>
          <h1>
            Good questions.
            <br />
            Grounded answers.
          </h1>
          <p className="muted">
            Investigate the connections between your business data, documents,
            and decisions.
          </p>
          <label>
            Workspace role
            <select
              value={username}
              onChange={(e) => setUsername(e.target.value)}
            >
              {["executive", "south", "finance", "operations", "admin"].map(
                (x) => (
                  <option key={x}>{x}</option>
                ),
              )}
            </select>
          </label>
          <label>
            Password
            <input
              autoComplete="current-password"
              type="password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              required
              placeholder="Configured DEMO_PASSWORD"
            />
          </label>
          {error && (
            <p role="alert" className="error">
              {error}
            </p>
          )}
          <button className="primary" disabled={busy}>
            {busy ? "Signing in…" : "Enter workspace"}
          </button>
          <div className="login-foot">
            <ShieldCheck size={16} /> Permission-aware access · Synthetic
            enterprise data
          </div>
        </form>
        <p className="login-bottom">
          From enterprise data to actionable intelligence.
        </p>
      </main>
    );

  const report = job?.state.report;
  const sales =
    job?.state.evidence?.find((e) => e.id === "monthly_sales")?.rows || [];
  const overviewTotal = data.reduce(
    (sum, row) => sum + (typeof row.revenue === "number" ? row.revenue : 0),
    0,
  );
  return (
    <div className="app-shell">
      <aside className={`sidebar ${mobile ? "open" : ""}`}>
        <div className="brand">
          <div className="brand-mark">M</div>
          <span>meridian</span>
        </div>
        <div className="workspace-label">
          RETAIL INTELLIGENCE <span>DEMO</span>
        </div>
        <nav aria-label="Main navigation">
          {pages.map((item, i) => {
            const Icon = icons[i];
            return (
              <button
                className={page === item ? "nav-item active" : "nav-item"}
                onClick={() => {
                  setPage(item);
                  setMobile(false);
                }}
                key={item}
              >
                <Icon size={18} />
                {item}
              </button>
            );
          })}
        </nav>
        <div className="sidebar-bottom">
          <div className="scope">
            <ShieldCheck size={17} />
            <div>
              <strong>Governed workspace</strong>
              <small>{String(user?.region || "Enterprise access")}</small>
            </div>
          </div>
          <div className="user-row">
            <span className="avatar">
              {String(user?.id).slice(0, 1).toUpperCase()}
            </span>
            <div>
              <strong>{String(user?.id)}</strong>
              <small>{String(user?.role)}</small>
            </div>
            <button
              aria-label="Sign out"
              onClick={() => {
                streamRef.current?.abort();
                setToken("");
                setUser(null);
                setJob(null);
                setData([]);
                setTraces([]);
              }}
            >
              <LogOut size={17} />
            </button>
          </div>
        </div>
      </aside>
      <div className="main-shell">
        <header className="topbar">
          <button
            className="mobile-menu"
            aria-label="Open menu"
            onClick={() => setMobile(!mobile)}
          >
            <Menu size={20} />
          </button>
          <span>Workspace</span>
          <ChevronRight size={14} />
          <strong>{page}</strong>
          <div className="topbar-right">
            <span className="synthetic">Synthetic data</span>
            <span className="avatar small">
              {String(user?.id).slice(0, 1).toUpperCase()}
            </span>
          </div>
        </header>
        <main className="content">
          <div className="page-heading">
            <div>
              <span className="eyebrow">MERIDIAN / INTELLIGENCE PLATFORM</span>
              <h1>
                {page === "Investigations" ? "Follow the evidence." : page}
              </h1>
              <p className="muted">
                {
                  {
                    Investigations:
                      "Bring a business question. Trace every answer back to its source.",
                    Overview:
                      "A measured view of your authorized retail operations.",
                    "Data explorer":
                      "Inspect the warehouse and the definitions behind your metrics.",
                    "Knowledge base":
                      "Policies, agreements, and operational context in one place.",
                    Pipelines:
                      "Track ingestion, record validation, and data freshness.",
                    Observability:
                      "Inspect execution performance. Unmeasured results stay unmeasured.",
                  }[page]
                }
              </p>
            </div>
            {page === "Investigations" && (
              <button
                className="secondary"
                onClick={() => {
                  setJob(null);
                  setTraces([]);
                  setQuestion("");
                  setFollowUp(false);
                }}
                disabled={busy}
              >
                <Plus size={16} />
                New investigation
              </button>
            )}
          </div>
          {error && (
            <div className="error" role="alert">
              {error}
              <button aria-label="Dismiss error" onClick={() => setError("")}>
                <X size={16} />
              </button>
            </div>
          )}

          {page === "Investigations" && (
            <>
              <div className="investigation-layout">
                <section>
                  <form className="composer" onSubmit={investigate}>
                    <div className="section-label">
                      <Sparkles size={17} /> ASK MERIDIAN{" "}
                      <span>Evidence-backed analysis</span>
                    </div>
                    <label className="sr-only" htmlFor="question">
                      Business question
                    </label>
                    <textarea
                      id="question"
                      placeholder="Why did revenue decline in South India?"
                      value={question}
                      onChange={(e) => setQuestion(e.target.value)}
                      maxLength={4000}
                      disabled={busy}
                    />
                    <div className="composer-footer">
                      <span>
                        <Database size={14} /> Warehouse{" "}
                        <span className="divider">+</span>
                        <BookOpen size={14} /> Knowledge base
                      </span>
                      <button
                        className="primary"
                        disabled={busy || question.trim().length < 3}
                      >
                        {busy ? (
                          <LoaderCircle size={16} className="spin" />
                        ) : (
                          <Search size={16} />
                        )}{" "}
                        {busy ? "Investigating" : "Investigate"}
                      </button>
                    </div>
                    {job?.status === "completed" && (
                      <label className="follow-up">
                        <input
                          type="checkbox"
                          checked={followUp}
                          onChange={(e) => setFollowUp(e.target.checked)}
                        />
                        Use this investigation as context
                      </label>
                    )}
                  </form>
                  {!job && (
                    <div className="suggestions">
                      <span className="eyebrow">START WITH A QUESTION</span>
                      <div className="suggestion-grid">
                        {suggestions.map((s, i) => (
                          <button key={s} onClick={() => setQuestion(s)}>
                            <span className="suggestion-icon">
                              {i === 0 ? (
                                <BarChart3 size={19} />
                              ) : i === 1 ? (
                                <ShieldCheck size={19} />
                              ) : i === 2 ? (
                                <Activity size={19} />
                              ) : (
                                <Database size={19} />
                              )}
                            </span>
                            <strong>{s}</strong>
                            <span className="muted">
                              {
                                [
                                  "Revenue & operations",
                                  "Contracts & delivery performance",
                                  "Chronological forecast evaluation",
                                  "Quality & product performance",
                                ][i]
                              }
                            </span>
                          </button>
                        ))}
                      </div>
                      <div className="evidence-note">
                        <ShieldCheck size={20} />
                        <div>
                          <strong>Every conclusion has a source.</strong>
                          <p>
                            Meridian combines governed warehouse queries with
                            document evidence. Numerical results are computed,
                            checked, and cited.
                          </p>
                        </div>
                      </div>
                    </div>
                  )}
                  {job && (
                    <section className="panel report">
                      <div className="panel-title">
                        <span>
                          <FileText size={18} />
                          Investigation report
                        </span>
                        <span
                          className={`badge ${report?.status === "verified" ? "verified" : ""}`}
                        >
                          {job.status === "running"
                            ? "In progress"
                            : report?.status?.replaceAll("_", " ") ||
                              job.status}
                        </span>
                        {report && (
                          <button
                            aria-label="Export report"
                            onClick={exportReport}
                          >
                            <Download size={17} />
                          </button>
                        )}
                      </div>
                      <h2>{job.question}</h2>
                      {report ? (
                        <>
                          <p>{report.summary}</p>
                          <div className="report-meta">
                            <span>Scope: {report.scope}</span>
                            <span>Provider: deterministic / configured</span>
                          </div>
                          {sales.length > 0 && <Trend rows={sales} />}
                          <h3>Findings & evidence</h3>
                          {report.findings.map((finding, i) => (
                            <div className="finding" key={i}>
                              <span className="finding-number">{i + 1}</span>
                              <div>
                                {finding.kind && (
                                  <small className="muted">
                                    {finding.kind}
                                  </small>
                                )}
                                <p>{finding.text}</p>
                                <div className="citation-row">
                                  {finding.citations.map((c) => (
                                    <button
                                      key={c}
                                      onClick={() => {
                                        const citation =
                                          job.state.citations?.find(
                                            (x) => x.chunk_id === c,
                                          );
                                        if (citation)
                                          void openDocument(
                                            citation.document_id,
                                          );
                                        else
                                          document
                                            .getElementById(c)
                                            ?.scrollIntoView({
                                              behavior: "smooth",
                                            });
                                      }}
                                    >
                                      <FileText size={12} />
                                      {c.startsWith("sql:")
                                        ? c.slice(4).replaceAll("_", " ")
                                        : "Source document"}
                                    </button>
                                  ))}
                                </div>
                              </div>
                            </div>
                          ))}
                          {report.recommendations.length > 0 && (
                            <div className="recommendation">
                              <h3>Recommended next steps</h3>
                              {report.recommendations.map((r) => (
                                <p key={r}>{r}</p>
                              ))}
                            </div>
                          )}
                          <details>
                            <summary>Analysis output</summary>
                            <pre>
                              {JSON.stringify(report.analysis, null, 2)}
                            </pre>
                          </details>
                          <details>
                            <summary>Scope & limitations</summary>
                            <ul>
                              {report.limitations.map((l) => (
                                <li key={l}>{l}</li>
                              ))}
                            </ul>
                          </details>
                          {job.state.evidence?.map((e) => (
                            <details key={e.id} id={e.citation}>
                              <summary>
                                {e.id.replaceAll("_", " ")}{" "}
                                <span className="muted">
                                  {e.duration_ms} ms
                                </span>
                              </summary>
                              <pre>{e.sql}</pre>
                              <Table rows={e.rows} />
                            </details>
                          ))}
                        </>
                      ) : (
                        <p className="muted">
                          {busy
                            ? "Gathering and verifying authorized evidence…"
                            : "No completed report is available."}
                        </p>
                      )}
                    </section>
                  )}
                </section>
                <aside className="context-panel">
                  <div className="panel">
                    <div className="panel-title">
                      <span>
                        <Activity size={17} />
                        Execution trace
                      </span>
                    </div>
                    {traces.length ? (
                      <ol className="trace">
                        {traces.map((t, i) => (
                          <li key={i}>
                            <span className="trace-check">
                              <Check size={12} />
                            </span>
                            <div>
                              <strong>{t.node}</strong>
                              <p>{t.summary}</p>
                              <small>
                                {t.elapsed_ms
                                  ? `${fmt(t.elapsed_ms)} ms elapsed`
                                  : ""}
                              </small>
                            </div>
                          </li>
                        ))}
                      </ol>
                    ) : (
                      <div className="trace-empty">
                        <div className="trace-symbol">
                          <Activity size={22} />
                        </div>
                        <p>Your investigation, step by step.</p>
                        <small>
                          Tool actions and source checks will appear here as
                          they run.
                        </small>
                      </div>
                    )}
                    {busy && job && (
                      <button
                        className="cancel"
                        onClick={async () => {
                          try {
                            await api(`/investigations/${job.id}/cancel`, {
                              method: "POST",
                            });
                          } catch (e) {
                            setError((e as Error).message);
                          }
                        }}
                      >
                        <Square size={13} />
                        Cancel investigation
                      </button>
                    )}
                  </div>
                  <div className="panel recent">
                    <div className="panel-title">
                      <span>Recent investigations</span>
                    </div>
                    {history.length ? (
                      history.slice(0, 6).map((h) => (
                        <button
                          disabled={busy}
                          key={String(h.id)}
                          onClick={() => openHistory(String(h.id))}
                        >
                          <span>{String(h.question)}</span>
                          <small>{String(h.status)}</small>
                        </button>
                      ))
                    ) : (
                      <p className="muted empty">
                        Your investigation history will appear here.
                      </p>
                    )}
                  </div>
                  <div className="scope-note">
                    <ShieldCheck size={15} />
                    <p>
                      Queries and sources respect your role and regional access.
                    </p>
                  </div>
                </aside>
              </div>
            </>
          )}

          {page === "Overview" && (
            <>
              <div className="kpis">
                <div>
                  <span>Recorded revenue</span>
                  <strong>
                    {data.some((r) => "revenue" in r)
                      ? `₹${fmt(overviewTotal)}`
                      : "Role restricted"}
                  </strong>
                  <small>All available periods · synthetic INR</small>
                </div>
                <div>
                  <span>Gross profit</span>
                  <strong>
                    {data.some((r) => "gross_profit" in r)
                      ? `₹${fmt(data.reduce((s, r) => s + Number(r.gross_profit || 0), 0))}`
                      : "Role restricted"}
                  </strong>
                  <small>Revenue less cost of goods sold</small>
                </div>
                <div>
                  <span>Reporting periods</span>
                  <strong>{data.length}</strong>
                  <small>
                    Most recent: {String(data.at(-1)?.period || "Unavailable")}
                  </small>
                </div>
              </div>
              <section className="panel">
                <div className="panel-title">
                  <span>Performance over time</span>
                  <span className="muted">
                    {String(user?.region || "Enterprise")}
                  </span>
                </div>
                {data.length > 0 ? (
                  <Trend
                    rows={data}
                    metric={"revenue" in data[0] ? "revenue" : "stockout_rate"}
                  />
                ) : (
                  <p className="empty">No observations available.</p>
                )}
                <Table rows={data} />
              </section>
            </>
          )}
          {page === "Data explorer" && (
            <div className="explorer-layout">
              <section className="panel">
                <h2>Governed query console</h2>
                <p className="muted">
                  Read-only SQL over a snapshot of records you can access.
                  Maximum 500 results.
                </p>
                <label className="sr-only" htmlFor="sql">
                  SQL query
                </label>
                <textarea
                  id="sql"
                  className="sql-input"
                  value={sql}
                  onChange={(e) => setSql(e.target.value)}
                />
                <button
                  className="primary"
                  onClick={async () => {
                    try {
                      setData(
                        (
                          await api("/query", {
                            method: "POST",
                            body: JSON.stringify({ sql }),
                          })
                        ).rows,
                      );
                      setError("");
                    } catch (e) {
                      setError((e as Error).message);
                    }
                  }}
                >
                  Run query
                </button>
                <Table rows={data} />
                <h2>Semantic metrics</h2>
                {Object.entries(metrics).map(([name, value]) => (
                  <details key={name}>
                    <summary>{name.replaceAll("_", " ")}</summary>
                    <code>{String(value.formula)}</code>
                    <p>{String(value.meaning)}</p>
                    <p className="muted">{String(value.limitations)}</p>
                  </details>
                ))}
              </section>
              <section className="panel schema">
                <h3>Warehouse schema</h3>
                {Object.entries(schema).map(([name, columns]) => (
                  <details key={name}>
                    <summary>
                      <Database size={14} />
                      {name}
                    </summary>
                    {columns.map((c) => (
                      <p key={String(c.name)}>
                        <code>{String(c.name)}</code>
                        <small>{String(c.type)}</small>
                      </p>
                    ))}
                  </details>
                ))}
              </section>
            </div>
          )}
          {page === "Knowledge base" && (
            <section className="panel">
              <form
                className="search-form"
                onSubmit={async (e) => {
                  e.preventDefault();
                  try {
                    setData(
                      await api(
                        `/documents/search?q=${encodeURIComponent(search)}`,
                      ),
                    );
                  } catch (e) {
                    setError((e as Error).message);
                  }
                }}
              >
                <Search size={18} />
                <input
                  aria-label="Search documents"
                  placeholder="Search agreements, policies, and operational reviews"
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
                <button className="secondary">Search</button>
                <button
                  type="button"
                  className="secondary"
                  onClick={() => loadPage()}
                >
                  All documents
                </button>
              </form>
              {user?.role === "admin" && (
                <label className="upload">
                  Upload public document (PDF, Markdown, text)
                  <input
                    type="file"
                    accept=".pdf,.md,.txt"
                    onChange={async (e) => {
                      const file = e.target.files?.[0];
                      if (!file) return;
                      const form = new FormData();
                      form.append("file", file);
                      try {
                        await api("/documents", { method: "POST", body: form });
                        await loadPage();
                      } catch (error) {
                        setError((error as Error).message);
                      }
                    }}
                  />
                </label>
              )}
              <div className="document-list">
                {data.map((d, i) => (
                  <button
                    key={String(d.id || d.chunk_id || i)}
                    onClick={() => openDocument(String(d.document_id || d.id))}
                  >
                    <span className="document-icon">
                      <FileText size={22} />
                    </span>
                    <div>
                      <strong>{String(d.title)}</strong>
                      <p>
                        {d.text
                          ? String(d.text).slice(0, 180)
                          : `${d.department} · ${d.region || "All regions"} · Version ${d.version}`}
                      </p>
                    </div>
                    <ChevronRight size={17} />
                  </button>
                ))}
              </div>
            </section>
          )}
          {page === "Pipelines" && (
            <section className="panel">
              <div className="panel-title">
                <span>Ingestion execution history</span>
                <button className="secondary" onClick={() => loadPage()}>
                  Refresh
                </button>
              </div>
              <p className="muted">
                Generate an incremental event batch with the documented CLI.
                Duplicate IDs are checked without rebuilding the warehouse.
              </p>
              <Table rows={data} />
            </section>
          )}
          {page === "Observability" && (
            <>
              <div className="kpis">
                {[
                  "investigations",
                  "completed",
                  "median_latency_ms",
                  "p95_latency_ms",
                ].map((key) => (
                  <div key={key}>
                    <span>{key.replaceAll("_", " ")}</span>
                    <strong>{fmt(data[0]?.[key])}</strong>
                    <small>Your investigation executions</small>
                  </div>
                ))}
              </div>
              <section className="panel">
                <h2>Evaluation & instrumentation</h2>
                <Table rows={data} />
                <p className="muted">
                  Retrieval quality and grounded accuracy are measured by the
                  offline evaluation harness, not inferred from successful API
                  calls. See evaluation/results for reproducible results.
                </p>
              </section>
            </>
          )}
          <footer>
            MERIDIAN{" "}
            <span>
              All business records are synthetic. No affiliation with any real
              retailer.
            </span>
            <span>Evidence before conclusions.</span>
          </footer>
        </main>
      </div>
      {selectedDoc && (
        <div className="modal-backdrop" onClick={() => setSelectedDoc(null)}>
          <section
            className="modal"
            role="dialog"
            aria-modal="true"
            aria-label="Source document"
            onClick={(e) => e.stopPropagation()}
          >
            <button
              className="modal-close"
              aria-label="Close document"
              onClick={() => setSelectedDoc(null)}
            >
              <X />
            </button>
            <span className="eyebrow">
              SOURCE DOCUMENT · VERSION {String(selectedDoc.version)}
            </span>
            <h2>{String(selectedDoc.title)}</h2>
            <p className="source-body">{String(selectedDoc.body)}</p>
          </section>
        </div>
      )}
    </div>
  );
}
