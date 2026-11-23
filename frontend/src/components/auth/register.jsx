import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import AuthLayout, { Field, PasswordField, MailIcon, UserIcon, submitClass, alertClass } from "./authLayout";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000/api";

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
  const navigate = useNavigate();
  const [form, setForm] = useState({ name: "", email: "", password: "", confirm: "" });
  const [errors, setErrors] = useState({});
  const [serverError, setServerError] = useState("");
  const [loading, setLoading] = useState(false);

  const update = (e) => setForm({ ...form, [e.target.name]: e.target.value });
  const score = strength(form.password);

  function validate() {
    const e = {};
    if (!form.name.trim()) e.name = "Enter your full name.";
    if (!/^\S+@\S+\.\S+$/.test(form.email)) e.email = "Enter a valid email address.";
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

    setLoading(true);
    try {
      // TODO: match this endpoint and payload to your backend.
      // Roles (e.g. administrator) should be assigned by the server, not chosen here.
      const res = await fetch(`${API_URL}/auth/register`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: form.name, email: form.email, password: form.password }),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail || data.message || "Could not create the account.");

      navigate("/login");
    } catch (err) {
      setServerError(err.message || "Could not reach the server. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthLayout
      active="register"
      title="Create your account"
      subtitle="It only takes a minute to get started."
      footer={
        <>
          Already have an account?{" "}
          <Link to="/login" className="font-semibold text-red-600 hover:underline dark:text-red-400">
            Log in
          </Link>
        </>
      }
    >
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        <Field label="Full name" id="name" name="name" icon={UserIcon} autoComplete="name"
          placeholder="Your name" value={form.name} onChange={update} error={errors.name} />

        <Field label="Email" id="email" name="email" type="email" icon={MailIcon}
          autoComplete="email" placeholder="you@example.com" value={form.email} onChange={update} error={errors.email} />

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
          {loading ? "Creating account..." : "Create account"}
          {!loading && <span aria-hidden="true" className="transition-transform group-hover:translate-x-0.5">→</span>}
        </button>
      </form>
    </AuthLayout>
  );
}