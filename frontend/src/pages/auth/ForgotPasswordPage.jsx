import { useState } from "react";
import { Link } from "react-router-dom";

import { requestPasswordReset } from "../../api/auth";
import { ErrorList } from "../../components/Alerts";
import { StatusIcon } from "../../components/AuthBrand";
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
      <div className="auth-centered">
        <StatusIcon name="mail" />
        <div className="auth-header">
          <h1>Check your email</h1>
          <p>
            If an account exists for <strong>{email.trim()}</strong>, we sent a link to reset the
            password.
          </p>
        </div>
        <p className="auth-fineprint">
          Cannot see it? Check your spam folder. The link works for a limited time.
        </p>
        {import.meta.env.DEV && (
          <p className="auth-fineprint">
            Development: the email is printed in the Django terminal unless SMTP is set up in
            backend/.env.
          </p>
        )}
        <div className="auth-links">
          <Link to="/account/login">Back to log in</Link>
        </div>
      </div>
    );
  }

  return (
    <>
      <div className="auth-header">
        <h1>Reset your password</h1>
        <p>Enter your email and we will send you a link to choose a new one.</p>
      </div>

      <form onSubmit={onSubmit} noValidate className="auth-form">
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
        <button className="btn-primary" type="submit" disabled={busy || !email}>
          {busy ? "Sending..." : "Send reset link"}
        </button>
      </form>

      <div className="auth-links">
        <Link to="/account/login">Back to log in</Link>
      </div>
    </>
  );
}
