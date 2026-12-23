import { useEffect, useState } from "react";
import { Link, useLocation } from "react-router-dom";

import { resendVerification } from "../../api/auth";
import { StatusIcon } from "../../components/AuthBrand";

const COOLDOWN_SECONDS = 30;

export default function CheckEmailPage() {
  const location = useLocation();
  const email = location.state?.email;
  const [message, setMessage] = useState(null);
  const [busy, setBusy] = useState(false);
  const [wait, setWait] = useState(0);

  // Count the pause down so people do not keep clicking "Resend".
  useEffect(() => {
    if (wait <= 0) return undefined;
    const timer = setTimeout(() => setWait((n) => n - 1), 1000);
    return () => clearTimeout(timer);
  }, [wait]);

  async function onResend() {
    setBusy(true);
    setMessage(null);
    try {
      const res = await resendVerification();
      if (res.status === 200) {
        setMessage({ type: "success", text: "We sent the link again. It can take a minute to arrive." });
        setWait(COOLDOWN_SECONDS);
      } else if (res.status === 429) {
        setMessage({
          type: "error",
          text: "Please wait a few minutes before asking for another email.",
        });
        setWait(COOLDOWN_SECONDS);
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
    <div className="auth-centered">
      <StatusIcon name="mail" />
      <div className="auth-header">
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
      </div>
      <p className="auth-fineprint">
        Cannot see it? Check your spam folder. If you already have an account with this address, we
        emailed you about that instead.
      </p>

      {message && (
        <p className={`notice ${message.type === "success" ? "success" : "error"}`} role="status">
          {message.text}
        </p>
      )}

      <button className="btn-outline" type="button" onClick={onResend} disabled={busy || wait > 0}>
        {busy ? "Sending..." : wait > 0 ? `Resend the link (${wait}s)` : "Resend the link"}
      </button>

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
