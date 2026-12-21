import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import AuthLayout, { Field, PasswordField, MailIcon, submitClass, alertClass } from "./authLayout";

const API_URL = import.meta.env.VITE_API_URL ?? "http://localhost:8000/api";

// where each role lands after logging in
const HOME_BY_ROLE = {
  superadmin: "/superadmin",
  officer: "/officer",
  uploader: "/uploader",
};

export default function Login() {
  const navigate = useNavigate();
  const [form, setForm] = useState({ email: "", password: "" });
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const update = (e) => setForm({ ...form, [e.target.name]: e.target.value });

  async function handleSubmit(e) {
    e.preventDefault();
    setError("");

    if (!form.email || !form.password) {
      setError("Please enter your email and password.");
      return;
    }

    setLoading(true);
    try {
      const res = await fetch(`${API_URL}/auth/login`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(form),
      });
      const data = await res.json().catch(() => ({}));
      if (!res.ok) throw new Error(data.detail || data.message || "Invalid email or password.");

      localStorage.setItem("token", data.access_token);
      localStorage.setItem("user", JSON.stringify(data.user));
      navigate(HOME_BY_ROLE[data.user.role] ?? "/");
    } catch (err) {
      setError(err.message || "Could not reach the server. Please try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <AuthLayout
      active="login"
      title="Welcome back"
      subtitle="Log in to review incidents and alerts."
      footer={
        <>
          New to DRISTIROAD?{" "}
          <Link to="/register" className="font-semibold text-red-600 hover:underline dark:text-red-400">
            Create an account
          </Link>
        </>
      }
    >
      <form onSubmit={handleSubmit} noValidate className="space-y-4">
        <Field label="Email" id="email" name="email" type="email" icon={MailIcon}
          autoComplete="email" placeholder="you@example.com" value={form.email} onChange={update} />

        <PasswordField label="Password" id="password" name="password" autoComplete="current-password"
          placeholder="Your password" value={form.password} onChange={update}
          hint={<a href="#" className="text-sm font-medium text-red-600 hover:underline dark:text-red-400">Forgot password?</a>} />

        {error && <p role="alert" className={alertClass}>{error}</p>}

        <button type="submit" disabled={loading} className={submitClass}>
          {loading ? "Logging in..." : "Log in"}
          {!loading && <span aria-hidden="true" className="transition-transform group-hover:translate-x-0.5">→</span>}
        </button>
      </form>
    </AuthLayout>
  );
}