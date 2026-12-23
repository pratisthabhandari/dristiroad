import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { API_URL, api, getToken, getUser, logout } from "../lib/api";

const muted = "text-[#5f6368] dark:text-[#b9a9ab]";
const cardBox = "rounded-2xl border border-red-100 bg-white dark:border-[#3a2326] dark:bg-[#1a1114]";
const input =
  "w-full rounded-lg border border-red-200 bg-white px-3 py-2 text-sm focus:border-red-400 focus:outline-none focus:ring-4 focus:ring-red-100 dark:border-[#3a2326] dark:bg-[#201416] dark:focus:ring-red-400/20";
const primaryBtn =
  "rounded-lg bg-red-500 px-3.5 py-2 text-sm font-semibold text-white transition hover:bg-red-600 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-red-200 disabled:cursor-not-allowed disabled:opacity-60 dark:bg-red-400 dark:text-[#140d0e] dark:hover:bg-red-500";
const ghostBtn =
  "rounded-lg border border-red-200 px-3.5 py-2 text-sm font-semibold text-red-600 transition hover:bg-red-50 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-red-100 disabled:cursor-not-allowed disabled:opacity-60 dark:border-[#3a2326] dark:text-red-400 dark:hover:bg-[#201416]";

const jobBadge = {
  queued: "bg-slate-100 text-slate-700 dark:bg-slate-400/15 dark:text-slate-300",
  processing: "bg-amber-100 text-amber-800 dark:bg-amber-400/15 dark:text-amber-300",
  done: "bg-emerald-100 text-emerald-800 dark:bg-emerald-400/15 dark:text-emerald-300",
  failed: "bg-red-100 text-red-700 dark:bg-red-400/15 dark:text-red-300",
};
const jobLabel = { queued: "Waiting", processing: "Analysing", done: "Finished", failed: "Failed" };

const fmtDateTime = (iso) =>
  new Date(iso).toLocaleString(undefined, { month: "short", day: "numeric", hour: "numeric", minute: "2-digit" });

export default function Uploader() {
  const navigate = useNavigate();
  const me = getUser();

  const [jobs, setJobs] = useState([]);
  const [lives, setLives] = useState([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  // upload form
  const [files, setFiles] = useState([]);
  const [camera, setCamera] = useState("My uploaded video");
  const [location, setLocation] = useState("Uploaded footage");
  const [busy, setBusy] = useState(false);
  const fileInput = useRef(null);

  // live form
  const [source, setSource] = useState("0");
  const [liveCamera, setLiveCamera] = useState("Live camera");
  const [liveLocation, setLiveLocation] = useState("Camera location");
  const [show, setShow] = useState(false);
  const [liveBusy, setLiveBusy] = useState(false);

  const load = useCallback(async () => {
    try {
      const [j, l] = await Promise.all([api.get("/uploads/jobs"), api.get("/live")]);
      setJobs(j);
      setLives(l);
    } catch (err) {
      setError(err.message || "Could not load your uploads.");
    }
  }, []);

  useEffect(() => { load(); }, [load]);

  // while a video is being analysed or a camera is running, check again every 3 seconds
  const working = jobs.some((j) => j.status === "queued" || j.status === "processing");
  const anyLive = lives.some((l) => l.status === "running");
  useEffect(() => {
    if (!working && !anyLive) return undefined;
    const id = setInterval(load, 3000);
    return () => clearInterval(id);
  }, [working, anyLive, load]);

  async function upload(ev) {
    ev.preventDefault();
    setError("");
    setNotice("");
    if (!files.length) {
      setError("Choose at least one video file.");
      return;
    }
    const form = new FormData();
    for (const f of files) form.append("files", f);
    form.append("camera_name", camera);
    form.append("location", location);

    setBusy(true);
    try {
      const created = await api.postForm("/uploads/videos", form);
      setNotice(`${created.length} video(s) uploaded. Analysis has started.`);
      setFiles([]);
      if (fileInput.current) fileInput.current.value = "";
      load();
    } catch (err) {
      setError(err.message || "The upload failed.");
    } finally {
      setBusy(false);
    }
  }

  async function startLive(ev) {
    ev.preventDefault();
    setError("");
    setNotice("");
    setLiveBusy(true);
    try {
      await api.post("/live/start", { source, camera_name: liveCamera, location: liveLocation, show });
      setNotice("Live detection started. Your camera picture shows below in a few seconds.");
      load();
    } catch (err) {
      setError(err.message || "Could not start the camera.");
    } finally {
      setLiveBusy(false);
    }
  }

  async function stopLive(id) {
    setLiveBusy(true);
    setError("");
    try {
      await api.post(`/live/${id}/stop`);
      setNotice("Live detection stopped.");
      load();
    } catch (err) {
      setError(err.message || "Could not stop the camera.");
    } finally {
      setLiveBusy(false);
    }
  }

  const running = lives.filter((l) => l.status === "running");

  return (
    <div className="min-h-screen bg-[#fffafa] font-sans text-[#1a1a1a] dark:bg-[#140d0e] dark:text-[#f5eeee]">
      <header className="sticky top-0 z-20 border-b border-red-100 bg-white dark:border-[#3a2326] dark:bg-[#140d0e]">
        <div className="mx-auto flex h-16 w-full max-w-[1100px] items-center justify-between px-5">
          <div className="flex items-center gap-3">
            <Link to="/" className="flex items-center gap-2.5 font-extrabold tracking-wider">
              <i className="h-3 w-3 rounded-full bg-red-500 ring-4 ring-red-100 dark:bg-red-400 dark:ring-[#3a2326]" />
              DRISTI<b className="-ml-2 text-red-500 dark:text-red-400">ROAD</b>
            </Link>
            <span className="hidden rounded-full bg-red-50 px-3 py-1 text-xs font-semibold text-red-600 sm:inline dark:bg-[#201416] dark:text-red-400">
              Uploader
            </span>
          </div>
          <div className="flex items-center gap-3">
            {me && <span className={`hidden text-sm sm:inline ${muted}`}>{me.name}</span>}
            <button onClick={() => { logout(); navigate("/login"); }} className={ghostBtn}>Log out</button>
          </div>
        </div>
      </header>

      <main className="mx-auto w-full max-w-[1100px] px-5 py-8">
        <h1 className="text-2xl font-bold tracking-tight">Send footage for analysis</h1>
        <p className={`mt-1 ${muted}`}>
          Upload accident videos, or start a live camera. The system finds the crashes, cuts a clip for each one
          and sends the alerts to the officer dashboard.
        </p>

        {notice && (
          <p role="status" className="mt-4 flex items-center justify-between gap-3 rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800 dark:border-emerald-400/30 dark:bg-emerald-400/10 dark:text-emerald-300">
            {notice}
            <button onClick={() => setNotice("")} aria-label="Dismiss" className="font-semibold">✕</button>
          </p>
        )}
        {error && (
          <p role="alert" className="mt-4 rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-[#3a2326] dark:bg-[#201416] dark:text-red-300">
            {error}
          </p>
        )}

        <div className="mt-6 grid gap-5 lg:grid-cols-2">
          {/* ---------- upload videos ---------- */}
          <section className={`${cardBox} p-5`} aria-label="Upload accident videos">
            <h2 className="font-semibold">Upload accident videos</h2>
            <p className={`mt-1 text-sm ${muted}`}>You can choose several files at once.</p>
            <form onSubmit={upload} className="mt-4 space-y-3">
              <div>
                <label htmlFor="videos" className="mb-1.5 block text-sm font-medium">Video files</label>
                <label
                  htmlFor="videos"
                  className="flex cursor-pointer items-center gap-3 rounded-xl border border-dashed border-red-200 bg-red-50/50 px-3.5 py-3 text-sm hover:border-red-400 dark:border-[#3a2326] dark:bg-[#201416]"
                >
                  <span className="truncate">
                    {files.length ? `${files.length} file(s) chosen` : "Choose videos (mp4, avi, mov, mkv)"}
                  </span>
                </label>
                <input
                  id="videos"
                  ref={fileInput}
                  type="file"
                  accept="video/*,.mkv"
                  multiple
                  className="sr-only"
                  onChange={(e) => setFiles(Array.from(e.target.files ?? []))}
                />
                {files.length > 0 && (
                  <ul className={`mt-2 space-y-1 text-xs ${muted}`}>
                    {files.map((f) => (
                      <li key={f.name} className="truncate">• {f.name} ({Math.round(f.size / 1048576)} MB)</li>
                    ))}
                  </ul>
                )}
              </div>
              <div>
                <label htmlFor="camera" className="mb-1.5 block text-sm font-medium">Camera name</label>
                <input id="camera" value={camera} onChange={(e) => setCamera(e.target.value)} className={input} maxLength={80} />
              </div>
              <div>
                <label htmlFor="location" className="mb-1.5 block text-sm font-medium">Location</label>
                <input id="location" value={location} onChange={(e) => setLocation(e.target.value)} className={input} maxLength={120} />
              </div>
              <button type="submit" disabled={busy} className={`${primaryBtn} w-full`}>
                {busy ? "Uploading..." : "Upload and analyse"}
              </button>
            </form>
          </section>

          {/* ---------- live camera ---------- */}
          <section className={`${cardBox} p-5`} aria-label="Live camera detection">
            <h2 className="font-semibold">Live camera detection</h2>
            <p className={`mt-1 text-sm ${muted}`}>
              For a webcam type 0. For a CCTV camera paste its stream address, for example rtsp://...
            </p>
            <form onSubmit={startLive} className="mt-4 space-y-3">
              <div>
                <label htmlFor="source" className="mb-1.5 block text-sm font-medium">Camera number or stream address</label>
                <input id="source" value={source} onChange={(e) => setSource(e.target.value)} className={input} maxLength={200} />
              </div>
              <div>
                <label htmlFor="liveCamera" className="mb-1.5 block text-sm font-medium">Camera name</label>
                <input id="liveCamera" value={liveCamera} onChange={(e) => setLiveCamera(e.target.value)} className={input} maxLength={80} />
              </div>
              <div>
                <label htmlFor="liveLocation" className="mb-1.5 block text-sm font-medium">Location</label>
                <input id="liveLocation" value={liveLocation} onChange={(e) => setLiveLocation(e.target.value)} className={input} maxLength={120} />
              </div>
              <label className="flex items-center gap-2 text-sm">
                <input type="checkbox" checked={show} onChange={(e) => setShow(e.target.checked)} className="h-4 w-4 accent-red-500" />
                Also open a window on the computer that runs the backend
              </label>
              <button type="submit" disabled={liveBusy} className={`${primaryBtn} w-full`}>
                {liveBusy ? "Starting..." : "Start live detection"}
              </button>
            </form>

            {running.map((l) => (
              <figure key={l.id} className="mt-4 overflow-hidden rounded-xl border border-red-100 dark:border-[#3a2326]">
                <div className="flex items-center justify-between gap-2 px-3 py-2 text-xs">
                  <span className="truncate font-semibold">{l.camera_name}</span>
                  <span className="flex items-center gap-1.5 font-bold text-red-500 dark:text-red-400">
                    <i className="h-2 w-2 animate-pulse rounded-full bg-red-500 dark:bg-red-400" aria-hidden="true" />
                    LIVE
                  </span>
                </div>
                <img
                  src={`${API_URL}/live/${l.id}/stream?token=${encodeURIComponent(getToken() ?? "")}`}
                  alt={`Live picture from ${l.camera_name}`}
                  className="block aspect-video w-full bg-black object-contain"
                />
                <figcaption className={`px-3 py-2 text-xs ${muted}`}>
                  Your camera opens here. The first picture comes in a few seconds.
                </figcaption>
              </figure>
            ))}

            {running.length > 0 && (
              <ul className="mt-4 space-y-2">
                {running.map((l) => (
                  <li key={l.id} className="flex items-center justify-between gap-3 rounded-xl border border-red-100 px-3 py-2 text-sm dark:border-[#3a2326]">
                    <span className="min-w-0 truncate">
                      <b className="font-semibold">{l.camera_name}</b> · {l.source}
                      <span className={`ml-2 text-xs ${muted}`}>since {fmtDateTime(l.started_at)}</span>
                    </span>
                    <button onClick={() => stopLive(l.id)} disabled={liveBusy} className={ghostBtn}>Stop</button>
                  </li>
                ))}
              </ul>
            )}
          </section>
        </div>

        {/* ---------- jobs ---------- */}
        <section className={`${cardBox} mt-6 p-5`} aria-label="Your uploads">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <h2 className="font-semibold">Your uploads</h2>
            <button onClick={load} className={ghostBtn}>Refresh</button>
          </div>
          {jobs.length === 0 ? (
            <p className={`mt-3 text-sm ${muted}`}>No videos uploaded yet.</p>
          ) : (
            <ul className="mt-3 space-y-2">
              {jobs.map((j) => (
                <li key={j.id} className="rounded-xl border border-red-100 p-3 dark:border-[#3a2326]">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="min-w-0 flex-1 truncate text-sm font-medium">{j.filename}</span>
                    <span className={`rounded-full px-2.5 py-0.5 text-xs font-semibold ${jobBadge[j.status]}`}>
                      {jobLabel[j.status]}
                    </span>
                  </div>
                  <p className={`mt-1 text-xs ${muted}`}>
                    {j.location} · {j.camera_name} · {fmtDateTime(j.created_at)}
                    {j.status === "done" && ` · ${j.alert_count} accident alert(s)`}
                    {j.duration_s ? ` · ${Math.round(j.duration_s)}s of video` : ""}
                  </p>
                  {(j.status === "queued" || j.status === "processing") && (
                    <div className="mt-2 h-1.5 w-full overflow-hidden rounded-full bg-red-100 dark:bg-[#3a2326]"
                         role="progressbar" aria-label={`Analysing ${j.filename}`} aria-valuemin={0} aria-valuemax={100} aria-valuenow={j.progress}>
                      <div className="h-full rounded-full bg-red-500 dark:bg-red-400" style={{ width: `${Math.max(4, j.progress)}%` }} />
                    </div>
                  )}
                  {j.error && <p className="mt-1 text-xs text-red-600 dark:text-red-400">{j.error}</p>}
                </li>
              ))}
            </ul>
          )}
          <p className={`mt-3 text-xs ${muted}`}>
            Alerts go to the officer dashboard. The clip and the snapshot are kept on the server.
          </p>
        </section>
      </main>
    </div>
  );
}
