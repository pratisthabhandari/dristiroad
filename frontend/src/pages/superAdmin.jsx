import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, getUser, logout } from "../lib/api";

const TABS = [
  { key: "pending", label: "Pending" },
  { key: "approved", label: "Approved" },
  { key: "rejected", label: "Rejected" },
];

const statusBadge = {
  pending: "bg-amber-100 text-amber-800 dark:bg-amber-400/15 dark:text-amber-300",
  approved: "bg-emerald-100 text-emerald-800 dark:bg-emerald-400/15 dark:text-emerald-300",
  rejected: "bg-red-100 text-red-700 dark:bg-red-400/15 dark:text-red-300",
};
const roleLabel = { superadmin: "Super admin", officer: "Officer", uploader: "Uploader" };

const primarySm =
  "rounded-lg bg-red-500 px-3.5 py-2 text-sm font-semibold text-white transition hover:bg-red-600 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-red-200 disabled:cursor-not-allowed disabled:opacity-60 dark:bg-red-400 dark:text-[#140d0e] dark:hover:bg-red-500 dark:focus-visible:ring-red-400/30";
const ghostSm =
  "rounded-lg border border-red-200 px-3.5 py-2 text-sm font-semibold text-red-600 transition hover:bg-red-50 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-red-100 disabled:cursor-not-allowed disabled:opacity-60 dark:border-[#3a2326] dark:text-red-400 dark:hover:bg-[#201416] dark:focus-visible:ring-red-400/20";
const muted = "text-[#5f6368] dark:text-[#b9a9ab]";

const fmtDate = (iso) =>
  new Date(iso).toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });

function Modal({ title, onClose, wide, children }) {
  useEffect(() => {
    const onKey = (e) => e.key === "Escape" && onClose();
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [onClose]);

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-black/50 p-4"
      onMouseDown={(e) => e.target === e.currentTarget && onClose()}
    >
      <div
        role="dialog"
        aria-modal="true"
        aria-label={title}
        className={`flex max-h-[90vh] w-full flex-col rounded-2xl border border-red-100 bg-white p-5 shadow-xl dark:border-[#3a2326] dark:bg-[#1a1114] ${wide ? "max-w-3xl" : "max-w-md"}`}
      >
        <div className="mb-4 flex items-center justify-between gap-4">
          <h2 className="text-lg font-bold">{title}</h2>
          <button onClick={onClose} aria-label="Close" className="grid h-8 w-8 place-items-center rounded-lg hover:bg-red-50 dark:hover:bg-[#201416]">✕</button>
        </div>
        {children}
      </div>
    </div>
  );
}

export default function SuperAdmin() {
  const navigate = useNavigate();
  const me = getUser();

  const [users, setUsers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [tab, setTab] = useState("pending");
  const [busyId, setBusyId] = useState(null);
  const [roles, setRoles] = useState({}); // chosen role per user id
  const [idView, setIdView] = useState(null); // { url, name }
  const [rejectTarget, setRejectTarget] = useState(null);
  const [reason, setReason] = useState("");
  const [reasonError, setReasonError] = useState("");

  const load = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      setUsers(await api.get("/admin/users"));
    } catch (err) {
      setError(err.message || "Could not load users.");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  const count = (status) => users.filter((u) => u.status === status).length;
  const visible = users.filter((u) => u.status === tab);
  const replaceUser = (updated) => setUsers((list) => list.map((u) => (u.id === updated.id ? updated : u)));

  async function viewId(user) {
    setBusyId(user.id);
    setError("");
    try {
      const blob = await api.blob(`/admin/users/${user.id}/id-document`);
      setIdView({ url: URL.createObjectURL(blob), name: user.name });
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyId(null);
    }
  }

  function closeId() {
    if (idView) URL.revokeObjectURL(idView.url);
    setIdView(null);
  }

  async function approve(user) {
    const role = roles[user.id] ?? user.requested_role ?? "officer";
    setBusyId(user.id);
    setError("");
    try {
      replaceUser(await api.post(`/admin/users/${user.id}/approve`, { role }));
      setNotice(`${user.name} was approved as ${roleLabel[role]}.`);
    } catch (err) {
      setError(err.message);
    } finally {
      setBusyId(null);
    }
  }

  function openReject(user) {
    setRejectTarget(user);
    setReason("");
    setReasonError("");
  }

  async function confirmReject() {
    if (reason.trim().length < 3) {
      setReasonError("Please give a short reason (at least 3 characters).");
      return;
    }
    const user = rejectTarget;
    setBusyId(user.id);
    setError("");
    try {
      replaceUser(await api.post(`/admin/users/${user.id}/reject`, { reason: reason.trim() }));
      setNotice(user.status === "approved" ? `Access revoked for ${user.name}.` : `${user.name} was rejected.`);
      setRejectTarget(null);
    } catch (err) {
      setReasonError(err.message);
    } finally {
      setBusyId(null);
    }
  }

  return (
    <div className="min-h-screen bg-[#fffafa] font-sans text-[#1a1a1a] dark:bg-[#140d0e] dark:text-[#f5eeee]">
      <header className="sticky top-0 z-20 border-b border-red-100 bg-white dark:border-[#3a2326] dark:bg-[#140d0e]">
        <div className="mx-auto flex h-16 w-full max-w-[1000px] items-center justify-between px-5">
          <div className="flex items-center gap-3">
            <Link to="/" className="flex items-center gap-2.5 font-extrabold tracking-wider">
              <i className="h-3 w-3 rounded-full bg-red-500 ring-4 ring-red-100 dark:bg-red-400 dark:ring-[#3a2326]" />
              DRISTI<b className="-ml-2 text-red-500 dark:text-red-400">ROAD</b>
            </Link>
            <span className="hidden rounded-full bg-red-50 px-3 py-1 text-xs font-semibold text-red-600 sm:inline dark:bg-[#201416] dark:text-red-400">
              Super admin
            </span>
          </div>
          <div className="flex items-center gap-3">
            {me && <span className={`hidden text-sm sm:inline ${muted}`}>{me.name}</span>}
            <button onClick={() => { logout(); navigate("/login"); }} className={ghostSm}>Log out</button>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-[1000px] px-5 py-8">
        <div className="mb-6 flex flex-wrap items-end justify-between gap-3">
          <div>
            <h1 className="text-2xl font-bold tracking-tight">Account requests</h1>
            <p className={`mt-1 ${muted}`}>Review each person’s ID, then approve them with a role or reject them.</p>
          </div>
          <button onClick={load} disabled={loading} className={ghostSm}>{loading ? "Refreshing..." : "Refresh"}</button>
        </div>

        <div className="mb-6 grid grid-cols-3 gap-3">
          {TABS.map((t) => (
            <button
              key={t.key}
              onClick={() => setTab(t.key)}
              aria-pressed={tab === t.key}
              className={`rounded-2xl border p-4 text-left transition ${
                tab === t.key
                  ? "border-red-400 bg-red-50 dark:border-red-400 dark:bg-[#201416]"
                  : "border-red-100 bg-white hover:border-red-300 dark:border-[#3a2326] dark:bg-[#1a1114]"
              }`}
            >
              <span className="block text-2xl font-bold text-red-500 dark:text-red-400">{count(t.key)}</span>
              <span className={`text-sm ${muted}`}>{t.label}</span>
            </button>
          ))}
        </div>

        {notice && (
          <p role="status" className="mb-4 flex items-center justify-between gap-3 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800 dark:border-emerald-400/30 dark:bg-emerald-400/10 dark:text-emerald-300">
            {notice}
            <button onClick={() => setNotice("")} aria-label="Dismiss" className="font-semibold">✕</button>
          </p>
        )}
        {error && (
          <p role="alert" className="mb-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-[#3a2326] dark:bg-[#201416] dark:text-red-300">
            {error}
          </p>
        )}

        {loading && users.length === 0 ? (
          <p className={muted}>Loading...</p>
        ) : visible.length === 0 ? (
          <p className="rounded-2xl border border-dashed border-red-200 p-10 text-center dark:border-[#3a2326]">
            <span className={muted}>No {tab} accounts.</span>
          </p>
        ) : (
          <ul className="space-y-3">
            {visible.map((u) => {
              const busy = busyId === u.id;
              const isSuper = u.role === "superadmin";
              return (
                <li key={u.id} className="rounded-2xl border border-red-100 bg-white p-5 dark:border-[#3a2326] dark:bg-[#1a1114]">
                  <div className="flex flex-wrap items-start justify-between gap-4">
                    <div className="min-w-0">
                      <div className="flex flex-wrap items-center gap-2">
                        <h3 className="font-semibold">{u.name}</h3>
                        <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold capitalize ${statusBadge[u.status]}`}>{u.status}</span>
                        {u.role && (
                          <span className="rounded-full bg-red-50 px-2.5 py-0.5 text-xs font-semibold text-red-600 dark:bg-[#201416] dark:text-red-400">
                            {roleLabel[u.role]}
                          </span>
                        )}
                      </div>
                      <p className={`mt-1 break-all text-sm ${muted}`}>{u.email} · {u.phone}</p>
                      <p className={`text-xs ${muted}`}>
                        Requested {fmtDate(u.created_at)}
                        {u.requested_role && u.status !== "approved" && ` · asked for ${roleLabel[u.requested_role]}`}
                      </p>
                      {u.status === "rejected" && u.rejection_reason && (
                        <p className="mt-2 text-sm">Reason: <span className={muted}>{u.rejection_reason}</span></p>
                      )}
                    </div>

                    {!isSuper && (
                      <div className="flex flex-wrap items-center gap-2">
                        {u.has_id_document && (
                          <button onClick={() => viewId(u)} disabled={busy} className={ghostSm}>View ID</button>
                        )}
                        {u.status !== "approved" && (
                          <>
                            <select
                              aria-label={`Role for ${u.name}`}
                              value={roles[u.id] ?? u.requested_role ?? "officer"}
                              onChange={(e) => setRoles({ ...roles, [u.id]: e.target.value })}
                              className="rounded-lg border border-red-200 bg-white px-2.5 py-2 text-sm dark:border-[#3a2326] dark:bg-[#201416]"
                            >
                              <option value="officer">Officer</option>
                              <option value="uploader">Uploader</option>
                            </select>
                            <button onClick={() => approve(u)} disabled={busy} className={primarySm}>
                              {busy ? "Working..." : "Approve"}
                            </button>
                          </>
                        )}
                        {u.status === "pending" && (
                          <button onClick={() => openReject(u)} disabled={busy} className={ghostSm}>Reject</button>
                        )}
                        {u.status === "approved" && (
                          <button onClick={() => openReject(u)} disabled={busy} className={ghostSm}>Revoke access</button>
                        )}
                      </div>
                    )}
                  </div>
                </li>
              );
            })}
          </ul>
        )}
      </main>

      {idView && (
        <Modal title={`ID document: ${idView.name}`} onClose={closeId} wide>
          <iframe title="ID document" src={idView.url} className="h-[65vh] w-full rounded-xl border border-red-100 dark:border-[#3a2326]" />
          <a href={idView.url} target="_blank" rel="noreferrer" className="mt-3 text-sm font-semibold text-red-600 hover:underline dark:text-red-400">
            Open in a new tab
          </a>
        </Modal>
      )}

      {rejectTarget && (
        <Modal title={rejectTarget.status === "approved" ? `Revoke access: ${rejectTarget.name}` : `Reject ${rejectTarget.name}`} onClose={() => setRejectTarget(null)}>
          <label htmlFor="reason" className="mb-1.5 block text-sm font-medium">Reason (shown to the user)</label>
          <textarea
            id="reason"
            rows={3}
            maxLength={300}
            value={reason}
            onChange={(e) => setReason(e.target.value)}
            placeholder="e.g. The ID is not readable. Please register again."
            className="w-full rounded-xl border border-red-100 bg-white p-3 text-sm focus:border-red-400 focus:outline-none focus:ring-4 focus:ring-red-100 dark:border-[#3a2326] dark:bg-[#201416] dark:focus:ring-red-400/20"
          />
          {reasonError && <p role="alert" className="mt-1.5 text-sm text-red-600 dark:text-red-400">{reasonError}</p>}
          <div className="mt-4 flex justify-end gap-2">
            <button onClick={() => setRejectTarget(null)} className={ghostSm}>Cancel</button>
            <button onClick={confirmReject} disabled={busyId === rejectTarget.id} className={primarySm}>
              {rejectTarget.status === "approved" ? "Revoke access" : "Reject"}
            </button>
          </div>
        </Modal>
      )}
    </div>
  );
}