import { useState } from "react";
import { Link, Navigate, useNavigate } from "react-router-dom";

import { useAuth } from "../../auth/useAuth";
import { ErrorList } from "../../components/Alerts";
import Field from "../../components/Field";

export default function SignupPage() {
  const { status, signup } = useAuth();
  const navigate = useNavigate();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [errors, setErrors] = useState({ fields: {}, form: [] });
  const [busy, setBusy] = useState(false);

  if (status === "authenticated") return <Navigate to="/portal" replace />;

  const mismatch = confirm.length > 0 && confirm !== password;

  async function onSubmit(event) {
    event.preventDefault();
    if (password !== confirm) return;

    setBusy(true);
    setErrors({ fields: {}, form: [] });
    const result = await signup(email.trim(), password);
    setBusy(false);

    if (result.ok && result.needsVerification) {
      navigate("/account/check-email", { state: { email: email.trim() } });
    } else if (!result.ok) {
      setErrors({ fields: result.fields ?? {}, form: result.form ?? [] });
    }
  }

  return (
    <>
      <h1>Create your account</h1>
      <p className="muted">One login for every club and competition you work with.</p>

      <form onSubmit={onSubmit} noValidate>
        <ErrorList messages={errors.form} />

        <Field
          id="email"
          label="Email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          error={errors.fields.email}
          required
        />
        <Field
          id="password"
          label="Password"
          type="password"
          autoComplete="new-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          hint="At least 10 characters. Avoid common passwords."
          error={errors.fields.password}
          required
        />
        <Field
          id="confirm"
          label="Confirm password"
          type="password"
          autoComplete="new-password"
          value={confirm}
          onChange={(e) => setConfirm(e.target.value)}
          error={mismatch ? "Passwords do not match." : undefined}
          required
        />

        <button
          className="btn"
          type="submit"
          disabled={busy || !email || !password || password !== confirm}
        >
          {busy ? "Creating account..." : "Create account"}
        </button>
      </form>

      <p className="auth-links">
        <span>
          Already registered? <Link to="/account/login">Log in</Link>
        </span>
      </p>
    </>
  );
}