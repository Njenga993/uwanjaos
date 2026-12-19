import { useState } from "react";

import { sendContact } from "../../api/content";
import { ErrorList } from "../../components/Alerts";
import Field from "../../components/Field";
import { errorMessages, NETWORK_MESSAGE } from "../../utils/errors";

const TOPICS = [
  ["general", "General question"],
  ["club", "Help for a club"],
  ["organiser", "Running a competition"],
  ["problem", "Report a problem"],
  ["partner", "Partnership or media"],
];

const MAX = 2000;

export default function ContactPage() {
  const [form, setForm] = useState({ name: "", email: "", topic: "general", message: "", website: "" });
  const [errors, setErrors] = useState([]);
  const [busy, setBusy] = useState(false);
  const [sent, setSent] = useState(false);

  const set = (key) => (e) => setForm((f) => ({ ...f, [key]: e.target.value }));
  const ready = form.name.trim() && form.email.trim() && form.message.trim().length >= 10;

  async function onSubmit(event) {
    event.preventDefault();
    setBusy(true);
    setErrors([]);
    try {
      const res = await sendContact({ ...form, name: form.name.trim(), email: form.email.trim() });
      if (res.status === 201) setSent(true);
      else if (res.status === 429) setErrors(["You have sent several messages recently. Please try again later."]);
      else setErrors(errorMessages(res));
    } catch {
      setErrors([NETWORK_MESSAGE]);
    }
    setBusy(false);
  }

  if (sent) {
    return (
      <section className="contact-page">
        <h1>Thank you</h1>
        <p className="notice success" role="status">
          Your message has been sent. We will reply to {form.email} as soon as we can.
        </p>
      </section>
    );
  }

  return (
    <section className="contact-page">
      <header className="comp-head">
        <p className="eyebrow">UwanjaOS</p>
        <h1>Contact us</h1>
        <p className="muted">
          Questions about registering a club, running a competition, or something not working? Write to us.
        </p>
      </header>

      <form className="panel contact-form" onSubmit={onSubmit} noValidate>
        <ErrorList messages={errors} />
        <Field id="ct-name" label="Your name" autoComplete="name" maxLength={80} value={form.name} onChange={set("name")} required />
        <Field id="ct-email" label="Email" type="email" autoComplete="email" value={form.email} onChange={set("email")} required />

        <div className="field">
          <label htmlFor="ct-topic">What is it about?</label>
          <select id="ct-topic" value={form.topic} onChange={set("topic")}>
            {TOPICS.map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </div>

        <div className="field">
          <label htmlFor="ct-message">Message</label>
          <textarea id="ct-message" rows={6} maxLength={MAX} value={form.message} onChange={set("message")} required />
          <p className="hint">
            {form.message.length}/{MAX}
          </p>
        </div>

        {/* Honeypot: hidden from people, filled in by bots. */}
        <div className="hp-field" aria-hidden="true">
          <label htmlFor="ct-website">Website</label>
          <input id="ct-website" tabIndex={-1} autoComplete="off" value={form.website} onChange={set("website")} />
        </div>

        <button className="btn" type="submit" disabled={busy || !ready}>
          {busy ? "Sending..." : "Send message"}
        </button>
      </form>
    </section>
  );
}
