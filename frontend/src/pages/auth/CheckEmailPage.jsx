import { useState } from "react";
import { Link, useLocation } from "react-router-dom";

import { resendVerification } from "../../api/auth";

export default function CheckEmailPage() {
  const location = useLocation();
  const email = location.state?.email;
  const [message, setMessage] = useState(null);
  const [busy, setBusy] = useState(false);

  async function onResend() {
    setBusy(true);
    setMessage(null);
    try {
      const res = await resendVerification();
      if (res.status === 200) {
        setMessage({ type: "success", text: "We sent the link again." });
      } else if (res.status === 429) {
        setMessage({
          type: "error",
          text: "Please wait a few minutes before asking for another email.",
        });
      } else {
        setMessage({
          type: "error",
          text: "We cannot resend from here. Try logging in with your email and we will offer a new link.",
        });
      }
    } catch {
      setMessage({ type: "error", text: "Could not reach the server." });
    }
    setBusy(false);
  }

  return (
    <>
      <h1>Check your email</h1>
      <p>
        {email ? (
          <>
            We sent a verification link to <strong>{email}</strong>.
          </>
        ) : (
          "We sent you a verification link."
        )}{" "}
        Open it to confirm your address, then log in.
      </p>
      <p className="muted">
        If you already have an account with this address, we emailed you about
        that instead.
      </p>

      {message && (
        <p className={`notice ${message.type === "success" ? "success" : "error"}`} role="status">
          {message.text}
        </p>
      )}

      <button className="btn secondary" onClick={onResend} disabled={busy}>
        {busy ? "Sending..." : "Resend the link"}
      </button>

      {import.meta.env.DEV && (
        <p className="hint">
          Development: the email is printed in the Django terminal. Copy the
          link from there.
        </p>
      )}

      <p className="auth-links">
        <Link to="/account/login">Back to log in</Link>
      </p>
    </>
  );
}