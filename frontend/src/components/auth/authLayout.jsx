import { useState } from "react";
import { Link } from "react-router-dom";

/* ---------- icons ---------- */
const Svg = ({ children }) => (
  <svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    {children}
  </svg>
);
export const MailIcon = () => (<Svg><rect x="3" y="5" width="18" height="14" rx="2" /><path d="m3 7 9 6 9-6" /></Svg>);
export const LockIcon = () => (<Svg><rect x="4" y="11" width="16" height="9" rx="2" /><path d="M8 11V8a4 4 0 0 1 8 0v3" /></Svg>);
export const UserIcon = () => (<Svg><circle cx="12" cy="8" r="4" /><path d="M4 21a8 8 0 0 1 16 0" /></Svg>);
export const PhoneIcon = () => (<Svg><rect x="7" y="2.5" width="10" height="19" rx="2.5" /><path d="M11 18.5h2" /></Svg>);
export const FileIcon = () => (<Svg><path d="M14 3H7a2 2 0 0 0-2 2v14a2 2 0 0 0 2 2h10a2 2 0 0 0 2-2V8z" /><path d="M14 3v5h5M9 13h6M9 17h4" /></Svg>);
const EyeIcon = () => (<Svg><path d="M2 12s3.5-7 10-7 10 7 10 7-3.5 7-10 7S2 12 2 12z" /><circle cx="12" cy="12" r="3" /></Svg>);
const EyeOffIcon = () => (
  <Svg>
    <path d="M3 3l18 18" />
    <path d="M6.6 6.6A17 17 0 0 0 2 12s3.5 7 10 7a9.7 9.7 0 0 0 4-.9M10.6 5.1A9.8 9.8 0 0 1 12 5c6.5 0 10 7 10 7a17 17 0 0 1-3.2 4.2" />
    <path d="M9.9 9.9a3 3 0 0 0 4.2 4.2" />
  </Svg>
);
const CheckIcon = () => (
  <svg width="16" height="16" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2.4" strokeLinecap="round" strokeLinejoin="round" aria-hidden="true">
    <path d="m5 12 5 5 9-10" />
  </svg>
);

/* ---------- shared styles ---------- */
const inputBase =
  "w-full rounded-xl border bg-white py-3 text-[0.95rem] text-[#1a1a1a] placeholder:text-[#9aa0a6] transition focus:outline-none focus:ring-4 dark:bg-[#201416] dark:text-[#f5eeee]";
const inputOk =
  "border-red-100 hover:border-red-200 focus:border-red-400 focus:ring-red-100 dark:border-[#3a2326] dark:hover:border-[#52323a] dark:focus:border-red-400 dark:focus:ring-red-400/20";
const inputBad = "border-red-400 focus:border-red-500 focus:ring-red-100 dark:focus:ring-red-400/20";

export const submitClass =
  "group flex w-full items-center justify-center gap-2 rounded-xl border-2 border-red-500 bg-red-500 px-5 py-3 font-semibold text-white shadow-[0_8px_20px_-8px_rgba(239,68,68,0.6)] transition hover:border-red-600 hover:bg-red-600 focus-visible:outline-none focus-visible:ring-4 focus-visible:ring-red-200 disabled:cursor-not-allowed disabled:opacity-60 dark:border-red-400 dark:bg-red-400 dark:text-[#140d0e] dark:shadow-none dark:hover:border-red-500 dark:hover:bg-red-500 dark:focus-visible:ring-red-400/30";

export const alertClass =
  "rounded-xl border border-red-200 bg-red-50 px-4 py-3 text-sm text-red-700 dark:border-[#3a2326] dark:bg-[#201416] dark:text-red-300";

/* ---------- form fields ---------- */
export function Field({ label, id, error, icon: Icon, right, hint, ...props }) {
  return (
    <div>
      <div className="mb-1.5 flex items-center justify-between">
        <label htmlFor={id} className="text-sm font-medium">{label}</label>
        {hint}
      </div>
      <div className="relative">
        {Icon && (
          <span className="pointer-events-none absolute inset-y-0 left-3.5 flex items-center text-[#9aa0a6]">
            <Icon />
          </span>
        )}
        <input
          id={id}
          aria-invalid={error ? "true" : undefined}
          className={`${inputBase} ${error ? inputBad : inputOk} ${Icon ? "pl-10" : "pl-3.5"} ${right ? "pr-11" : "pr-3.5"}`}
          {...props}
        />
        {right}
      </div>
      {error && (
        <p role="alert" className="mt-1.5 text-sm text-red-600 dark:text-red-400">{error}</p>
      )}
    </div>
  );
}

export function PasswordField(props) {
  const [show, setShow] = useState(false);
  return (
    <Field
      {...props}
      icon={LockIcon}
      type={show ? "text" : "password"}
      right={
        <button
          type="button"
          onClick={() => setShow((v) => !v)}
          aria-label={show ? "Hide password" : "Show password"}
          className="absolute inset-y-0 right-1.5 my-1.5 grid w-9 place-items-center rounded-lg text-[#9aa0a6] hover:bg-red-50 hover:text-red-500 dark:hover:bg-[#2a1a1d]"
        >
          {show ? <EyeOffIcon /> : <EyeIcon />}
        </button>
      }
    />
  );
}

/* ---------- left panel illustration ---------- */
function MiniFeed() {
  return (
    <div className="rounded-2xl border border-red-100 bg-[#1a1214] p-3 shadow-[0_24px_50px_-20px_rgba(239,68,68,0.45)] dark:border-[#3a2326]">
      <div className="flex justify-between px-1 pb-2 text-[11px] text-[#d9c9cb]">
        <span>Camera 04 · Main junction</span>
        <span className="font-bold text-[#ff6b73]">● LIVE</span>
      </div>
      <svg viewBox="0 0 400 200" role="img" aria-label="Collision detected between two vehicles" className="block h-auto w-full rounded-lg">
        <rect width="400" height="200" fill="#241719" />
        <polygon points="0,200 400,200 400,110 0,110" fill="#2e2022" />
        <line x1="0" y1="160" x2="400" y2="160" stroke="#5b4346" strokeWidth="3" strokeDasharray="16 12" />
        <rect x="110" y="122" width="80" height="34" rx="8" fill="#6b5659" />
        <rect x="190" y="132" width="76" height="32" rx="8" fill="#8a6f73" transform="rotate(-8 228 148)" />
        <rect x="100" y="108" width="104" height="58" fill="none" stroke="#ff6b73" strokeWidth="2.5" />
        <rect x="196" y="112" width="84" height="58" fill="none" stroke="#fff" strokeWidth="2" strokeDasharray="5 4" />
        <g className="motion-safe:animate-pulse">
          <rect x="16" y="16" width="176" height="30" rx="8" fill="#ff6b73" />
          <text x="30" y="36" fontSize="13" fontWeight="700" fontFamily="sans-serif" fill="#fff">Accident detected</text>
        </g>
      </svg>
    </div>
  );
}

const points = [
  "Detects collisions in real time from your CCTV",
  "Confirm or reject alerts in one click",
  "Secure, role-based access for every team",
];

/* ---------- page layout ---------- */
export default function AuthLayout({ active, title, subtitle, footer, children }) {
  const tab = (key, to, label) => (
    <Link
      to={to}
      aria-current={active === key ? "page" : undefined}
      className={`flex-1 rounded-lg px-4 py-2 text-center text-sm font-semibold transition ${
        active === key
          ? "bg-white text-red-600 shadow-sm dark:bg-[#140d0e] dark:text-red-400"
          : "text-[#5f6368] hover:text-red-600 dark:text-[#b9a9ab] dark:hover:text-red-400"
      }`}
    >
      {label}
    </Link>
  );

  return (
    <div className="grid min-h-screen bg-white font-sans text-[#1a1a1a] lg:grid-cols-[1.05fr_0.95fr] dark:bg-[#140d0e] dark:text-[#f5eeee]">
      {/* left */}
      <aside className="relative hidden overflow-hidden border-r border-red-100 bg-gradient-to-br from-red-50 via-white to-red-50 p-12 lg:flex lg:flex-col lg:justify-between dark:border-[#3a2326] dark:from-[#201416] dark:via-[#140d0e] dark:to-[#201416]">
        <div aria-hidden="true" className="pointer-events-none absolute -right-24 -top-24 h-72 w-72 rounded-full bg-red-200/40 blur-3xl dark:bg-red-500/10" />
        <Link to="/" className="relative flex items-center gap-2.5 font-extrabold tracking-wider">
          <i className="h-3 w-3 rounded-full bg-red-500 ring-4 ring-red-100 dark:bg-red-400 dark:ring-[#3a2326]" />
          DRISTI<b className="-ml-2 text-red-500 dark:text-red-400">ROAD</b>
        </Link>

        <div className="relative space-y-8">
          <div>
            <h2 className="max-w-md text-4xl font-bold leading-tight tracking-tight">
              Every second counts after an accident.
            </h2>
            <ul className="mt-6 space-y-3">
              {points.map((p) => (
                <li key={p} className="flex items-start gap-3 text-[#5f6368] dark:text-[#b9a9ab]">
                  <span className="mt-0.5 grid h-6 w-6 shrink-0 place-items-center rounded-full bg-red-100 text-red-500 dark:bg-[#3a2326] dark:text-red-400">
                    <CheckIcon />
                  </span>
                  {p}
                </li>
              ))}
            </ul>
          </div>
          <div className="max-w-md"><MiniFeed /></div>
        </div>

        <p className="relative text-sm text-[#5f6368] dark:text-[#b9a9ab]">© 2026 DRISTIROAD</p>
      </aside>

      {/* right */}
      <main className="flex flex-col px-5 py-8 sm:px-10">
        <div className="flex items-center justify-between">
          <Link to="/" className="flex items-center gap-2.5 font-extrabold tracking-wider lg:invisible">
            <i className="h-3 w-3 rounded-full bg-red-500 ring-4 ring-red-100 dark:bg-red-400 dark:ring-[#3a2326]" />
            DRISTI<b className="-ml-2 text-red-500 dark:text-red-400">ROAD</b>
          </Link>
          <Link to="/" className="text-sm text-[#5f6368] hover:text-red-600 dark:text-[#b9a9ab] dark:hover:text-red-400">
            ← Back to home
          </Link>
        </div>

        <div className="flex flex-1 items-center justify-center py-8">
          <div className="w-full max-w-[420px] rounded-3xl border border-red-100 bg-white p-7 shadow-[0_20px_60px_-30px_rgba(239,68,68,0.35)] sm:p-9 dark:border-[#3a2326] dark:bg-[#1a1114] dark:shadow-none">
            <nav aria-label="Account" className="mb-7 flex gap-1 rounded-xl bg-red-50 p-1 dark:bg-[#201416]">
              {tab("login", "/login", "Log in")}
              {tab("register", "/register", "Register")}
            </nav>
            <h1 className="text-2xl font-bold tracking-tight">{title}</h1>
            <p className="mb-6 mt-1.5 text-[#5f6368] dark:text-[#b9a9ab]">{subtitle}</p>
            {children}
            <p className="mt-6 text-center text-sm text-[#5f6368] dark:text-[#b9a9ab]">{footer}</p>
          </div>
        </div>
      </main>
    </div>
  );
}