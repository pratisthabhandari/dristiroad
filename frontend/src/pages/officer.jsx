import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, getUser, logout } from "../lib/api";

const TABS = [
  { key: "all", label: "All" },
  { key: "pending", label: "Pending" },
  { key: "confirmed", label: "Confirmed" },
  { key: "rejected", label: "False alarms" },
];
const statusLabel = { pending: "Pending review", confirmed: "Confirmed", rejected: "False alarm" };
const statusBadge = {
  pending: "bg-amber-100 text-amber-800 dark:bg-amber-400/15 dark:text-amber-300",
  confirmed: "bg-emerald-100 text-emerald-800 dark:bg-emerald-400/15 dark:text-emerald-300",
  rejected: "bg-red-100 text-red-700 dark:bg-red-400/15 dark:text-red-300",
};

const primarySm =
  "rounded-lg bg-red-500 px-3.5 py-2 text-sm font-semibold text-white transition hover:bg-red-600 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-red-200 disabled:cursor-not-allowed disabled:opacity-60 dark:bg-red-400 dark:text-[#140d0e] dark:hover:bg-red-500 dark:focus-visible:ring-red-400/30";
const ghostSm =
  "rounded-lg border border-red-200 px-3.5 py-2 text-sm font-semibold text-red-600 transition hover:bg-red-50 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-red-100 disabled:cursor-not-allowed disabled:opacity-60 dark:border-[#3a2326] dark:text-red-400 dark:hover:bg-[#201416] dark:focus-visible:ring-red-400/20";
const muted = "text-[#5f6368] dark:text-[#b9a9ab]";
const cardBox = "rounded-2xl border border-red-100 bg-white dark:border-[#3a2326] dark:bg-[#1a1114]";

const levelBadge = {
  Low: "bg-slate-100 text-slate-700 dark:bg-slate-400/15 dark:text-slate-300",
  Moderate: "bg-yellow-100 text-yellow-800 dark:bg-yellow-400/15 dark:text-yellow-300",
  High: "bg-orange-100 text-orange-800 dark:bg-orange-400/15 dark:text-orange-300",
  Critical: "bg-red-600 text-white dark:bg-red-500 dark:text-white",
};
// Same order and weights as backend/app/severity.py: impact > person involved > fire > box overlap > the rest.
const FACTOR_LABELS = {
  impact: "Impact of the crash",
  vulnerable: "Pedestrian or rider involved",
  fire_smoke: "Fire or smoke",
  overlap: "Box overlap",
  downed: "Rider or pedestrian down",
  multi: "Other road users in the crash",
};
const FACTOR_WEIGHTS = { impact: 35, vulnerable: 25, fire_smoke: 15, overlap: 10, downed: 10, multi: 5 };
const capitalise = (s) => (s ? s.charAt(0).toUpperCase() + s.slice(1) : s);

const fmtDateTime = (iso) =>
  new Date(iso).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });
const fmtClock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;

/* ---------- small pieces ---------- */
function Placeholder({ confidence }) {
  return (
    <svg viewBox="0 0 400 225" role="img" aria-label="No snapshot saved for this alert" className="block h-auto w-full rounded-xl">
      <rect width="400" height="225" fill="#241719" />
      <polygon points="0,225 400,225 400,125 0,125" fill="#2e2022" />
      <line x1="0" y1="178" x2="400" y2="178" stroke="#5b4346" strokeWidth="3" strokeDasharray="16 12" />
      <rect x="110" y="138" width="80" height="34" rx="8" fill="#6b5659" />
      <rect x="190" y="148" width="76" height="32" rx="8" fill="#8a6f73" transform="rotate(-8 228 164)" />
      <rect x="100" y="124" width="104" height="58" fill="none" stroke="#ff6b73" strokeWidth="2.5" />
      <rect x="196" y="128" width="84" height="58" fill="none" stroke="#fff" strokeWidth="2" strokeDasharray="5 4" />
      <rect x="14" y="14" width="150" height="26" rx="7" fill="#ff6b73" />
      <text x="26" y="32" fontSize="13" fontWeight="700" fontFamily="sans-serif" fill="#fff">Accident {Math.round(confidence * 100)}%</text>
    </svg>
  );
}

// Loads the real snapshot through the API (it needs the login token), falls back to the placeholder.
function AlertImage({ alert }) {
  const [url, setUrl] = useState(null);

  useEffect(() => {
    if (!alert.has_snapshot) return undefined;
    let objectUrl;
    let cancelled = false;
    api.blob(`/alerts/${alert.id}/snapshot`)
      .then((blob) => {
        if (cancelled) return;
        objectUrl = URL.createObjectURL(blob);
        setUrl(objectUrl);
      })
      .catch(() => {});
    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [alert.id, alert.has_snapshot]);

  if (!url) return <Placeholder confidence={alert.confidence} />;
  return <img src={url} alt="Snapshot of the detected accident" className="block aspect-video w-full rounded-xl object-cover" />;
}

// The clip also needs the login token, so it is fetched as a blob like the snapshot.
function AlertVideo({ alert }) {
  const [url, setUrl] = useState(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    if (!alert.has_clip) return undefined;
    let objectUrl;
    let cancelled = false;
    setUrl(null);
    setFailed(false);
    api.blob(`/alerts/${alert.id}/clip`)
      .then((blob) => {
        if (cancelled) return;
        objectUrl = URL.createObjectURL(blob);
        setUrl(objectUrl);
      })
      .catch(() => {
        if (!cancelled) setFailed(true);
      });
    return () => {
      cancelled = true;
      if (objectUrl) URL.revokeObjectURL(objectUrl);
    };
  }, [alert.id, alert.has_clip]);

  if (!alert.has_clip) return <p className={`mt-3 text-sm ${muted}`}>No video clip was saved for this alert.</p>;
  if (failed) return <p className={`mt-3 text-sm ${muted}`}>The clip could not be loaded for this alert.</p>;
  if (!url) return <p className={`mt-3 text-sm ${muted}`}>Loading clip...</p>;
  return (
    <video
      src={url}
      controls
      muted
      playsInline
      preload="metadata"
      aria-label="Video clip of the detected accident"
      className="mt-3 block aspect-video w-full rounded-xl bg-black"
    />
  );
}

// Severity is estimated by the detector; older alerts have none, so show nothing for them.
function SeverityBadge({ alert }) {
  if (alert.severity == null || !alert.severity_level) return null;
  return (
    <span
      title="Estimated severity of the crash (0-100)"
      className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${levelBadge[alert.severity_level] ?? levelBadge.Low}`}
    >
      {alert.severity_level} · {alert.severity}
    </span>
  );
}

function SeverityBreakdown({ alert }) {
  if (alert.severity == null || !alert.severity_level) return null;
  const factors = Object.entries(alert.severity_factors ?? {}).filter(([k]) => FACTOR_LABELS[k]);
  return (
    <section className="mt-5 rounded-xl border border-red-100 p-4 dark:border-[#3a2326]" aria-label="Estimated severity">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <h3 className="text-sm font-semibold">Estimated severity</h3>
        <div className="flex items-center gap-2">
          {alert.crash_type && <span className={`text-xs ${muted}`}>{capitalise(alert.crash_type)} crash</span>}
          <SeverityBadge alert={alert} />
        </div>
      </div>
      {factors.length > 0 && (
        <ul className="mt-3 space-y-2">
          {factors.map(([k, v]) => (
            <li key={k} className="grid grid-cols-[150px_1fr_36px] items-center gap-3 text-xs sm:grid-cols-[190px_1fr_40px]">
              <span className={muted}>
                {FACTOR_LABELS[k]}{" "}
                <span className="whitespace-nowrap">({FACTOR_WEIGHTS[k] ?? 0}% of score)</span>
              </span>
              <div className="h-1.5 w-full overflow-hidden rounded-full bg-red-100 dark:bg-[#3a2326]" role="progressbar" aria-label={FACTOR_LABELS[k]} aria-valuemin={0} aria-valuemax={100} aria-valuenow={Math.round(v * 100)}>
                <div className="h-full rounded-full bg-red-500 dark:bg-red-400" style={{ width: `${Math.round(v * 100)}%` }} />
              </div>
              <span className="text-right font-medium">{Math.round(v * 100)}%</span>
            </li>
          ))}
        </ul>
      )}
      {/* <p className={`mt-3 text-xs ${muted}`}>
        Impact counts most, then a pedestrian or rider involved, then fire or smoke, then how much the boxes overlap.
        Each factor is scored 0-100% and the score is the weighted total. An automatic estimate from the video,
        not a measured outcome. Check it against the clip.
      </p> */}
    </section>
  );
}

function StatCard({ label, value, hint }) {
  return (
    <div className={`${cardBox} p-4`}>
      <p className={`text-sm ${muted}`}>{label}</p>
      <p className="mt-1 text-3xl font-bold text-red-500 dark:text-red-400">{value}</p>
      {hint && <p className={`mt-0.5 text-xs ${muted}`}>{hint}</p>}
    </div>
  );
}

function Modal({ title, onClose, children }) {
  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div role="dialog" aria-modal="true" aria-label={title} className="max-h-[92vh] w-full max-w-2xl overflow-y-auto rounded-2xl border border-red-100 bg-white p-5 shadow-xl dark:border-[#3a2326] dark:bg-[#1a1114]">
        <div className="mb-4 flex items-center justify-between gap-4">
          <h2 className="text-lg font-bold">{title}</h2>
          <button onClick={onClose} aria-label="Close" className="grid h-8 w-8 place-items-center rounded-lg hover:bg-red-50 dark:hover:bg-[#201416]">✕</button>
        </div>
        {children}
      </div>
    </div>
  );
}

/* ---------- page ---------- */
export default function Officer() {
  const navigate = useNavigate();
  const me = getUser();

  const [alerts, setAlerts] = useState([]);
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [tab, setTab] = useState("all");
  const [selectedId, setSelectedId] = useState(null);
  const [note, setNote] = useState("");
  const [busy, setBusy] = useState(false);
  const [sort, setSort] = useState("newest");

  const load = useCallback(async (silent = false) => {
    if (!silent) setLoading(true);
    setError("");
    try {
      const [list, st] = await Promise.all([api.get("/alerts?limit=50"), api.get("/alerts/stats")]);
      setAlerts(list);
      setStats(st);
    } catch (err) {
      setError(err.message || "Could not load alerts.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const filtered = alerts.filter((a) => tab === "all" || a.status === tab);
  // The API returns the newest first; "severity" puts the most severe on top (alerts without a score go last).
  const visible = sort === "severity" ? [...filtered].sort((x, y) => (y.severity ?? -1) - (x.severity ?? -1)) : filtered;
  const current = alerts.find((a) => a.id === selectedId);
  const perDay = stats?.per_day ?? [];
  const maxDay = Math.max(...perDay.map((d) => d.count), 1);
  const tabCount = (key) => (!stats ? 0 : key === "all" ? stats.total : stats[key]);

  function open(alert) {
    setSelectedId(alert.id);
    setNote(alert.review_note ?? "");
  }

  async function review(alert, status) {
    setBusy(true);
    setError("");
    try {
      const updated = await api.post(`/alerts/${alert.id}/review`, { status, note: note.trim() || null });
      setAlerts((list) => list.map((a) => (a.id === updated.id ? updated : a)));
      setNotice(`${alert.location}: marked as ${statusLabel[status].toLowerCase()}.`);
      setSelectedId(null);
      load(true); // refresh the counts and the chart
    } catch (err) {
      setError(err.message);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="min-h-screen bg-[#fffafa] font-sans text-[#1a1a1a] dark:bg-[#140d0e] dark:text-[#f5eeee]">
      <header className="sticky top-0 z-20 border-b border-red-100 bg-white dark:border-[#3a2326] dark:bg-[#140d0e]">
        <div className="mx-auto flex h-16 w-full max-w-[1100px] items-center justify-between px-5">
          <div className="flex items-center gap-3">
            <Link to="/" className="flex items-center gap-2.5 font-extrabold tracking-wider">
              <i className="h-3 w-3 rounded-full bg-red-500 ring-4 ring-red-100 dark:bg-red-400 dark:ring-[#3a2326]" />
              DRISTI<b className="-ml-2 text-red-500 dark:text-red-400">ROAD</b>
            </Link>
            <span className="hidden rounded-full bg-red-50 px-3 py-1 text-xs font-semibold text-red-600 sm:inline dark:bg-[#201416] dark:text-red-400">Admin officer</span>
          </div>
          <div className="flex items-center gap-3">
            {me && <span className={`hidden text-sm sm:inline ${muted}`}>{me.name}</span>}
            <button onClick={() => { logout(); navigate("/login"); }} className={ghostSm}>Log out</button>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-[1100px] px-5 py-8">
        <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Accident alerts</h1>
            <p className={`mt-1 ${muted}`}>Review what the system detected, then confirm it or mark it as a false alarm.</p>
          </div>
          <div className="flex items-center gap-2">
            <label htmlFor="sort" className="sr-only">Sort alerts</label>
            <select
              id="sort"
              value={sort}
              onChange={(e) => setSort(e.target.value)}
              className="rounded-lg border border-red-200 bg-white px-3 py-2 text-sm font-semibold text-red-600 focus:outline-none focus-visible:ring-4 focus-visible:ring-red-100 dark:border-[#3a2326] dark:bg-[#1a1114] dark:text-red-400 dark:focus-visible:ring-red-400/20"
            >
              <option value="newest">Newest first</option>
              <option value="severity">Most severe first</option>
            </select>
            <button onClick={() => load()} disabled={loading} className={ghostSm}>{loading ? "Refreshing..." : "Refresh"}</button>
          </div>
        </div>

        <div className="mb-6 grid grid-cols-2 gap-3 lg:grid-cols-4">
          <StatCard label="Total alerts" value={stats?.total ?? 0} hint="All time" />
          <StatCard label="Pending review" value={stats?.pending ?? 0} hint="Need your decision" />
          <StatCard label="Confirmed" value={stats?.confirmed ?? 0} />
          <StatCard label="False alarms" value={stats?.rejected ?? 0} />
        </div>

        <section className={`${cardBox} mb-6 p-5`} aria-label="Alerts per day">
          <h2 className="mb-4 font-semibold">Alerts in the last 7 days</h2>
          <div className="flex h-32 items-end gap-3">
            {perDay.map((d) => (
              <div key={d.date} className="flex h-full flex-1 flex-col items-center justify-end gap-1.5">
                <span className={`text-xs ${muted}`}>{d.count}</span>
                <div className="w-full max-w-[44px] rounded-t-lg bg-red-400 dark:bg-red-400/80" style={{ height: `${(d.count / maxDay) * 80}%`, minHeight: d.count ? 6 : 2 }} />
                <span className={`text-xs ${muted}`}>{new Date(`${d.date}T00:00:00`).toLocaleDateString(undefined, { weekday: "short" })}</span>
              </div>
            ))}
          </div>
        </section>

        {notice && (
          <p role="status" className="mb-4 flex items-center justify-between gap-3 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800 dark:border-emerald-400/30 dark:bg-emerald-400/10 dark:text-emerald-300">
            {notice}
            <button onClick={() => setNotice("")} aria-label="Dismiss" className="font-semibold">✕</button>
          </p>
        )}
        {error && (
          <p role="alert" className="mb-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-[#3a2326] dark:bg-[#201416] dark:text-red-300">{error}</p>
        )}

        <div className="mb-4 flex flex-wrap gap-2" role="tablist" aria-label="Filter alerts">
          {TABS.map((t) => (
            <button
              key={t.key}
              role="tab"
              aria-selected={tab === t.key}
              onClick={() => setTab(t.key)}
              className={`rounded-full border px-4 py-1.5 text-sm font-semibold transition ${
                tab === t.key
                  ? "border-red-400 bg-red-50 text-red-600 dark:border-red-400 dark:bg-[#201416] dark:text-red-400"
                  : "border-red-100 bg-white hover:border-red-300 dark:border-[#3a2326] dark:bg-[#1a1114]"
              }`}
            >
              {t.label} <span className={muted}>{tabCount(t.key)}</span>
            </button>
          ))}
        </div>

        {loading && alerts.length === 0 ? (
          <p className={muted}>Loading...</p>
        ) : visible.length === 0 ? (
          <p className="rounded-2xl border border-dashed border-red-200 p-10 text-center dark:border-[#3a2326]">
            <span className={muted}>No alerts here yet. They appear when the system detects an accident.</span>
          </p>
        ) : (
          <ul className="space-y-3">
            {visible.map((a) => (
              <li key={a.id} className={`${cardBox} grid gap-4 p-4 sm:grid-cols-[170px_1fr_auto] sm:items-center`}>
                <AlertImage alert={a} />
                <div className="min-w-0">
                  <div className="flex flex-wrap items-center gap-2">
                    <h3 className="font-semibold">{a.location}</h3>
                    <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${statusBadge[a.status]}`}>{statusLabel[a.status]}</span>
                    <SeverityBadge alert={a} />
                  </div>
                  <p className={`mt-0.5 text-sm ${muted}`}>{a.camera_name} · {fmtDateTime(a.occurred_at)}</p>
                  <div className="mt-2 flex flex-wrap items-center gap-2">
                    {a.objects.map((o, i) => (
                      <span key={i} className="rounded-full bg-red-50 px-2.5 py-0.5 text-xs font-medium text-red-600 dark:bg-[#201416] dark:text-red-400">{o}</span>
                    ))}
                    <span className={`text-xs ${muted}`}>Confidence {Math.round(a.confidence * 100)}%</span>
                  </div>
                </div>
                <button onClick={() => open(a)} className={a.status === "pending" ? primarySm : ghostSm}>
                  {a.status === "pending" ? "Review" : "View"}
                </button>
              </li>
            ))}
          </ul>
        )}
      </main>

      {current && (
        <Modal title={`Alert at ${current.location}`} onClose={() => setSelectedId(null)}>
          <AlertVideo key={current.id} alert={current} />
          <AlertImage alert={current} />
          <dl className="mt-4 grid grid-cols-2 gap-x-4 gap-y-3 text-sm">
            {[
              ["Location", current.location],
              ["Camera", current.camera_name],
              ["Detected", fmtDateTime(current.occurred_at)],
              ["Time in video", fmtClock(current.video_time_s)],
              ["Confidence", `${Math.round(current.confidence * 100)}%`],
              ["Involved", current.objects.join(", ") || "-"],
            ].map(([k, v]) => (
              <div key={k}>
                <dt className={`text-xs ${muted}`}>{k}</dt>
                <dd className="font-medium">{v}</dd>
              </div>
            ))}
            <div>
              <dt className={`text-xs ${muted}`}>Status</dt>
              <dd><span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${statusBadge[current.status]}`}>{statusLabel[current.status]}</span></dd>
            </div>
            {current.reviewed_at && (
              <div>
                <dt className={`text-xs ${muted}`}>Reviewed</dt>
                <dd className="font-medium">{fmtDateTime(current.reviewed_at)}</dd>
              </div>
            )}
          </dl>

          <SeverityBreakdown alert={current} />

          <label htmlFor="note" className="mb-1.5 mt-5 block text-sm font-medium">Note (optional)</label>
          <textarea
            id="note"
            rows={2}
            maxLength={300}
            value={note}
            onChange={(e) => setNote(e.target.value)}
            placeholder="e.g. Two vehicles collided, ambulance requested."
            className="w-full rounded-xl border border-red-100 bg-white p-3 text-sm focus:border-red-400 focus:outline-none focus:ring-4 focus:ring-red-100 dark:border-[#3a2326] dark:bg-[#201416] dark:focus:ring-red-400/20"
          />

          <div className="mt-4 flex flex-wrap justify-end gap-2">
            {current.status !== "pending" && <button disabled={busy} onClick={() => review(current, "pending")} className={ghostSm}>Reopen</button>}
            <button disabled={busy} onClick={() => review(current, "rejected")} className={ghostSm}>Mark as false alarm</button>
            <button disabled={busy} onClick={() => review(current, "confirmed")} className={primarySm}>{busy ? "Saving..." : "Confirm accident"}</button>
          </div>
        </Modal>
      )}
    </div>
  );
}