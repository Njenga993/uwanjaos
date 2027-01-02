import { useCallback, useEffect, useRef, useState } from "react";

import {
  addEmail,
  deletePhoto,
  listEmails,
  reauthenticate,
  removeEmail,
  resendEmailConfirmation,
  updateProfile,
  uploadPhoto,
} from "../../api/profile";
import { NETWORK_ERROR, readErrors } from "../../api/auth";
import { useAuth } from "../../auth/useAuth";
import { ErrorList } from "../../components/Alerts";
import Avatar from "../../components/Avatar";
import Field from "../../components/Field";
import PageHeader from "../../components/PageHeader";
import { errorMessages, NETWORK_MESSAGE } from "../../utils/errors";

function Status({ message }) {
  if (!message) return null;
  return (
    <p className={message.ok ? "notice success" : "field-error"} role={message.ok ? "status" : "alert"}>
      {message.text}
    </p>
  );
}

function PhotoSection({ user, refresh }) {
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState(null);
  const input = useRef(null);

  async function change(action, okText) {
    setBusy(true);
    setMessage(null);
    try {
      const res = await action();
      if (res.status >= 200 && res.status < 300) {
        await refresh();
        setMessage({ ok: true, text: okText });
      } else {
        setMessage({ ok: false, text: errorMessages(res).join(" ") });
      }
    } catch {
      setMessage({ ok: false, text: NETWORK_MESSAGE });
    }
    setBusy(false);
    if (input.current) input.current.value = "";
  }

  return (
    <section className="panel">
      <h2>Photo</h2>
      <div className="profile-photo">
        <Avatar user={user} size={84} />
        <div className="profile-photo-actions">
          <input
            ref={input}
            id="profile-photo"
            type="file"
            accept="image/png,image/jpeg,image/webp"
            disabled={busy}
            aria-label="Choose a photo"
            onChange={(e) => {
              const file = e.target.files?.[0];
              if (file) change(() => uploadPhoto(file), "Photo saved.");
            }}
          />
          <p className="hint">PNG, JPEG or WebP, at least 64 x 64 pixels. We crop it to a square.</p>
          {user.photo && (
            <button
              type="button"
              className="btn small secondary"
              disabled={busy}
              onClick={() => change(() => deletePhoto(), "Photo removed.")}
            >
              Remove photo
            </button>
          )}
        </div>
      </div>
      <Status message={message} />
    </section>
  );
}

function NameSection({ user, refresh }) {
  const [first, setFirst] = useState(user.first_name ?? "");
  const [last, setLast] = useState(user.last_name ?? "");
  const [busy, setBusy] = useState(false);
  const [message, setMessage] = useState(null);

  async function onSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setMessage(null);
    try {
      const res = await updateProfile({ first_name: first, last_name: last });
      if (res.status === 200) {
        await refresh();
        setMessage({ ok: true, text: "Name saved." });
      } else {
        setMessage({ ok: false, text: errorMessages(res).join(" ") });
      }
    } catch {
      setMessage({ ok: false, text: NETWORK_MESSAGE });
    }
    setBusy(false);
  }

  return (
    <form className="panel" onSubmit={onSubmit}>
      <h2>Your name</h2>
      <div className="profile-row">
        <Field id="pf-first" label="First name" value={first} maxLength={150} autoComplete="given-name" onChange={(e) => setFirst(e.target.value)} />
        <Field id="pf-last" label="Last name" value={last} maxLength={150} autoComplete="family-name" onChange={(e) => setLast(e.target.value)} />
      </div>
      <button className="btn" type="submit" disabled={busy}>
        {busy ? "Saving..." : "Save name"}
      </button>
      <Status message={message} />
    </form>
  );
}

function EmailSection({ user }) {
  const [addresses, setAddresses] = useState(null); // null while loading
  const [loadFailed, setLoadFailed] = useState(false);
  const [newEmail, setNewEmail] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [errors, setErrors] = useState({ fields: {}, form: [] });
  const [message, setMessage] = useState(null);

  const apply = useCallback((res) => {
    if (res.status === 200) {
      setAddresses(res.data?.data ?? []);
      setLoadFailed(false);
    } else {
      setLoadFailed(true);
    }
  }, []);

  useEffect(() => {
    let ignore = false;
    listEmails()
      .then((res) => !ignore && apply(res))
      .catch(() => !ignore && setLoadFailed(true));
    return () => {
      ignore = true;
    };
  }, [apply]);

  const pending = (addresses ?? []).find((a) => !a.verified && !a.primary);

  async function onSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setErrors({ fields: {}, form: [] });
    setMessage(null);
    try {
      const proof = await reauthenticate(password);
      if (proof.status !== 200) {
        const { fields, form } = readErrors(proof);
        setErrors({ fields: { password: fields.password }, form });
        setBusy(false);
        return;
      }
      const res = await addEmail(newEmail.trim());
      if (res.status === 200) {
        apply(res);
        setMessage({ ok: true, text: `We sent a confirmation link to ${newEmail.trim()}. Your login email changes when you use it.` });
        setNewEmail("");
        setPassword("");
      } else {
        const { fields, form } = readErrors(res);
        setErrors({ fields, form });
      }
    } catch {
      setErrors({ fields: {}, form: NETWORK_ERROR.form });
    }
    setBusy(false);
  }

  async function onResend() {
    setMessage(null);
    try {
      const res = await resendEmailConfirmation(pending.email);
      setMessage(
        res.status === 200 || res.status === 400
          ? { ok: true, text: `We sent a new link to ${pending.email}.` }
          : { ok: false, text: "Could not send the link. Try again in a moment." }
      );
    } catch {
      setMessage({ ok: false, text: NETWORK_MESSAGE });
    }
  }

  async function onCancel() {
    setMessage(null);
    try {
      const proof = await reauthenticate(password);
      if (proof.status !== 200) {
        setMessage({ ok: false, text: "Enter your current password below, then cancel the change." });
        return;
      }
      const res = await removeEmail(pending.email);
      if (res.status === 200) {
        apply(res);
        setMessage({ ok: true, text: "Email change cancelled." });
      } else {
        setMessage({ ok: false, text: readErrors(res).all.join(" ") });
      }
    } catch {
      setMessage({ ok: false, text: NETWORK_MESSAGE });
    }
  }

  return (
    <section className="panel">
      <h2>Email address</h2>
      <p className="profile-email">
        <strong>{user.email}</strong>
        <span className="profile-tag">Your login</span>
      </p>

      {loadFailed && <p className="field-error" role="alert">Could not load your email settings. Refresh the page to try again.</p>}

      {pending && (
        <div className="notice info" role="status">
          <p>
            We sent a confirmation link to <strong>{pending.email}</strong>. Until you use it, you
            still log in with {user.email}.
          </p>
          <div className="profile-actions">
            <button type="button" className="btn small secondary" onClick={onResend}>
              Send the link again
            </button>
            <button type="button" className="btn small secondary" onClick={onCancel}>
              Cancel this change
            </button>
          </div>
        </div>
      )}

      <form onSubmit={onSubmit}>
        <ErrorList messages={errors.form} />
        <Field
          id="pf-email"
          label="New email address"
          type="email"
          autoComplete="email"
          required
          value={newEmail}
          error={errors.fields.email}
          onChange={(e) => setNewEmail(e.target.value)}
        />
        <Field
          id="pf-password"
          label="Current password"
          type="password"
          autoComplete="current-password"
          required
          value={password}
          error={errors.fields.password}
          hint="We ask for your password to be sure it is you."
          onChange={(e) => setPassword(e.target.value)}
        />
        <button className="btn" type="submit" disabled={busy || !newEmail.trim() || !password}>
          {busy ? "Sending..." : "Change email"}
        </button>
      </form>
      <Status message={message} />
    </section>
  );
}

export default function ProfilePage() {
  const { user, refresh } = useAuth();

  return (
    <div className="profile-page">
      <PageHeader eyebrow="Account" title="Your profile" />
      <PhotoSection user={user} refresh={refresh} />
      <NameSection user={user} refresh={refresh} />
      <EmailSection user={user} />
    </div>
  );
}
