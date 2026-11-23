import { Link } from "react-router-dom";

const steps = [
  { title: "Capture", text: "Video streams from your existing CCTV cameras are processed frame by frame." },
  { title: "Detect and track", text: "Vehicles and people are detected and followed across frames to understand motion and impact." },
  { title: "Alert", text: "When a collision is recognised, an alert with the clip and location goes out immediately." },
];

const features = [
  { icon: "◉", title: "Real-time detection", text: "Identifies accidents as they unfold, not after someone reports them." },
  { icon: "⌖", title: "Multi-object tracking", text: "Keeps a persistent ID on every vehicle to analyse speed, direction and impact." },
  { icon: "!", title: "Instant alerts", text: "Notifies operators with the incident snapshot and camera location." },
  { icon: "▤", title: "Incident dashboard", text: "Review events, evidence clips and history in one clean interface." },
  { icon: "⎙", title: "Works with current CCTV", text: "No special hardware: connect the cameras you already have." },
  { icon: "✓", title: "Faster response", text: "Earlier awareness means emergency teams reach the scene sooner." },
];

const tech = ["OpenCV", "YOLO", "ByteTrack", "Python", "Deep learning"];

// routes the auth buttons link to
const LOGIN_URL = "/login";
const REGISTER_URL = "/register";

// shared class strings
const wrap = "mx-auto w-full max-w-[1080px] px-5";
const btn =
  "inline-block rounded-[10px] border-2 border-red-500 bg-red-500 px-[22px] py-3 font-semibold text-white transition-colors hover:border-red-600 hover:bg-red-600 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-red-300 dark:border-red-400 dark:bg-red-400 dark:text-[#140d0e] dark:hover:border-red-500 dark:hover:bg-red-500";
const btnGhost =
  "inline-block rounded-[10px] border-2 border-red-300 px-[22px] py-3 font-semibold text-red-600 transition-colors hover:bg-red-50 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-red-300 dark:border-red-400 dark:text-red-400 dark:hover:bg-[#201416]";
const compact = (c) => c.replace("px-[22px] py-3", "px-4 py-2 text-sm");
const card =
  "rounded-2xl border border-red-100 bg-white p-5 dark:border-[#3a2326] dark:bg-[#140d0e]";
const icon =
  "grid h-[42px] w-[42px] place-items-center bg-red-500 font-extrabold text-white dark:bg-red-400 dark:text-[#140d0e]";
const h2 = "mb-2.5 text-[clamp(1.6rem,3.5vw,2.2rem)] font-bold tracking-tight";
const sub = "mb-9 max-w-[620px] text-[#5f6368] dark:text-[#b9a9ab]";
const alt =
  "border-y border-red-100 bg-red-50 dark:border-[#3a2326] dark:bg-[#201416]";

function DetectionFeed() {
  return (
    <div className="rounded-[18px] border border-red-100 bg-[#1a1214] p-3.5 shadow-[0_20px_50px_rgba(239,68,68,0.14)] dark:border-[#3a2326] dark:bg-[#0b0607]">
      <div className="flex justify-between px-1 pb-2.5 pt-1 text-xs text-[#d9c9cb]">
        <span>Camera 04, main junction</span>
        <span className="font-bold text-[#ff6b73]">● LIVE</span>
      </div>
      <svg viewBox="0 0 400 260" role="img" aria-label="Two vehicles detected in a collision" className="block h-auto w-full rounded-[10px]">
        <rect width="400" height="260" fill="#241719" />
        <polygon points="0,260 400,260 400,150 0,150" fill="#2e2022" />
        <line x1="0" y1="205" x2="400" y2="205" stroke="#5b4346" strokeWidth="3" strokeDasharray="16 12" />
        <rect x="110" y="165" width="80" height="34" rx="8" fill="#6b5659" />
        <rect x="190" y="175" width="76" height="32" rx="8" fill="#8a6f73" transform="rotate(-8 228 190)" />
        <rect x="100" y="150" width="104" height="58" fill="none" stroke="#ff4b55" strokeWidth="2.5" />
        <rect x="100" y="132" width="86" height="18" fill="#ff4b55" />
        <text x="106" y="146" fontSize="11" fontFamily="monospace" fill="#fff">car · ID 12</text>
        <rect x="196" y="154" width="84" height="58" fill="none" stroke="#fff" strokeWidth="2" strokeDasharray="5 4" />
        <rect x="196" y="136" width="84" height="18" fill="#fff" />
        <text x="202" y="150" fontSize="11" fontFamily="monospace" fill="#b01820">bike · ID 15</text>
        <g className="motion-safe:animate-pulse">
          <rect x="20" y="20" width="190" height="34" rx="8" fill="#ff4b55" />
          <text x="34" y="42" fontSize="14" fontWeight="700" fontFamily="sans-serif" fill="#fff">Accident detected</text>
        </g>
      </svg>
    </div>
  );
}

export default function Landing() {
  return (
    <div id="top" className="min-h-screen scroll-smooth bg-white font-sans leading-relaxed text-[#1a1a1a] dark:bg-[#140d0e] dark:text-[#f5eeee]">
      <header className="sticky top-0 z-20 border-b border-red-100 bg-white dark:border-[#3a2326] dark:bg-[#140d0e]">
        <div className={`${wrap} flex h-16 items-center justify-between`}>
          <a href="#top" className="flex items-center gap-2.5 font-extrabold tracking-wider">
            <i className="h-3 w-3 rounded-full bg-red-500 ring-4 ring-red-100 dark:bg-red-400 dark:ring-[#3a2326]" />
            <span>
              DRISTI<b className="text-red-500 dark:text-red-400">ROAD</b>
            </span>
          </a>
          <nav aria-label="Main" className="hidden gap-6 text-[0.95rem] text-[#5f6368] md:flex dark:text-[#b9a9ab]">
            <a href="#how" className="hover:text-red-600 dark:hover:text-red-400">How it works</a>
            <a href="#features" className="hover:text-red-600 dark:hover:text-red-400">Features</a>
            <a href="#tech" className="hover:text-red-600 dark:hover:text-red-400">Technology</a>
          </nav>
          <div className="flex items-center gap-2">
            <Link to={LOGIN_URL} className={compact(btnGhost)}>Login</Link>
            <Link to={REGISTER_URL} className={compact(btn)}>Register</Link>
          </div>
        </div>
      </header>

      <main>
        <div className={`${wrap} grid gap-10 pb-14 pt-11 md:grid-cols-[1.05fr_0.95fr] md:items-center md:pt-[72px]`}>
          <div>
            <h1 className="mb-4 text-[clamp(2.1rem,5vw,3.4rem)] font-bold leading-[1.1] tracking-tight">
              Detect road accidents the moment they happen.
            </h1>
            <p className="max-w-[520px] text-[1.1rem] text-[#5f6368] dark:text-[#b9a9ab]">
              DRISTIROAD watches your existing CCTV feeds, spots collisions in real time and alerts
              responders in seconds, so help arrives sooner.
            </p>
            <div className="mt-7 flex flex-wrap gap-3">
              <Link to={REGISTER_URL} className={btn}>Create an account</Link>
              <Link to={LOGIN_URL} className={btnGhost}>Login</Link>
            </div>
            <div className="mt-9 flex flex-wrap gap-7 text-sm text-[#5f6368] dark:text-[#b9a9ab]">
              {[
                ["24/7", "Automated monitoring"],
                ["Real-time", "Detection and alerts"],
                ["Any CCTV", "No new hardware"],
              ].map(([big, small]) => (
                <div key={big}>
                  <b className="block text-2xl text-red-500 dark:text-red-400">{big}</b>
                  {small}
                </div>
              ))}
            </div>
          </div>
          <DetectionFeed />
        </div>

        <section id="how" className={`${alt} py-16`}>
          <div className={wrap}>
            <h2 className={h2}>How it works</h2>
            <p className={sub}>From camera frame to emergency alert in three automated steps.</p>
            <div className="grid gap-[18px] sm:grid-cols-2 lg:grid-cols-3">
              {steps.map((s, i) => (
                <div className={card} key={s.title}>
                  <div className={`${icon} rounded-full`}>{i + 1}</div>
                  <h3 className="mb-1.5 mt-3 text-[1.05rem] font-semibold">{s.title}</h3>
                  <p className="text-[0.95rem] text-[#5f6368] dark:text-[#b9a9ab]">{s.text}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section id="features" className="py-16">
          <div className={wrap}>
            <h2 className={h2}>Built for faster response</h2>
            <p className={sub}>Everything you need to turn passive cameras into an active safety net.</p>
            <div className="grid gap-[18px] sm:grid-cols-2 lg:grid-cols-3">
              {features.map((f) => (
                <div className={card} key={f.title}>
                  <div className={`${icon} rounded-[10px]`} aria-hidden="true">{f.icon}</div>
                  <h3 className="mb-1.5 mt-3 text-[1.05rem] font-semibold">{f.title}</h3>
                  <p className="text-[0.95rem] text-[#5f6368] dark:text-[#b9a9ab]">{f.text}</p>
                </div>
              ))}
            </div>
          </div>
        </section>

        <section id="tech" className={`${alt} py-16`}>
          <div className={wrap}>
            <h2 className={h2}>Powered by computer vision</h2>
            <p className={sub}>An open, proven stack for detection, tracking and analysis.</p>
            <div className="flex flex-wrap gap-2.5">
              {tech.map((t) => (
                <span key={t} className="rounded-full border border-red-100 bg-white px-4 py-2 text-sm font-semibold dark:border-[#3a2326] dark:bg-[#140d0e]">
                  {t}
                </span>
              ))}
            </div>
          </div>
        </section>

        <section id="get-started" className="py-16">
          <div className={wrap}>
            <div className="rounded-[20px] border border-red-100 bg-red-50 px-6 py-[52px] text-center dark:border-[#3a2326] dark:bg-[#201416]">
              <h2 className={h2}>Make every road a little safer.</h2>
              <p className="mx-auto mb-6 max-w-[520px] text-[#5f6368] dark:text-[#b9a9ab]">
                Create an account to start monitoring your cameras, or log in to review incidents and alerts.
              </p>
              <div className="flex flex-wrap justify-center gap-3">
                <Link to={REGISTER_URL} className={btn}>Register</Link>
                <Link to={LOGIN_URL} className={btnGhost}>Login</Link>
              </div>
            </div>
          </div>
        </section>
      </main>

      <footer className="py-8 text-center text-[0.88rem] text-[#5f6368] dark:text-[#b9a9ab]">
        <div className={wrap}>© 2026 DRISTIROAD · AI-based traffic accident detection · BCA final-year project</div>
      </footer>
    </div>
  );
}