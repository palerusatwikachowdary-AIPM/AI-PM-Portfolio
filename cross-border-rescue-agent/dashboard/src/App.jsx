import { useState, useEffect } from "react";
import axios from "axios";
import { AlertTriangle, CheckCircle, XCircle, Building2, Compass, Send, Clock, ArrowRight, ArrowLeft, Landmark, LogOut, Lock, TrendingUp, TrendingDown, ShieldCheck, X, Search, Sparkles, Radio, Network, ShieldAlert } from "lucide-react";
import "./App.css";

const API_URL = "http://127.0.0.1:8000";
const CORRIDORS = ["UK -> India", "USA -> India", "UAE -> India", "Singapore -> India", "Germany -> India", "Australia -> India"];
const PROVIDERS = ["Visa", "Mastercard", "SWIFT", "Local_Bank_Transfer"];
const PALETTE = ["#c4402f", "#1f7a6c", "#d9762b", "#2f7d4f", "#6b6656", "#8a6d3b"];

function StampBadge({ decision }) {
  const map = {
    STOP: { color: "#c4402f", label: "STOP" },
    ESCALATE: { color: "#d9762b", label: "ESCALATE" },
    PROCEED: { color: "#2f7d4f", label: "PROCEED" }
  };
  const s = map[decision] || map.PROCEED;
  return <div className="stamp" style={{ borderColor: s.color, color: s.color }}>{s.label}</div>;
}

function num(v) { return v === "" ? "" : Number(v); }
function safeNum(v) { const n = Number(v); return isNaN(n) ? 0 : n; }
function toLakhCr(n) {
  if (n >= 10000000) return `\u20b9${(n / 10000000).toFixed(2)}Cr`;
  return `\u20b9${(n / 100000).toFixed(1)}L`;
}

function BackButton({ onClick }) {
  return <button className="back-btn" onClick={onClick}><ArrowLeft size={15} /> Back</button>;
}

function Tile({ icon, title, subtitle, onClick, accent, children }) {
  return (
    <div className={`tile ${accent ? "tile-accent" : ""}`} onClick={onClick}>
      {children}
      <div className="tile-content">
        <div className="tile-icon">{icon}</div>
        <h3>{title}</h3>
        <p>{subtitle}</p>
      </div>
    </div>
  );
}

function IncidentAlert({ data }) {
  if (!data || !data.incidents || data.incidents.length === 0) return <p className="empty-note">No active incidents right now.</p>;
  return (
    <>
      {data.incidents.map((inc) => (
        <section key={inc.corridor} className="panel incident-panel">
          <div className="incident-header">
            <AlertTriangle size={22} />
            <span className="incident-title">CORRIDOR INCIDENT DETECTED</span>
            <span className="incident-score">{inc.incident_score}/100</span>
          </div>
          <div className="incident-corridor">{inc.corridor}</div>
          <p className="incident-summary">{inc.likely_cause}</p>
          <div className="incident-evidence">
            <span className="incident-evidence-item"><strong>{inc.affected_merchant_count}</strong> merchants affected</span>
            <span className="incident-evidence-item"><strong>{inc.provider_concentration_pct}%</strong> via {inc.top_provider}</span>
            <span className="incident-evidence-item"><strong>{inc.recent_failure_rate_pct}%</strong> now vs <strong>{inc.baseline_failure_rate_pct}%</strong> baseline ({inc.deviation_ratio}x)</span>
            <span className="incident-evidence-item">within <strong>{inc.time_span_minutes}</strong> min</span>
          </div>
          <div className="correlation-merchants">
            {inc.affected_merchants.map((m) => (<span key={m} className="correlation-chip incident-chip">{m}</span>))}
          </div>
        </section>
      ))}
    </>
  );
}

function RecoveryFunnel({ accuracy }) {
  if (!accuracy || accuracy.error) return <p className="empty-note">No batch data available.</p>;
  const { breakdown, proceed_accuracy_pct, proceed_recovered_count, proceed_false_positive_count } = accuracy;
  return (
    <section className="panel funnel-panel">
      <p className="panel-sub">Predict &rarr; Detect &rarr; Diagnose &rarr; Optimize &rarr; Act</p>
      <div className="funnel-stage">
        <div className="funnel-label">Total failed payments processed</div>
        <div className="funnel-track"><div className="funnel-fill-neutral" style={{ width: "100%" }} /></div>
        <div className="funnel-count">{accuracy.total_decisions.toLocaleString()}</div>
      </div>
      <div className="funnel-arrow-row"><span>&darr; Policy engine decides</span></div>
      <div className="funnel-stage">
        <div className="funnel-label">Decision made</div>
        <div className="funnel-stacked-track">
          <div className="funnel-segment" style={{ width: `${breakdown.stop.pct}%`, background: "#c4402f" }} />
          <div className="funnel-segment" style={{ width: `${breakdown.escalate.pct}%`, background: "#d9762b" }} />
          <div className="funnel-segment" style={{ width: `${breakdown.proceed.pct}%`, background: "#1f7a6c" }} />
        </div>
        <div className="funnel-legend">
          <span><span className="dot" style={{ background: "#c4402f" }} />STOP {breakdown.stop.count} ({breakdown.stop.pct}%)</span>
          <span><span className="dot" style={{ background: "#d9762b" }} />ESCALATE {breakdown.escalate.count} ({breakdown.escalate.pct}%)</span>
          <span><span className="dot" style={{ background: "#1f7a6c" }} />PROCEED {breakdown.proceed.count} ({breakdown.proceed.pct}%)</span>
        </div>
      </div>
      <div className="funnel-arrow-row"><span>&darr; Of those approved for recovery</span></div>
      <div className="funnel-stage">
        <div className="funnel-label">Recovery outcome (of {breakdown.proceed.count} approved)</div>
        <div className="funnel-stacked-track">
          <div className="funnel-segment" style={{ width: `${proceed_accuracy_pct}%`, background: "#2f7d4f" }} />
          <div className="funnel-segment" style={{ width: `${100 - proceed_accuracy_pct}%`, background: "#c4402f" }} />
        </div>
        <div className="funnel-legend">
          <span><span className="dot" style={{ background: "#2f7d4f" }} />Recovered {proceed_recovered_count} ({proceed_accuracy_pct}%)</span>
          <span><span className="dot" style={{ background: "#c4402f" }} />Not recovered {proceed_false_positive_count}</span>
        </div>
      </div>
    </section>
  );
}

function CorridorTrendChart({ data }) {
  if (!data || !data.dates || data.dates.length === 0) return null;
  const { dates, series } = data;
  const corridors = Object.keys(series);
  const allValues = corridors.flatMap((c) => series[c].filter((v) => v !== null));
  const maxVal = Math.max(...allValues, 10);
  const width = 640, height = 220, padTop = 16, padBottom = 16, padLeft = 6, padRight = 6;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;
  const xFor = (i) => padLeft + (i / (dates.length - 1)) * plotW;
  const yFor = (v) => padTop + plotH - (v / maxVal) * plotH;
  return (
    <section className="panel">
      <h2>Corridor risk over time</h2>
      <p className="panel-sub">Daily failure rate, last {dates.length} days</p>
      <svg className="chart-svg" viewBox={`0 0 ${width} ${height}`} width="100%" height="220" preserveAspectRatio="none">
        {[0, 0.5, 1].map((f, i) => (<line key={i} x1={padLeft} x2={width - padRight} y1={padTop + plotH * f} y2={padTop + plotH * f} stroke="var(--border)" strokeWidth="1" />))}
        {corridors.map((corridor, ci) => {
          const points = series[corridor].map((v, i) => (v === null ? null : `${xFor(i)},${yFor(v)}`)).filter(Boolean).join(" ");
          return <polyline key={corridor} points={points} fill="none" stroke={PALETTE[ci % PALETTE.length]} strokeWidth="2.5" />;
        })}
      </svg>
      <div className="trend-chart-legend">
        {corridors.map((corridor, ci) => {
          const vals = series[corridor].filter((v) => v !== null);
          const last = vals.length ? vals[vals.length - 1] : 0;
          return (<span key={corridor} className="trend-chart-legend-item"><span className="dot" style={{ background: PALETTE[ci % PALETTE.length] }} />{corridor} <span className="mono">{last}%</span></span>);
        })}
      </div>
    </section>
  );
}

function MoneyFlowChart({ data }) {
  if (!data || !data.dates || data.dates.length === 0) return null;
  const { dates, at_risk_by_day, recovered_by_day } = data;
  const width = 640, height = 220, padTop = 16, padBottom = 16, padLeft = 6, padRight = 6;
  const plotW = width - padLeft - padRight;
  const plotH = height - padTop - padBottom;
  const maxVal = Math.max(...at_risk_by_day, ...recovered_by_day, 1);
  const xFor = (i) => padLeft + (i / (dates.length - 1)) * plotW;
  const yFor = (v) => padTop + plotH - (v / maxVal) * plotH;
  const atRiskPoints = at_risk_by_day.map((v, i) => `${xFor(i)},${yFor(v)}`).join(" ");
  const recoveredPoints = recovered_by_day.map((v, i) => `${xFor(i)},${yFor(v)}`).join(" ");
  const recoveredArea = `${padLeft},${padTop + plotH} ${recoveredPoints} ${width - padRight},${padTop + plotH}`;
  return (
    <section className="panel">
      <h2>Money at risk vs recovered, over time</h2>
      <p className="panel-sub">Daily amounts, last {dates.length} days</p>
      <svg className="chart-svg" viewBox={`0 0 ${width} ${height}`} width="100%" height="220" preserveAspectRatio="none">
        {[0, 0.5, 1].map((f, i) => (<line key={i} x1={padLeft} x2={width - padRight} y1={padTop + plotH * f} y2={padTop + plotH * f} stroke="var(--border)" strokeWidth="1" />))}
        <polygon points={recoveredArea} fill="rgba(47,125,79,0.15)" stroke="none" />
        <polyline points={atRiskPoints} fill="none" stroke="#c4402f" strokeWidth="2.5" />
        <polyline points={recoveredPoints} fill="none" stroke="#2f7d4f" strokeWidth="2.5" />
      </svg>
      <div className="trend-chart-legend">
        <span className="trend-chart-legend-item"><span className="dot" style={{ background: "#c4402f" }} />At risk</span>
        <span className="trend-chart-legend-item"><span className="dot" style={{ background: "#2f7d4f" }} />Recovered</span>
      </div>
    </section>
  );
}

function GlobeIllustration() {
  return (
    <svg width="120" height="120" viewBox="0 0 140 140" className="deco-illustration">
      <circle cx="70" cy="70" r="55" fill="none" stroke="#1f7a6c" strokeWidth="1.5" opacity="0.5" />
      <ellipse cx="70" cy="70" rx="55" ry="22" fill="none" stroke="#1f7a6c" strokeWidth="1" opacity="0.35" />
      <ellipse cx="70" cy="70" rx="30" ry="55" fill="none" stroke="#1f7a6c" strokeWidth="1" opacity="0.35" />
      <line x1="15" y1="70" x2="125" y2="70" stroke="#1f7a6c" strokeWidth="1" opacity="0.35" />
      <path d="M40,45 Q55,20 70,70" stroke="#d9762b" strokeWidth="1.5" fill="none" strokeDasharray="4 3" opacity="0.8" />
      <path d="M105,50 Q90,20 70,70" stroke="#d9762b" strokeWidth="1.5" fill="none" strokeDasharray="4 3" opacity="0.8" />
      <path d="M95,100 Q85,90 70,70" stroke="#d9762b" strokeWidth="1.5" fill="none" strokeDasharray="4 3" opacity="0.8" />
      <circle cx="40" cy="45" r="4" fill="#d9762b" />
      <circle cx="105" cy="50" r="4" fill="#d9762b" />
      <circle cx="95" cy="100" r="4" fill="#d9762b" />
      <circle cx="70" cy="70" r="5" fill="#c4402f" />
    </svg>
  );
}

function ShieldIllustration() {
  return (
    <svg width="100" height="100" viewBox="0 0 120 120" className="deco-illustration">
      <path d="M60,10 L100,25 V55 C100,85 80,100 60,110 C40,100 20,85 20,55 V25 Z" fill="none" stroke="#1f7a6c" strokeWidth="2" opacity="0.5" />
      <path d="M45,60 L55,72 L78,45" fill="none" stroke="#d9762b" strokeWidth="4" strokeLinecap="round" strokeLinejoin="round" />
    </svg>
  );
}

function StorefrontIllustration() {
  return (
    <svg width="100" height="100" viewBox="0 0 120 120" className="deco-illustration">
      <rect x="20" y="50" width="80" height="55" fill="none" stroke="#1f7a6c" strokeWidth="2" opacity="0.5" />
      <path d="M15,50 L60,20 L105,50" fill="none" stroke="#d9762b" strokeWidth="2" opacity="0.7" />
      <rect x="50" y="75" width="20" height="30" fill="none" stroke="#c4402f" strokeWidth="2" opacity="0.7" />
      <line x1="20" y1="50" x2="100" y2="50" stroke="#1f7a6c" strokeWidth="2" opacity="0.5" />
    </svg>
  );
}

function RouteIllustration() {
  return (
    <svg width="70" height="70" viewBox="0 0 100 100" className="tile-watermark">
      <path d="M10,80 Q40,20 90,15" fill="none" stroke="#1f7a6c" strokeWidth="2" strokeDasharray="5 4" />
      <circle cx="10" cy="80" r="4" fill="#c4402f" />
      <path d="M85,10 L92,15 L85,20 Z" fill="#d9762b" />
    </svg>
  );
}

function ChartIllustration() {
  return (
    <svg width="70" height="70" viewBox="0 0 100 100" className="tile-watermark">
      <rect x="15" y="55" width="14" height="30" fill="#1f7a6c" opacity="0.5" />
      <rect x="35" y="35" width="14" height="50" fill="#d9762b" opacity="0.5" />
      <rect x="55" y="45" width="14" height="40" fill="#c4402f" opacity="0.5" />
      <rect x="75" y="20" width="14" height="65" fill="#2f7d4f" opacity="0.5" />
    </svg>
  );
}

function LoginScreen({ onLogin }) {
  const [username, setUsername] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const quickLogin = async (u, p) => {
    setError(""); setLoading(true);
    try {
      const res = await axios.post(`${API_URL}/api/auth/login`, { username: u, password: p });
      if (res.data.success) { onLogin(res.data); } else { setError(res.data.error || "Invalid username or password"); }
    } catch (err) { setError("Could not reach the backend. Is it running on port 8000?"); }
    setLoading(false);
  };

  const submit = async (e) => {
    e.preventDefault();
    await quickLogin(username, password);
  };

  return (
    <div className="login-shell">
      <div className="login-card">
        <div className="brand" style={{ marginBottom: 24 }}>
          <span className="brand-mark">&#9670;</span>
          <span className="brand-name">Cross-Border Rescue</span>
        </div>
        <div className="login-header-row">
          <div className="login-header-text">
            <h1 className="login-title">Sign in</h1>
            <p className="login-sub">Merchants and Razorpay internal staff use separate accounts.</p>
          </div>
          <GlobeIllustration />
        </div>

        <form onSubmit={submit}>
          <label className="field-label">Username</label>
          <input className="text-input" value={username} onChange={(e) => setUsername(e.target.value)} autoFocus />
          <label className="field-label">Password</label>
          <input className="text-input" type="password" value={password} onChange={(e) => setPassword(e.target.value)} />
          {error && <p className="error-text">{error}</p>}
          <button className="btn-primary" type="submit" disabled={loading}>
            <Lock size={14} style={{ marginRight: 8, verticalAlign: "-2px" }} />
            {loading ? "Signing in..." : "Sign in"}
          </button>
        </form>

        <div className="demo-creds">
          <p className="demo-creds-title">Quick demo login</p>
          <button type="button" className="quick-login-btn" onClick={() => quickLogin("meridian", "merchant123")}>Merchant &mdash; Meridian Exports</button>
          <button type="button" className="quick-login-btn quick-login-internal" onClick={() => quickLogin("razorpay_ops", "internal123")}>Razorpay Internal</button>
        </div>
      </div>
    </div>
  );
}

function MerchantDrilldown({ merchantId, merchantName, onClose }) {
  const [stats, setStats] = useState(null);
  useEffect(() => { axios.get(`${API_URL}/api/merchants/${merchantId}/stats`).then((res) => setStats(res.data)).catch(() => {}); }, [merchantId]);
  return (
    <div className="drilldown-overlay" onClick={onClose}>
      <div className="drilldown-card" onClick={(e) => e.stopPropagation()}>
        <div className="drilldown-header">
          <h2><Search size={16} style={{ verticalAlign: "-3px", marginRight: 6 }} />{merchantName}</h2>
          <button className="logout-btn" onClick={onClose}><X size={14} /></button>
        </div>
        {!stats ? <p className="empty-note">Loading&hellip;</p> : (
          <>
            <div className="ledger-row" style={{ marginTop: 12, paddingTop: 12 }}>
              <div className="ledger-item"><span className="ledger-value">{stats.total_payments}</span><span className="ledger-label">total payments</span></div>
              <div className="ledger-item"><span className="ledger-value" style={{ color: "#c4402f" }}>{stats.failed_payments}</span><span className="ledger-label">failed</span></div>
              <div className="ledger-item"><span className="ledger-value" style={{ color: "#c4402f" }}>{toLakhCr(stats.total_at_risk_inr)}</span><span className="ledger-label">at risk</span></div>
            </div>
            <div className="receipt-divider">Corridor failure rates for this merchant</div>
            {Object.entries(stats.corridor_failure_rates).sort((a, b) => b[1] - a[1]).map(([corridor, rate]) => (
              <div key={corridor} className="receipt-row"><span>{corridor}</span><span className="mono" style={{ color: rate > 30 ? "#c4402f" : rate > 18 ? "#d9762b" : "#2f7d4f" }}>{rate}%</span></div>
            ))}
          </>
        )}
      </div>
    </div>
  );
}

function App() {
  const [user, setUser] = useState(() => {
    const saved = localStorage.getItem("cbr_user");
    return saved ? JSON.parse(saved) : null;
  });
  const [merchantScreen, setMerchantScreen] = useState("home");
  const [internalScreen, setInternalScreen] = useState("home");

  const [corridorData, setCorridorData] = useState([]);
  const [merchantStats, setMerchantStats] = useState(null);
  const [platformData, setPlatformData] = useState(null);
  const [rollingRisk, setRollingRisk] = useState(null);
  const [policyAccuracy, setPolicyAccuracy] = useState(null);
  const [drilldownMerchant, setDrilldownMerchant] = useState(null);
  const [briefing, setBriefing] = useState(null);
  const [briefingLoading, setBriefingLoading] = useState(false);
  const [liveFeed, setLiveFeed] = useState([]);
  const [liveTotal, setLiveTotal] = useState(0);
  const [lastUpdated, setLastUpdated] = useState(null);
  const [secondsAgo, setSecondsAgo] = useState(0);
  const [correlation, setCorrelation] = useState(null);
  const [complianceQueue, setComplianceQueue] = useState(null);
  const [dailyTrend, setDailyTrend] = useState(null);
  const [moneyFlow, setMoneyFlow] = useState(null);
  const [incidentData, setIncidentData] = useState(null);
  const [monthlySummary, setMonthlySummary] = useState(null);
  const [merchantAlerts, setMerchantAlerts] = useState(null);

  const [routeForm, setRouteForm] = useState({ corridor: "UAE -> India", amount_inr: 450000, hour_of_day: 2 });
  const [routeResult, setRouteResult] = useState(null);
  const [routeLoading, setRouteLoading] = useState(false);

  const [form, setForm] = useState({
    payment_id: "RP_92831", corridor: "UAE -> India", provider: "Local_Bank_Transfer",
    amount_inr: 450000, hour_of_day: 2, actual_duration_minutes: 150,
    retry_count: 0, is_compliance_flagged: false
  });
  const [result, setResult] = useState(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState(null);
  const [auditLog, setAuditLog] = useState([]);

  useEffect(() => {
    if (!user) return;
    axios.get(`${API_URL}/api/corridors/baselines`).then((res) => {
      const chartData = Object.entries(res.data).map(([corridor, stats]) => ({ corridor, failureRate: Math.round(stats.failure_rate * 1000) / 10 })).sort((a, b) => b.failureRate - a.failureRate);
      setCorridorData(chartData);
    }).catch(() => {});
  }, [user]);

  useEffect(() => {
    if (!user || user.role !== "merchant") return;
    axios.get(`${API_URL}/api/merchants/${user.merchant_id}/stats`).then((res) => setMerchantStats(res.data)).catch(() => {});
    axios.get(`${API_URL}/api/merchants/${user.merchant_id}/monthly-summary`).then((res) => setMonthlySummary(res.data)).catch(() => {});
    axios.get(`${API_URL}/api/merchants/${user.merchant_id}/alerts`).then((res) => setMerchantAlerts(res.data)).catch(() => {});
  }, [user]);

  useEffect(() => {
    if (!user || user.role !== "internal") return;
    axios.get(`${API_URL}/api/platform/overview`).then((res) => setPlatformData(res.data)).catch(() => {});
    axios.get(`${API_URL}/api/corridors/rolling-risk`).then((res) => setRollingRisk(res.data)).catch(() => {});
    axios.get(`${API_URL}/api/platform/policy-accuracy`).then((res) => setPolicyAccuracy(res.data)).catch(() => {});
    axios.get(`${API_URL}/api/platform/correlation`).then((res) => setCorrelation(res.data)).catch(() => {});
    axios.get(`${API_URL}/api/corridors/daily-trend`).then((res) => setDailyTrend(res.data)).catch(() => {});
    axios.get(`${API_URL}/api/platform/money-flow`).then((res) => setMoneyFlow(res.data)).catch(() => {});
    setBriefingLoading(true);
    axios.get(`${API_URL}/api/platform/briefing`).then((res) => { setBriefing(res.data.briefing); setBriefingLoading(false); }).catch(() => setBriefingLoading(false));
  }, [user]);

  const fetchLiveFeed = () => { axios.get(`${API_URL}/api/platform/live-feed`).then((res) => { setLiveFeed(res.data.events); setLiveTotal(res.data.total_live_generated); setLastUpdated(Date.now()); }).catch(() => {}); };
  const fetchComplianceQueue = () => { axios.get(`${API_URL}/api/platform/compliance-queue`).then((res) => setComplianceQueue(res.data)).catch(() => {}); };
  const fetchIncidentCheck = () => { axios.get(`${API_URL}/api/platform/incident-check`).then((res) => setIncidentData(res.data)).catch(() => {}); };

  useEffect(() => {
    if (!user || user.role !== "internal") return;
    fetchLiveFeed(); fetchComplianceQueue(); fetchIncidentCheck();
    const interval = setInterval(() => { fetchLiveFeed(); fetchComplianceQueue(); fetchIncidentCheck(); }, 15000);
    return () => clearInterval(interval);
  }, [user]);

  useEffect(() => {
    if (!lastUpdated) return;
    const tick = setInterval(() => { setSecondsAgo(Math.floor((Date.now() - lastUpdated) / 1000)); }, 1000);
    return () => clearInterval(tick);
  }, [lastUpdated]);

  const handleLogin = (data) => { localStorage.setItem("cbr_user", JSON.stringify(data)); setUser(data); };

  const logout = () => {
    localStorage.removeItem("cbr_user");
    setUser(null); setMerchantScreen("home"); setInternalScreen("home");
    setMerchantStats(null); setMonthlySummary(null); setMerchantAlerts(null);
    setPlatformData(null); setRollingRisk(null); setPolicyAccuracy(null);
    setDrilldownMerchant(null); setBriefing(null); setLiveFeed([]); setLastUpdated(null);
    setCorrelation(null); setComplianceQueue(null); setDailyTrend(null); setMoneyFlow(null);
    setIncidentData(null); setResult(null); setRouteResult(null); setAuditLog([]);
  };

  const checkRoute = async () => {
    setRouteLoading(true); setRouteResult(null);
    try {
      const payload = { corridor: routeForm.corridor, amount_inr: safeNum(routeForm.amount_inr), hour_of_day: safeNum(routeForm.hour_of_day) };
      const response = await axios.post(`${API_URL}/api/route/recommend`, payload);
      setRouteResult(response.data);
    } catch (err) { setRouteResult(null); }
    setRouteLoading(false);
  };

  const checkPayment = async () => {
    setLoading(true); setError(null); setResult(null);
    try {
      const payload = { ...form, amount_inr: safeNum(form.amount_inr), hour_of_day: safeNum(form.hour_of_day), actual_duration_minutes: safeNum(form.actual_duration_minutes), retry_count: safeNum(form.retry_count), merchant_id: user.merchant_id };
      const response = await axios.post(`${API_URL}/api/payments/check`, payload);
      setResult(response.data);
      const logEntry = { timestamp: new Date().toLocaleTimeString(), payment_id: form.payment_id, corridor: form.corridor, risk_score: response.data.risk_score, decision: response.data.policy_decision.decision };
      setAuditLog((prev) => [logEntry, ...prev].slice(0, 8));
    } catch (err) { setError("Could not reach the backend. Is it running on port 8000?"); }
    setLoading(false);
  };

  const decisionColor = (d) => d === "STOP" ? "#c4402f" : d === "ESCALATE" ? "#d9762b" : "#2f7d4f";
  const barColor = (rate) => rate > 30 ? "#c4402f" : rate > 18 ? "#d9762b" : "#2f7d4f";
  const maxRisk = corridorData.length ? Math.max(...corridorData.map(c => c.failureRate)) : 0;
  const minRisk = corridorData.length ? Math.min(...corridorData.map(c => c.failureRate)) : 0;

  if (!user) return <LoginScreen onLogin={handleLogin} />;

  const incidentCount = incidentData && incidentData.incidents ? incidentData.incidents.length : 0;
  const correlationCount = correlation && correlation.signals ? correlation.signals.length : 0;
  const complianceCount = complianceQueue ? complianceQueue.total_flagged : 0;
  const alertsCount = merchantAlerts ? merchantAlerts.count : 0;

  return (
    <div className="shell">
      <nav className="topbar">
        <div className="brand"><span className="brand-mark">&#9670;</span><span className="brand-name">Cross-Border Rescue</span></div>
        {user.role === "merchant" && (<a href="http://127.0.0.1:8000/checkout/checkout.html" className="realtest-link">Send real test payment &rarr;</a>)}
        <div className="user-pill">
          {user.role === "merchant" ? <Building2 size={15} /> : <Landmark size={15} />}
          <span>{user.display_name}</span>
          <button className="logout-btn" onClick={logout}><LogOut size={13} /></button>
        </div>
      </nav>

      {user.role === "merchant" && merchantScreen === "home" && (
        <>
          <section className="hero">
            <div className="hero-header-row">
              <div className="hero-header-text">
                <h1 className="hero-title">Payments, watched at every border.</h1>
                <p className="hero-sub">Pick a screen below.</p>
                <span className="data-disclaimer">&#9888; Synthetic demo data &mdash; not real transactions</span>
              </div>
              <StorefrontIllustration />
            </div>
          </section>
          <div className="tile-grid">
            <Tile icon={<Compass size={22} />} title="Before Payment" subtitle="Find the safest route before sending" onClick={() => setMerchantScreen("before")}><RouteIllustration /></Tile>
            <Tile icon={<Send size={22} />} title="After Payment" subtitle="Check risk, diagnosis & recovery" onClick={() => setMerchantScreen("after")} accent />
            <Tile icon={<TrendingUp size={22} />} title="This Month & Alerts" subtitle={alertsCount > 0 ? `${alertsCount} alert(s) waiting` : "Your recovery performance"} onClick={() => setMerchantScreen("summary")} />
            <Tile icon={<Network size={22} />} title="Corridor Risk" subtitle="Which routes fail most often" onClick={() => setMerchantScreen("corridors")} />
            <Tile icon={<Clock size={22} />} title="Audit Trail" subtitle={`${auditLog.length} check(s) this session`} onClick={() => setMerchantScreen("audit")} />
          </div>
        </>
      )}

      {user.role === "merchant" && merchantScreen === "before" && (
        <>
          <BackButton onClick={() => setMerchantScreen("home")} />
          <section className="panel">
            <h2>Find the safest route</h2>
            <p className="panel-sub">Haven't sent the payment yet? See which provider carries the least risk.</p>
            <label className="field-label">Corridor</label>
            <div className="chip-row">{CORRIDORS.map((c) => (<button key={c} className={`chip ${routeForm.corridor === c ? "chip-active" : ""}`} onClick={() => setRouteForm(p => ({ ...p, corridor: c }))}>{c}</button>))}</div>
            <div className="input-pair">
              <div className="input-unit"><label className="field-label">Amount</label><div className="unit-field"><span className="unit-prefix">&#8377;</span><input type="number" value={routeForm.amount_inr} onChange={(e) => setRouteForm(p => ({ ...p, amount_inr: num(e.target.value) }))} /></div></div>
              <div className="input-unit"><label className="field-label">Hour sent</label><div className="unit-field"><input type="number" min="0" max="23" value={routeForm.hour_of_day} onChange={(e) => setRouteForm(p => ({ ...p, hour_of_day: num(e.target.value) }))} /><span className="unit-suffix">:00</span></div></div>
            </div>
            <button className="btn-primary btn-teal" onClick={checkRoute} disabled={routeLoading}>{routeLoading ? "Checking..." : "Find safest route"}</button>
            {routeResult && (
              <div className="route-results">
                <div className="receipt-row highlight"><span>Recommended provider</span><span className="mono" style={{ color: "#2f7d4f" }}>{routeResult.recommended_provider} &mdash; {routeResult.recommended_risk_pct}%</span></div>
                {routeResult.ranked_routes.map((r) => (<div key={r.provider} className="receipt-row"><span>{r.provider}</span><span className="mono" style={{ color: barColor(r.predicted_risk_pct) }}>{r.predicted_risk_pct}%</span></div>))}
                {routeResult.timing_suggestion && (<div className="timing-tip"><ArrowRight size={14} /><span>Sending at {routeResult.timing_suggestion.suggested_hour}:00 instead could lower risk from {routeResult.timing_suggestion.current_hour_risk_pct}% to {routeResult.timing_suggestion.suggested_hour_risk_pct}%</span></div>)}
              </div>
            )}
          </section>
        </>
      )}

      {user.role === "merchant" && merchantScreen === "after" && (
        <>
          <BackButton onClick={() => setMerchantScreen("home")} />
          <div className="main-grid">
            <section className="panel">
              <h2>Check a payment</h2>
              <p className="panel-sub">Already sent? See its risk, likely cause, and the safest recovery option.</p>
              <label className="field-label">Payment ID</label>
              <input className="text-input" value={form.payment_id} onChange={(e) => setForm(p => ({ ...p, payment_id: e.target.value }))} />
              <label className="field-label">Corridor</label>
              <div className="chip-row">{CORRIDORS.map((c) => (<button key={c} className={`chip ${form.corridor === c ? "chip-active" : ""}`} onClick={() => setForm(p => ({ ...p, corridor: c }))}>{c}</button>))}</div>
              <label className="field-label">Provider</label>
              <div className="chip-row">{PROVIDERS.map((p) => (<button key={p} className={`chip ${form.provider === p ? "chip-active" : ""}`} onClick={() => setForm(f => ({ ...f, provider: p }))}>{p}</button>))}</div>
              <div className="input-pair">
                <div className="input-unit"><label className="field-label">Amount</label><div className="unit-field"><span className="unit-prefix">&#8377;</span><input type="number" value={form.amount_inr} onChange={(e) => setForm(p => ({ ...p, amount_inr: num(e.target.value) }))} /></div></div>
                <div className="input-unit"><label className="field-label">Hour sent</label><div className="unit-field"><input type="number" min="0" max="23" value={form.hour_of_day} onChange={(e) => setForm(p => ({ ...p, hour_of_day: num(e.target.value) }))} /><span className="unit-suffix">:00</span></div></div>
              </div>
              <div className="input-pair">
                <div className="input-unit"><label className="field-label">Processing time</label><div className="unit-field"><input type="number" value={form.actual_duration_minutes} onChange={(e) => setForm(p => ({ ...p, actual_duration_minutes: num(e.target.value) }))} /><span className="unit-suffix">min</span></div></div>
                <div className="input-unit"><label className="field-label">Retries so far</label><div className="unit-field"><input type="number" min="0" value={form.retry_count} onChange={(e) => setForm(p => ({ ...p, retry_count: num(e.target.value) }))} /></div></div>
              </div>
              <label className="checkbox-row"><input type="checkbox" checked={form.is_compliance_flagged} onChange={(e) => setForm(p => ({ ...p, is_compliance_flagged: e.target.checked }))} />This payment looks suspicious or unusual</label>
              <button className="btn-primary" onClick={checkPayment} disabled={loading}>{loading ? "Analyzing..." : "Analyze this payment"}</button>
              {error && <p className="error-text">{error}</p>}
            </section>
            <section className="panel results-panel">
              <h2>Results</h2>
              {!result && !loading && <p className="empty-note">Fill in the form and analyze to see results here.</p>}
              {loading && <p className="empty-note">Running risk scoring, anomaly detection, AI diagnosis&hellip;</p>}
              {result && (
                <div className="receipt">
                  {result.policy_decision && <StampBadge decision={result.policy_decision.decision} />}
                  <div className="receipt-row"><span>ML risk score</span><span className="mono">{result.risk_score}%</span></div>
                  {result.baseline_risk_score !== undefined && result.baseline_risk_score !== result.risk_score && (<p className="baseline-note">Started at {result.baseline_risk_score}% before sending &mdash; raised due to real-time anomaly evidence below</p>)}
                  <div className="receipt-row"><span>Anomaly status</span><span className="mono">{result.anomaly.severity}</span></div>
                  <div className="receipt-note">Taking {result.anomaly.actual_minutes} min vs {result.anomaly.corridor_median_minutes} min normally ({result.anomaly.deviation_pct}% slower than usual)</div>
                  {result.what_if && (
                    <>
                      <div className="receipt-divider">What-if risk analysis</div>
                      <div className="whatif-row"><span>Current: {result.what_if.current_provider}</span><span className="mono">{result.what_if.current_provider_risk_pct}%</span></div>
                      {result.what_if.provider_switch_reduction_pct > 0 && (<div className="whatif-row whatif-highlight"><span>Switch to {result.what_if.best_alternative_provider}</span><span className="mono" style={{ color: "#2f7d4f" }}>{result.what_if.best_alternative_risk_pct}% (-{result.what_if.provider_switch_reduction_pct}pts)</span></div>)}
                      {result.what_if.timing_suggestion && (<p className="whatif-note">Sending at {result.what_if.timing_suggestion.suggested_hour}:00 instead could lower risk from {result.what_if.timing_suggestion.current_hour_risk_pct}% to {result.what_if.timing_suggestion.suggested_hour_risk_pct}%.</p>)}
                    </>
                  )}
                  {result.compliance && result.compliance.flags.length > 0 && (<><div className="receipt-divider">Compliance flags detected</div>{result.compliance.flags.map((f, i) => (<p key={i} className="compliance-reason">&bull; {f.reason}</p>))}</>)}
                  {result.diagnosis && (<><div className="receipt-divider">AI diagnosis</div><pre className="diagnosis-text">{result.diagnosis}</pre></>)}
                  <div className="receipt-divider">Decision</div>
                  <div className="receipt-note" style={{ color: decisionColor(result.policy_decision.decision) }}>{result.policy_decision.reason}</div>
                  {result.recovery_ranking && (
                    <>
                      <div className="receipt-divider">Recovery options, ranked</div>
                      {result.recovery_ranking.map((item, i) => (
                        <div key={item.action} className="recovery-value-card">
                          <div className="recovery-value-header">
                            {i === 0 && <span className="recommended-tag">RECOMMENDED</span>}
                            <span className="recovery-value-action">{item.action}</span>
                            <span className="mono recovery-value-net">Rs {item.net_expected_value_inr.toLocaleString()}</span>
                          </div>
                          <div className="recovery-value-breakdown">
                            <span>{item.expected_recovery_pct}% success</span>
                            <span>&rarr; Rs {item.expected_recovered_inr.toLocaleString()} expected</span>
                            <span>&minus; Rs {item.recovery_cost_inr.toLocaleString()} cost</span>
                            <span>&minus; Rs {item.risk_penalty_inr.toLocaleString()} risk penalty</span>
                          </div>
                          {i === 0 && item.value_advantage_inr > 0 && (<p className="recovery-value-advantage">+Rs {item.value_advantage_inr.toLocaleString()} vs next-best option</p>)}
                        </div>
                      ))}
                    </>
                  )}
                </div>
              )}
            </section>
          </div>
        </>
      )}

      {user.role === "merchant" && merchantScreen === "summary" && (
        <>
          <BackButton onClick={() => setMerchantScreen("home")} />
          {monthlySummary && (
            <section className="panel">
              <h2>This month</h2>
              <p className="panel-sub">Your recovery performance over the last 30 days</p>
              <div className="ledger-row" style={{ marginTop: 0, paddingTop: 0, borderTop: "none" }}>
                <div className="ledger-item"><span className="ledger-value">{monthlySummary.total_payments}</span><span className="ledger-label">payments</span></div>
                <div className="ledger-item"><span className="ledger-value" style={{ color: "#c4402f" }}>Rs {(monthlySummary.total_at_risk_inr / 100000).toFixed(1)}L</span><span className="ledger-label">at risk</span></div>
                <div className="ledger-item"><span className="ledger-value" style={{ color: "#2f7d4f" }}>Rs {(monthlySummary.total_recovered_inr / 100000).toFixed(1)}L</span><span className="ledger-label">recovered</span></div>
                <div className="ledger-item"><span className="ledger-value">{monthlySummary.recovery_rate_pct}%</span><span className="ledger-label">recovery rate</span></div>
              </div>
            </section>
          )}
          <section className="panel">
            <h2><AlertTriangle size={16} style={{ verticalAlign: "-3px", marginRight: 6 }} />Smart alerts</h2>
            <p className="panel-sub">Things worth your attention right now</p>
            {!merchantAlerts || merchantAlerts.alerts.length === 0 ? <p className="empty-note">No alerts right now.</p> : (
              <div className="trend-list">
                {merchantAlerts.alerts.map((a, i) => (<div key={i} className="trend-row trend-worsening"><AlertTriangle size={16} /><div className="trend-info"><span className="trend-detail">{a.message}</span></div></div>))}
              </div>
            )}
          </section>
        </>
      )}

      {user.role === "merchant" && merchantScreen === "corridors" && (
        <>
          <BackButton onClick={() => setMerchantScreen("home")} />
          <section className="panel">
            <h2>Corridor risk, ranked</h2>
            <p className="panel-sub">Failure rate by route, worst first</p>
            <div className="corridor-ledger">
              {corridorData.map((c) => (
                <div className="corridor-row" key={c.corridor}>
                  <span className="corridor-name">{c.corridor}</span>
                  <div className="corridor-bar-track"><div className="corridor-bar-fill" style={{ width: `${Math.min(c.failureRate * 2, 100)}%`, background: barColor(c.failureRate) }} /></div>
                  <span className="corridor-pct mono" style={{ color: barColor(c.failureRate) }}>{c.failureRate}%</span>
                </div>
              ))}
            </div>
          </section>
        </>
      )}

      {user.role === "merchant" && merchantScreen === "audit" && (
        <>
          <BackButton onClick={() => setMerchantScreen("home")} />
          <section className="panel audit-panel">
            <h2><Clock size={14} style={{ verticalAlign: "-2px", marginRight: 6 }} />Audit trail</h2>
            {auditLog.length === 0 ? <p className="empty-note">No checks run yet this session.</p> : (
              <table className="ledger-table">
                <thead><tr><th>Time</th><th>Payment</th><th>Corridor</th><th>Risk</th><th>Decision</th></tr></thead>
                <tbody>{auditLog.map((e, i) => (<tr key={i}><td className="mono">{e.timestamp}</td><td className="mono">{e.payment_id}</td><td>{e.corridor}</td><td className="mono">{e.risk_score}%</td><td><span className="tag" style={{ color: decisionColor(e.decision), borderColor: decisionColor(e.decision) }}>{e.decision}</span></td></tr>))}</tbody>
              </table>
            )}
          </section>
        </>
      )}

      {user.role === "internal" && internalScreen === "home" && (
        <>
          <section className="hero">
            <div className="hero-header-row">
              <div className="hero-header-text">
                <h1 className="hero-title">Platform-wide payment risk, in one view.</h1>
                <p className="hero-sub">Pick a screen below.</p>
                <span className="data-disclaimer">&#9888; Synthetic demo data &mdash; not real transactions</span>
              </div>
              <ShieldIllustration />
            </div>
          </section>
          <div className="tile-grid">
            <Tile icon={<Sparkles size={22} />} title="AI Briefing" subtitle="Live executive summary" onClick={() => setInternalScreen("briefing")} accent />
            <Tile icon={<AlertTriangle size={22} />} title="Incident Alerts" subtitle={incidentCount > 0 ? `${incidentCount} active incident(s)!` : "No active incidents"} onClick={() => setInternalScreen("incidents")} accent={incidentCount > 0} />
            <Tile icon={<ShieldCheck size={22} />} title="Recovery Funnel" subtitle="The whole pipeline, one picture" onClick={() => setInternalScreen("funnel")}><ChartIllustration /></Tile>
            <Tile icon={<TrendingUp size={22} />} title="Corridor Trends" subtitle="Risk over time, by route" onClick={() => setInternalScreen("trends")} />
            <Tile icon={<TrendingUp size={22} />} title="Money Flow" subtitle="At risk vs recovered, over time" onClick={() => setInternalScreen("moneyflow")} />
            <Tile icon={<Network size={22} />} title="Cross-Merchant Correlation" subtitle={correlationCount > 0 ? `${correlationCount} signal(s)` : "No signals right now"} onClick={() => setInternalScreen("correlation")} />
            <Tile icon={<ShieldAlert size={22} />} title="Compliance Queue" subtitle={`${complianceCount} flagged`} onClick={() => setInternalScreen("compliance")} />
            <Tile icon={<Radio size={22} />} title="Live Activity" subtitle={`${liveTotal} generated this session`} onClick={() => setInternalScreen("live")} />
            <Tile icon={<Landmark size={22} />} title="Platform Performance" subtitle="Totals & policy accuracy" onClick={() => setInternalScreen("performance")} />
            <Tile icon={<Building2 size={22} />} title="Merchant Leaderboard" subtitle="Ranked by risk exposure" onClick={() => setInternalScreen("leaderboard")} />
          </div>
        </>
      )}

      {user.role === "internal" && internalScreen === "briefing" && (
        <>
          <BackButton onClick={() => setInternalScreen("home")} />
          <section className="panel briefing-panel">
            <div className="briefing-header"><Sparkles size={16} /><span>AI briefing &mdash; generated just now from live platform data</span></div>
            {briefingLoading ? <p className="briefing-text briefing-loading">Reading platform data and writing a summary&hellip;</p> : (
              <ul className="briefing-list">{briefing && briefing.split("\n").filter(line => line.trim().length > 0).map((line, i) => (<li key={i}>{line.replace(/^-\s*/, "")}</li>))}</ul>
            )}
          </section>
        </>
      )}

      {user.role === "internal" && internalScreen === "incidents" && (
        <>
          <BackButton onClick={() => setInternalScreen("home")} />
          <IncidentAlert data={incidentData} />
        </>
      )}

      {user.role === "internal" && internalScreen === "funnel" && (
        <>
          <BackButton onClick={() => setInternalScreen("home")} />
          <RecoveryFunnel accuracy={policyAccuracy} />
        </>
      )}

      {user.role === "internal" && internalScreen === "trends" && (
        <>
          <BackButton onClick={() => setInternalScreen("home")} />
          <CorridorTrendChart data={dailyTrend} />
          {rollingRisk && (
            <section className="panel trend-panel">
              <h2>Corridor trend alerts</h2>
              <p className="panel-sub">Last {rollingRisk.recent_window_days} days vs {rollingRisk.baseline_window_days}-day baseline</p>
              <div className="trend-list">
                {rollingRisk.corridors.filter(c => c.trend !== "stable").map((c) => (
                  <div key={c.corridor} className={`trend-row trend-${c.trend}`}>
                    {c.trend === "worsening" ? <TrendingUp size={16} /> : <TrendingDown size={16} />}
                    <div className="trend-info"><span className="trend-corridor">{c.corridor}</span><span className="trend-detail">{c.recent_failure_rate_pct}% now vs {c.baseline_failure_rate_pct}% baseline ({c.trend_delta_pct > 0 ? "+" : ""}{c.trend_delta_pct} pts)</span></div>
                    <span className={`trend-badge trend-badge-${c.trend}`}>{c.trend}</span>
                  </div>
                ))}
                {rollingRisk.corridors.filter(c => c.trend !== "stable").length === 0 && <p className="empty-note">All corridors stable.</p>}
              </div>
            </section>
          )}
          <section className="panel">
            <h2>Corridor risk, ranked</h2>
            <div className="corridor-ledger">
              {corridorData.map((c) => (
                <div className="corridor-row" key={c.corridor}>
                  <span className="corridor-name">{c.corridor}</span>
                  <div className="corridor-bar-track"><div className="corridor-bar-fill" style={{ width: `${Math.min(c.failureRate * 2, 100)}%`, background: barColor(c.failureRate) }} /></div>
                  <span className="corridor-pct mono" style={{ color: barColor(c.failureRate) }}>{c.failureRate}%</span>
                </div>
              ))}
            </div>
          </section>
        </>
      )}

      {user.role === "internal" && internalScreen === "moneyflow" && (<><BackButton onClick={() => setInternalScreen("home")} /><MoneyFlowChart data={moneyFlow} /></>)}

      {user.role === "internal" && internalScreen === "correlation" && (
        <>
          <BackButton onClick={() => setInternalScreen("home")} />
          {correlation && correlation.signals && correlation.signals.length > 0 ? (
            <section className="panel correlation-panel">
              <h2><Network size={16} style={{ verticalAlign: "-3px", marginRight: 6 }} />Cross-merchant correlation (7d/30d)</h2>
              <div className="correlation-list">
                {correlation.signals.map((sig) => (
                  <div key={sig.corridor} className={`correlation-row correlation-${sig.direction}`}>
                    <div className="correlation-main">{sig.direction === "worsening" ? <TrendingUp size={16} /> : <TrendingDown size={16} />}<span className="correlation-corridor">{sig.corridor}</span><span className={`trend-badge trend-badge-${sig.direction}`}>{sig.direction}</span></div>
                    <p className="correlation-detail">{sig.affected_merchant_count} of {sig.total_merchant_count} merchants affected &mdash; likely {sig.likely_cause}.</p>
                    <div className="correlation-merchants">{sig.affected_merchants.map((m) => (<span key={m.merchant_name} className="correlation-chip">{m.merchant_name} ({m.delta_pct > 0 ? "+" : ""}{m.delta_pct}pts)</span>))}</div>
                  </div>
                ))}
              </div>
            </section>
          ) : <p className="empty-note">No correlation signals right now.</p>}
        </>
      )}

      {user.role === "internal" && internalScreen === "compliance" && (
        <>
          <BackButton onClick={() => setInternalScreen("home")} />
          <section className="panel compliance-panel">
            <h2><ShieldAlert size={16} style={{ verticalAlign: "-3px", marginRight: 6 }} />Compliance case queue</h2>
            {!complianceQueue || complianceQueue.queue.length === 0 ? <p className="empty-note">No flagged payments right now.</p> : (
              <div className="live-list">
                {complianceQueue.queue.map((item) => (
                  <div key={item.payment_id} className="compliance-case">
                    <div className="compliance-case-header"><span className={`tag trend-badge-${item.compliance_risk_level === "high" ? "worsening" : "improving"}`}>{item.compliance_risk_level} risk</span><span>{item.merchant_name}</span><span className="mono live-time">{item.timestamp}</span><span className="mono" style={{ marginLeft: "auto" }}>{toLakhCr(item.amount_inr)}</span></div>
                    {item.compliance_flags.map((f, i) => (<p key={i} className="compliance-reason">&bull; {f.reason}</p>))}
                  </div>
                ))}
              </div>
            )}
          </section>
        </>
      )}

      {user.role === "internal" && internalScreen === "live" && (
        <>
          <BackButton onClick={() => setInternalScreen("home")} />
          <section className="panel live-panel">
            <div className="live-header"><span className="live-dot"></span><span>Live activity</span><span className="live-updated">{lastUpdated ? `updated ${secondsAgo}s ago` : "connecting..."}</span><span className="live-total"><Radio size={12} style={{ marginRight: 4, verticalAlign: "-1px" }} />{liveTotal} generated this session</span></div>
            {liveFeed.length === 0 ? <p className="empty-note">Waiting for the first live payments&hellip;</p> : (
              <div className="live-list">
                {liveFeed.map((e) => (
                  <div key={e.payment_id} className="live-row">
                    <span className="mono live-time">{e.timestamp}</span><span>{e.merchant_name}</span><span>{e.corridor}</span><span className="mono">{e.provider}</span><span className="mono">{toLakhCr(e.amount_inr)}</span><span className="mono" style={{ color: barColor(e.risk_score) }}>{e.risk_score}%</span><span className={`tag ${e.status === "failed" ? "tag-failed" : "tag-success"}`}>{e.status}</span>
                  </div>
                ))}
              </div>
            )}
          </section>
        </>
      )}

      {user.role === "internal" && internalScreen === "performance" && (
        <>
          <BackButton onClick={() => setInternalScreen("home")} />
          {platformData && (
            <section className="panel">
              <h2>Platform recovery performance</h2>
              <div className="ledger-row" style={{ marginTop: 0, paddingTop: 0, borderTop: "none" }}>
                <div className="ledger-item"><span className="ledger-value">{platformData.total_payments.toLocaleString()}</span><span className="ledger-label">total payments</span></div>
                <div className="ledger-item"><span className="ledger-value" style={{ color: "#c4402f" }}>{toLakhCr(platformData.total_at_risk_inr)}</span><span className="ledger-label">total at risk</span></div>
                <div className="ledger-item"><span className="ledger-value" style={{ color: "#2f7d4f" }}>{toLakhCr(platformData.total_recovered_inr)}</span><span className="ledger-label">total recovered</span></div>
                <div className="ledger-item"><span className="ledger-value">{platformData.recovery_rate_pct}%</span><span className="ledger-label">recovery rate</span></div>
              </div>
            </section>
          )}
          {policyAccuracy && !policyAccuracy.error && (
            <section className="panel">
              <h2><ShieldCheck size={16} style={{ verticalAlign: "-3px", marginRight: 6 }} />Policy accuracy &amp; honesty report</h2>
              <div className="ledger-row" style={{ marginTop: 0, paddingTop: 0, borderTop: "none" }}>
                <div className="ledger-item"><span className="ledger-value">{policyAccuracy.breakdown.stop.count}</span><span className="ledger-label">stopped ({policyAccuracy.breakdown.stop.pct}%)</span></div>
                <div className="ledger-item"><span className="ledger-value">{policyAccuracy.breakdown.escalate.count}</span><span className="ledger-label">escalated ({policyAccuracy.breakdown.escalate.pct}%)</span></div>
                <div className="ledger-item"><span className="ledger-value" style={{ color: "#2f7d4f" }}>{policyAccuracy.proceed_accuracy_pct}%</span><span className="ledger-label">proceed accuracy</span></div>
                <div className="ledger-item"><span className="ledger-value" style={{ color: "#c4402f" }}>{toLakhCr(policyAccuracy.false_positive_cost_inr)}</span><span className="ledger-label">false-positive cost</span></div>
              </div>
              <p className="honesty-note">Of {policyAccuracy.breakdown.proceed.count} payments approved, {policyAccuracy.proceed_recovered_count} recovered, {policyAccuracy.proceed_false_positive_count} did not &mdash; an honest {policyAccuracy.proceed_accuracy_pct}% hit rate.</p>
            </section>
          )}
        </>
      )}

      {user.role === "internal" && internalScreen === "leaderboard" && (
        <>
          <BackButton onClick={() => setInternalScreen("home")} />
          <section className="panel">
            <h2>Merchant risk leaderboard</h2>
            <p className="panel-sub">Click any row to drill in</p>
            {platformData && (
              <table className="ledger-table">
                <thead><tr><th>Merchant</th><th>Payments</th><th>Failed</th><th>Failure rate</th><th>At risk</th></tr></thead>
                <tbody>
                  {platformData.merchant_leaderboard.map((m) => (
                    <tr key={m.merchant_id} className="clickable-row" onClick={() => setDrilldownMerchant({ id: m.merchant_id, name: m.merchant_name })}>
                      <td>{m.merchant_name}</td><td className="mono">{m.total_payments}</td><td className="mono">{m.failed_payments}</td><td className="mono" style={{ color: barColor(m.failure_rate_pct) }}>{m.failure_rate_pct}%</td><td className="mono">{toLakhCr(m.amount_at_risk_inr)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            )}
          </section>
          {drilldownMerchant && <MerchantDrilldown merchantId={drilldownMerchant.id} merchantName={drilldownMerchant.name} onClose={() => setDrilldownMerchant(null)} />}
        </>
      )}
    </div>
  );
}

export default App;
