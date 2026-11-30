import { useState } from "react";
import { Link, Navigate, useLocation } from "react-router-dom";

import { useAuth } from "../../auth/useAuth";
import { ErrorList } from "../../components/Alerts";
import Field from "../../components/Field";

export default function LoginPage() {
  const { status, login } = useAuth();
  const location = useLocation();

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [errors, setErrors] = useState([]);
  const [unverified, setUnverified] = useState(false);
  const [busy, setBusy] = useState(false);

  const destination = location.state?.from?.pathname ?? "/portal";

  // Once login succeeds the auth state flips and we are sent on.
  if (status === "authenticated") return <Navigate to={destination} replace />;

  async function onSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setErrors([]);
    setUnverified(false);

    const result = await login(email.trim(), password);

    setBusy(false);
    if (result.ok) return;
    if (result.needsVerification) setUnverified(true);
    else setErrors(result.all);
  }

  return (
    <>
      <h1>Log in</h1>
      <p className="muted">Welcome back.</p>

      <form onSubmit={onSubmit} noValidate>
        <ErrorList messages={errors} />
        {unverified && (
          <div className="notice info" role="status">
            <p>You need to verify your email address before you can log in.</p>
            <p>
              <Link to="/account/check-email" state={{ email: email.trim() }}>
                Resend the verification link
              </Link>
            </p>
          </div>
        )}

        <Field
          id="email"
          label="Email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />
        <Field
          id="password"
          label="Password"
          type="password"
          autoComplete="current-password"
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          required
        />

        <button className="btn" type="submit" disabled={busy || !email || !password}>
          {busy ? "Logging in..." : "Log in"}
        </button>
      </form>

      <p className="auth-links">
        <Link to="/account/password/reset">Forgot your password?</Link>
        <span>
          New here? <Link to="/account/signup">Create an account</Link>
        </span>
      </p>
    </>
  );
}