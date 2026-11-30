import { useState } from "react";
import { Link } from "react-router-dom";

import { requestPasswordReset } from "../../api/auth";
import { ErrorList } from "../../components/Alerts";
import Field from "../../components/Field";

export default function ForgotPasswordPage() {
  const [email, setEmail] = useState("");
  const [sent, setSent] = useState(false);
  const [errors, setErrors] = useState([]);
  const [busy, setBusy] = useState(false);

  async function onSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setErrors([]);
    try {
      const res = await requestPasswordReset(email.trim());
      if (res.status === 200) setSent(true);
      else if (res.status === 429)
        setErrors(["Too many requests. Please wait a moment and try again."]);
      else setErrors(["That does not look like a valid email address."]);
    } catch {
      setErrors(["Could not reach the server. Try again."]);
    }
    setBusy(false);
  }

  if (sent) {
    return (
      <>
        <h1>Check your email</h1>
        <p>
          If an account exists for <strong>{email}</strong>, we sent a link to
          reset the password.
        </p>
        {import.meta.env.DEV && (
          <p className="hint">
            Development: the email is printed in the Django terminal.
          </p>
        )}
        <p className="auth-links">
          <Link to="/account/login">Back to log in</Link>
        </p>
      </>
    );
  }

  return (
    <>
      <h1>Reset your password</h1>
      <p className="muted">Enter your email and we will send you a reset link.</p>

      <form onSubmit={onSubmit} noValidate>
        <ErrorList messages={errors} />
        <Field
          id="email"
          label="Email"
          type="email"
          autoComplete="email"
          value={email}
          onChange={(e) => setEmail(e.target.value)}
          required
        />
        <button className="btn" type="submit" disabled={busy || !email}>
          {busy ? "Sending..." : "Send reset link"}
        </button>
      </form>

      <p className="auth-links">
        <Link to="/account/login">Back to log in</Link>
      </p>
    </>
  );
}