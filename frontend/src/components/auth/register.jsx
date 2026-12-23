import { useState } from "react";
import { Link } from "react-router-dom";
import AuthLayout, {
  Field, PasswordField, MailIcon, UserIcon, PhoneIcon, FileIcon, submitClass, alertClass,
} from "./authLayout";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000/api";
const MAX_FILE = 5 * 1024 * 1024; // 5 MB, same as the backend

function strength(pw) {
  let score = 0;
  if (pw.length >= 8) score++;
  if (/[a-z]/.test(pw) && /[A-Z]/.test(pw)) score++;
  if (/\d/.test(pw)) score++;
  if (/[^A-Za-z0-9]/.test(pw)) score++;
  return score; // 0-4
}
const levels = [
  { label: "Too short", bar: "bg-red-300" },
  { label: "Weak", bar: "bg-red-400" },
  { label: "Fair", bar: "bg-amber-400" },
  { label: "Good", bar: "bg-emerald-400" },
  { label: "Strong", bar: "bg-emerald-500" },
];

export default function Register() {
  const [form, setForm] = useState({ name: "", phone: "", email: "", password: "", confirm: "" });
  const [role, setRole] = useState("officer");
  const [file, setFile] = useState(null);
  const [errors, setErrors] = useState({});
  const [serverError, setServerError] = useState("");
  const [loading, setLoading] = useState(false);
  const [submitted, setSubmitted] = useState(false);

  const update = (e) => setForm({ ...form, [e.target.name]: e.target.value });
  const score = strength(form.password);

  function validate() {
    const e = {};
    if (!form.name.trim()) e.name = "Enter your full name.";
    if (!/^\+?[0-9]{7,15}$/.test(form.phone.replace(/\s/g, ""))) e.phone = "Enter a valid contact number.";
    if (!/^\S+@\S+\.\S+$/.test(form.email)) e.email = "Enter a valid email address.";
    if (role !== "officer" && role !== "uploader") e.role = "Choose the role you are registering for.";
    if (!file) e.file = "Upload a valid ID as a PDF.";
    else if (!file.name.toLowerCase().endsWith(".pdf")) e.file = "The ID must be a PDF file.";
    else if (file.size > MAX_FILE) e.file = "The file is too large (max 5 MB).";
    if (form.password.length < 8) e.password = "Use at least 8 characters.";
    if (form.confirm !== form.password) e.confirm = "Passwords do not match.";
    return e;
  }

  async function handleSubmit(ev) {
    ev.preventDefault();
    setServerError("");
    const e = validate();
    setErrors(e);
    if (Object.keys(e).length) return;

    const body = new FormData(); // multipart: do not set Content-Type yourself
    body.append("name", form.name);
    body.append("phone", form.phone);
    body.append("email", form.email);
    body.append("password", form.password);
    body.append("requested_role", role);
    body.append("id_document", file);

    setLoading(true);
    try {
      const res = await fetch(`${API_URL}/auth/register`, { method: "POST", body });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) {
        // FastAPI validation errors come back as a list; plain errors as a string
        const detail = Array.isArray(data.detail) ? data.detail[0]?.msg : data.detail;
        throw new Error(detail || "Could not submit your registration.");
      }
      setSubmitted(true);
    } catch (err) {
      setServerError(err.message || "Could not reach the server. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  if (submitted) {
    return (
      <AuthLayout
        active="register"
        title="Request submitted"
        subtitle="Thanks! Your registration is now waiting for review."
        footer={null}
      >
        <p className="rounded-xl border border-red-100 bg-red-50 px-4 py-3 text-sm text-[#5f6368] dark:border-[#3a2326] dark:bg-[#201416] dark:text-[#b9a9ab]">
          The super admin will check your ID and approve your account. You can log in once it has
          been approved.
        </p>
        <Link to="/login" className={`${submitClass} mt-6`}>Go to log in</Link>
      </AuthLayout>
    );
  }

  return (
    <AuthLayout
      active="register"
      title="Request an account"
      subtitle="Your account is activated after the super admin approves it."
      footer={
        <>
          Already approved?{" "}
          <Link to="/login" className="font-semibold text-red-600 hover:underline dark:text-red-400">
            Log in
          </Link>
        </>
      }
    >
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        <Field label="Full name" id="name" name="name" icon={UserIcon} autoComplete="name"
          placeholder="Your name" value={form.name} onChange={update} error={errors.name} />

        <Field label="Contact no" id="phone" name="phone" type="tel" icon={PhoneIcon} autoComplete="tel"
          placeholder="+977 98XXXXXXXX" value={form.phone} onChange={update} error={errors.phone} />

        <Field label="Email" id="email" name="email" type="email" icon={MailIcon}
          autoComplete="email" placeholder="you@example.com" value={form.email} onChange={update} error={errors.email} />

        <fieldset>
          <legend className="mb-1.5 text-sm font-medium">I am registering as</legend>
          <div className="grid grid-cols-2 gap-3">
            {[
              { key: "officer", title: "Officer", hint: "Reviews and confirms alerts" },
              { key: "uploader", title: "Uploader", hint: "Sends videos and live cameras" },
            ].map((r) => (
              <label
                key={r.key}
                className={`flex cursor-pointer items-start gap-2.5 rounded-xl border px-3.5 py-3 text-sm transition ${
                  role === r.key
                    ? "border-red-400 bg-red-50 dark:border-red-400 dark:bg-[#201416]"
                    : "border-red-100 hover:border-red-300 dark:border-[#3a2326] dark:hover:border-[#52323a]"
                }`}
              >
                <input
                  type="radio"
                  name="requested_role"
                  value={r.key}
                  checked={role === r.key}
                  onChange={() => setRole(r.key)}
                  className="mt-0.5 h-4 w-4 accent-red-500"
                />
                <span>
                  <span className="block font-semibold">{r.title}</span>
                  <span className="mt-0.5 block text-xs text-[#5f6368] dark:text-[#b9a9ab]">{r.hint}</span>
                </span>
              </label>
            ))}
          </div>
          {errors.role && <p role="alert" className="mt-1.5 text-sm text-red-600 dark:text-red-400">{errors.role}</p>}
          <p className="mt-2 text-xs text-[#5f6368] dark:text-[#b9a9ab]">
            The super admin checks your ID and approves this role. It can be changed on approval.
          </p>
        </fieldset>

        <div>
          <p className="mb-1.5 text-sm font-medium">Valid ID (PDF)</p>
          <label
            htmlFor="id_document"
            className={`flex cursor-pointer items-center gap-3 rounded-xl border border-dashed bg-red-50/50 px-3.5 py-3 text-sm transition focus-within:ring-4 focus-within:ring-red-100 dark:bg-[#201416] dark:focus-within:ring-red-400/20 ${
              errors.file ? "border-red-400" : "border-red-200 hover:border-red-400 dark:border-[#3a2326]"
            }`}
          >
            <span className="text-red-500 dark:text-red-400"><FileIcon /></span>
            <span className={`truncate ${file ? "" : "text-[#9aa0a6]"}`}>
              {file ? file.name : "Choose a PDF (max 5 MB)"}
            </span>
          </label>
          <input id="id_document" type="file" accept="application/pdf,.pdf" className="sr-only"
            onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          {errors.file && <p role="alert" className="mt-1.5 text-sm text-red-600 dark:text-red-400">{errors.file}</p>}
        </div>

        <div>
          <PasswordField label="Password" id="password" name="password" autoComplete="new-password"
            placeholder="At least 8 characters" value={form.password} onChange={update} error={errors.password} />
          {form.password && (
            <div className="mt-2" aria-live="polite">
              <div className="flex gap-1.5">
                {[1, 2, 3, 4].map((i) => (
                  <span key={i} className={`h-1.5 flex-1 rounded-full ${i <= score ? levels[score].bar : "bg-red-100 dark:bg-[#3a2326]"}`} />
                ))}
              </div>
              <p className="mt-1 text-xs text-[#5f6368] dark:text-[#b9a9ab]">Password strength: {levels[score].label}</p>
            </div>
          )}
        </div>

        <PasswordField label="Confirm password" id="confirm" name="confirm" autoComplete="new-password"
          placeholder="Repeat your password" value={form.confirm} onChange={update} error={errors.confirm} />

        {serverError && <p role="alert" className={alertClass}>{serverError}</p>}

        <button type="submit" disabled={loading} className={submitClass}>
          {loading ? "Submitting..." : "Submit for approval"}
          {!loading && <span aria-hidden="true" className="transition-transform group-hover:translate-x-0.5">→</span>}
        </button>
      </form>
    </AuthLayout>
  );
}