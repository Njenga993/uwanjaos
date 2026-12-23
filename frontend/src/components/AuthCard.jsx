import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router-dom";

import { useAuth } from "../auth/useAuth";
import { ErrorList } from "./Alerts";
import { BrandLockup } from "./AuthBrand";
import Field from "./Field";
import ThemeToggle from "./ThemeToggle";

import "../auth.css";

// Login and sign-up live on ONE card. The photo panel slides from one side to
// the other when you switch, as the forms cross-fade. Both routes
// (/account/login and /account/signup) render this same component, so the
// browser address bar and the Back button still work.

export default function AuthCard() {
  const { status, login, signup } = useAuth();
  const location = useLocation();
  const navigate = useNavigate();

  const mode = location.pathname.endsWith("/signup") ? "register" : "login";

  // Sign in
  const [lEmail, setLEmail] = useState("");
  const [lPassword, setLPassword] = useState("");
  const [lErrors, setLErrors] = useState([]);
  const [unverified, setUnverified] = useState(false);
  const [lBusy, setLBusy] = useState(false);

  // Sign up
  const [sEmail, setSEmail] = useState("");
  const [sPassword, setSPassword] = useState("");
  const [sConfirm, setSConfirm] = useState("");
  const [agreed, setAgreed] = useState(false);
  const [sErrors, setSErrors] = useState({ fields: {}, form: [] });
  const [sBusy, setSBusy] = useState(false);

  const destination = location.state?.from?.pathname ?? "/portal";
  if (status === "authenticated") return <Navigate to={destination} replace />;

  const mismatch = sConfirm.length > 0 && sConfirm !== sPassword;

  function switchMode() {
    navigate(mode === "login" ? "/account/signup" : "/account/login", {
      replace: true,
      state: location.state,
    });
  }

  async function onLogin(event) {
    event.preventDefault();
    setLBusy(true);
    setLErrors([]);
    setUnverified(false);
    const result = await login(lEmail.trim(), lPassword);
    setLBusy(false);
    if (result.ok) return;
    if (result.needsVerification) setUnverified(true);
    else setLErrors(result.all);
  }

  async function onSignup(event) {
    event.preventDefault();
    if (sPassword !== sConfirm) return;
    setSBusy(true);
    setSErrors({ fields: {}, form: [] });
    const result = await signup(sEmail.trim(), sPassword);
    setSBusy(false);
    if (result.ok && result.needsVerification) {
      navigate("/account/check-email", { state: { email: sEmail.trim() } });
    } else if (!result.ok) {
      setSErrors({ fields: result.fields ?? {}, form: result.form ?? [] });
    }
  }

  return (
    <div className="auth-container">
      <ThemeToggle className="floating" />
      <div className={`auth-box ${mode}`}>
        {/* The sliding photo panel */}
        <div className="auth-slider" aria-hidden={false}>
          <div className="auth-slider-bg" />
          <div className="auth-hero hero-login">
            <BrandLockup light />
            <h2>New here?</h2>
            <p>Create an account to register your club, enter competitions and manage players.</p>
            <button type="button" className="auth-switch" onClick={switchMode} tabIndex={mode === "login" ? 0 : -1}>
              Sign up
            </button>
          </div>
          <div className="auth-hero hero-register">
            <BrandLockup light />
            <h2>Already registered?</h2>
            <p>Log in to follow your fixtures, squads and entry fees.</p>
            <button type="button" className="auth-switch" onClick={switchMode} tabIndex={mode === "register" ? 0 : -1}>
              Log in
            </button>
          </div>
        </div>

        {/* Log in form */}
        <section className="auth-form-panel panel-login" aria-hidden={mode !== "login"}>
          <div className="auth-mobile-brand">
            <BrandLockup />
          </div>
          <div className="auth-header">
            <h1>Welcome back</h1>
            <p>Log in to your UwanjaOS account.</p>
          </div>
          <form onSubmit={onLogin} noValidate className="auth-form">
            <ErrorList messages={lErrors} />
            {unverified && (
              <div className="notice-info" role="status">
                <p>You need to verify your email address before you can log in.</p>
                <Link to="/account/check-email" state={{ email: lEmail.trim() }}>
                  Resend the verification link
                </Link>
              </div>
            )}
            <Field
              id="login-email"
              label="Email"
              type="email"
              autoComplete="email"
              value={lEmail}
              onChange={(e) => setLEmail(e.target.value)}
              required
            />
            <Field
              id="login-password"
              label="Password"
              type="password"
              autoComplete="current-password"
              value={lPassword}
              onChange={(e) => setLPassword(e.target.value)}
              required
            />
            <button className="btn-primary" type="submit" disabled={lBusy || !lEmail || !lPassword}>
              {lBusy ? "Logging in..." : "Log in"}
            </button>
          </form>
          <div className="auth-links">
            <Link to="/account/password/reset">Forgot your password?</Link>
            <span className="auth-links-mobile">
              New here?{" "}
              <button type="button" className="auth-inline-link" onClick={switchMode}>
                Create an account
              </button>
            </span>
          </div>
        </section>

        {/* Sign up form */}
        <section className="auth-form-panel panel-register" aria-hidden={mode !== "register"}>
          <div className="auth-mobile-brand">
            <BrandLockup />
          </div>
          <div className="auth-header">
            <h1>Create your account</h1>
            <p>Start managing your team today.</p>
          </div>
          <form onSubmit={onSignup} noValidate className="auth-form">
            <ErrorList messages={sErrors.form} />
            <Field
              id="signup-email"
              label="Email"
              type="email"
              autoComplete="email"
              value={sEmail}
              onChange={(e) => setSEmail(e.target.value)}
              error={sErrors.fields.email}
              required
            />
            <Field
              id="signup-password"
              label="Password"
              type="password"
              autoComplete="new-password"
              value={sPassword}
              onChange={(e) => setSPassword(e.target.value)}
              hint="At least 10 characters. Avoid common passwords."
              error={sErrors.fields.password}
              required
            />
            <Field
              id="signup-confirm"
              label="Confirm password"
              type="password"
              autoComplete="new-password"
              value={sConfirm}
              onChange={(e) => setSConfirm(e.target.value)}
              error={mismatch ? "Passwords do not match." : undefined}
              required
            />
            <label className="auth-consent">
              <input type="checkbox" checked={agreed} onChange={(e) => setAgreed(e.target.checked)} />
              <span>
                I agree to the{" "}
                <Link to="/terms" target="_blank" rel="noopener">
                  Terms of use
                </Link>{" "}
                and have read the{" "}
                <Link to="/privacy" target="_blank" rel="noopener">
                  Privacy notice
                </Link>
                .
              </span>
            </label>
            <button
              className="btn-primary"
              type="submit"
              disabled={sBusy || !sEmail || !sPassword || sPassword !== sConfirm || !agreed}
            >
              {sBusy ? "Creating account..." : "Create account"}
            </button>
          </form>
          <div className="auth-links">
            <span className="auth-links-mobile">
              Already registered?{" "}
              <button type="button" className="auth-inline-link" onClick={switchMode}>
                Log in
              </button>
            </span>
          </div>
        </section>
      </div>
    </div>
  );
}
