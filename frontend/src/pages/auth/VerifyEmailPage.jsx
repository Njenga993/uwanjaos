import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { peekEmailKey, verifyEmail } from "../../api/auth";
import { useAuth } from "../../auth/useAuth";
import { StatusIcon } from "../../components/AuthBrand";

export default function VerifyEmailPage() {
  // React Router already decodes the key from the URL.
  const { key } = useParams();
  const { status: authStatus, refresh } = useAuth();
  const signedIn = authStatus === "authenticated";
  // "checking" | "ready" | "invalid" | "done" | "error"
  const [phase, setPhase] = useState("checking");
  const [email, setEmail] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let ignore = false;
    peekEmailKey(key)
      .then((res) => {
        if (ignore) return;
        if (res.status === 200) {
          setEmail(res.data?.data?.email ?? "");
          setPhase("ready");
        } else {
          setPhase("invalid");
        }
      })
      .catch(() => !ignore && setPhase("error"));
    return () => {
      ignore = true;
    };
  }, [key]);

  // A separate button (instead of confirming on page load) stops email
  // scanners that pre-open links from using up the link.
  async function onConfirm() {
    setBusy(true);
    try {
      const res = await verifyEmail(key);
      if (res.status !== 400) await refresh(); // a signed-in person's login email may have just changed
      setPhase(res.status === 400 ? "invalid" : "done");
    } catch {
      setPhase("error");
    }
    setBusy(false);
  }

  if (phase === "checking") {
    return (
      <div className="auth-centered">
        <p className="auth-loading" role="status">Checking your link...</p>
      </div>
    );
  }

  if (phase === "ready") {
    return (
      <div className="auth-centered">
        <StatusIcon name="mail" />
        <div className="auth-header">
          <h1>Confirm your email</h1>
          <p>
            Confirm that <strong>{email}</strong> is your email address.
          </p>
        </div>
        <button className="btn-primary" type="button" onClick={onConfirm} disabled={busy}>
          {busy ? "Confirming..." : "Confirm email"}
        </button>
      </div>
    );
  }

  if (phase === "done") {
    return (
      <div className="auth-centered">
        <StatusIcon name="success" tone="success" />
        <div className="auth-header">
          <h1>Email confirmed</h1>
          <p>{signedIn ? "Your address is verified. It is now your login email." : "Your address is verified. You can log in now."}</p>
        </div>
        <Link className="btn-primary auth-btn-link" to={signedIn ? "/portal/profile" : "/account/login"}>
          {signedIn ? "Back to your profile" : "Log in"}
        </Link>
      </div>
    );
  }

  if (phase === "error") {
    return (
      <div className="auth-centered">
        <StatusIcon name="warning" tone="warning" />
        <div className="auth-header">
          <h1>Something went wrong</h1>
          <p>Could not reach the server. Try again in a moment.</p>
        </div>
        <button className="btn-outline" type="button" onClick={() => window.location.reload()}>
          Try again
        </button>
      </div>
    );
  }

  return (
    <div className="auth-centered">
      <StatusIcon name="warning" tone="warning" />
      <div className="auth-header">
        <h1>This link is no longer valid</h1>
        <p>
          It may have expired or already been used. Log in with your email and we will offer a new
          one.
        </p>
      </div>
      <Link className="btn-primary auth-btn-link" to="/account/login">
        Go to log in
      </Link>
    </div>
  );
}
