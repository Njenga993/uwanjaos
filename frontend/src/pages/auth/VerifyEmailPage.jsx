import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { peekEmailKey, verifyEmail } from "../../api/auth";

export default function VerifyEmailPage() {
  // React Router already decodes the key from the URL.
  const { key } = useParams();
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
      setPhase(res.status === 400 ? "invalid" : "done");
    } catch {
      setPhase("error");
    }
    setBusy(false);
  }

  if (phase === "checking") return <p className="muted">Checking your link...</p>;

  if (phase === "ready") {
    return (
      <>
        <h1>Confirm your email</h1>
        <p>
          Confirm that <strong>{email}</strong> is your email address.
        </p>
        <button className="btn" onClick={onConfirm} disabled={busy}>
          {busy ? "Confirming..." : "Confirm email"}
        </button>
      </>
    );
  }

  if (phase === "done") {
    return (
      <>
        <h1>Email confirmed</h1>
        <p>Your address is verified. You can log in now.</p>
        <Link className="btn" to="/account/login">
          Log in
        </Link>
      </>
    );
  }

  if (phase === "error") {
    return (
      <>
        <h1>Something went wrong</h1>
        <p className="notice error">Could not reach the server. Try again in a moment.</p>
      </>
    );
  }

  return (
    <>
      <h1>This link is no longer valid</h1>
      <p>
        It may have expired or already been used. Log in with your email and we
        will offer a new one.
      </p>
      <Link className="btn" to="/account/login">
        Go to log in
      </Link>
    </>
  );
}