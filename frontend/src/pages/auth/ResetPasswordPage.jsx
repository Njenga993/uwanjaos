import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";

import { peekResetKey, resetPassword } from "../../api/auth";
import { ErrorList } from "../../components/Alerts";
import { StatusIcon } from "../../components/AuthBrand";
import Field from "../../components/Field";

export default function ResetPasswordPage() {
  const { key } = useParams();
  // "checking" | "ready" | "invalid" | "done"
  const [phase, setPhase] = useState("checking");
  const [password, setPassword] = useState("");
  const [confirm, setConfirm] = useState("");
  const [errors, setErrors] = useState({ fields: {}, form: [] });
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    let ignore = false;
    peekResetKey(key)
      .then((res) => !ignore && setPhase(res.status === 200 ? "ready" : "invalid"))
      .catch(() => !ignore && setPhase("invalid"));
    return () => {
      ignore = true;
    };
  }, [key]);

  const mismatch = confirm.length > 0 && confirm !== password;

  async function onSubmit(event) {
    event.preventDefault();
    if (password !== confirm) return;

    setBusy(true);
    setErrors({ fields: {}, form: [] });
    try {
      const res = await resetPassword(key, password);
      if (res.status === 400) {
        const form = [];
        const fields = {};
        for (const e of res.data?.errors ?? []) {
          if (e.param === "password") fields.password = e.message;
          else form.push(e.message);
        }
        setErrors({ fields, form });
      } else if (res.status < 400 || res.status === 401) {
        setPhase("done"); // 401 here just means "not logged in", which is expected
      } else {
        setErrors({ fields: {}, form: ["Something went wrong. Please try again."] });
      }
    } catch {
      setErrors({ fields: {}, form: ["Could not reach the server. Try again."] });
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

  if (phase === "invalid") {
    return (
      <div className="auth-centered">
        <StatusIcon name="warning" tone="warning" />
        <div className="auth-header">
          <h1>This link is no longer valid</h1>
          <p>It may have expired or already been used.</p>
        </div>
        <Link className="btn-primary auth-btn-link" to="/account/password/reset">
          Request a new link
        </Link>
      </div>
    );
  }

  if (phase === "done") {
    return (
      <div className="auth-centered">
        <StatusIcon name="success" tone="success" />
        <div className="auth-header">
          <h1>Password changed</h1>
          <p>You can now log in with your new password.</p>
        </div>
        <Link className="btn-primary auth-btn-link" to="/account/login">
          Log in
        </Link>
      </div>
    );
  }

  return (
    <>
      <div className="auth-header">
        <h1>Choose a new password</h1>
        <p>Pick something you do not use anywhere else.</p>
      </div>
      <form onSubmit={onSubmit} noValidate className="auth-form">
        <ErrorList messages={errors.form} />
        <Field
          id="password"
          label="New password"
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
          label="Confirm new password"
          type="password"
          autoComplete="new-password"
          value={confirm}
          onChange={(e) => setConfirm(e.target.value)}
          error={mismatch ? "Passwords do not match." : undefined}
          required
        />
        <button className="btn-primary" type="submit" disabled={busy || !password || password !== confirm}>
          {busy ? "Saving..." : "Change password"}
        </button>
      </form>
    </>
  );
}
