import { useEffect, useState } from "react";

import "../../matchday.css";
import { useReducedMotion } from "./hooks";

// A phone that tells the offline story on a loop: signal drops, a goal is saved on the
// phone, the signal returns, the goal is sent. Built from the real match-day styles.

const STEPS = [
  { online: true, home: 1, label: "Online", pending: false, sending: false },
  { online: false, home: 1, label: "Offline", pending: false, sending: false },
  { online: false, home: 2, label: "Offline: 1 saved on this phone", pending: true, sending: false },
  { online: true, home: 2, label: "Back online, sending", pending: true, sending: true },
  { online: true, home: 2, label: "Online, all saved", pending: false, sending: false },
];

export default function OfflinePhone() {
  const reduced = useReducedMotion();
  const [step, setStep] = useState(2);

  useEffect(() => {
    if (reduced) return undefined;
    const id = setInterval(() => setStep((s) => (s + 1) % STEPS.length), 2000);
    return () => clearInterval(id);
  }, [reduced]);

  const s = STEPS[reduced ? 2 : step];
  return (
    <div className="hm-phone" aria-hidden="true" inert>
      <div className="hm-phone-screen md">
        <div className="md-top">
          <span className="md-back">&larr; Fixtures</span>
          <span className={`md-status ${s.online ? "on" : "off"}`}><i />{s.label}</span>
        </div>
        <div className="md-board">
          <div className="md-team"><span>Gilgil Hornets</span></div>
          <div className="md-score"><span key={s.home} className="hm-bump">{s.home}</span> <b>-</b> 1</div>
          <div className="md-team"><span>Kekopey Falcons</span></div>
        </div>
        <div className="hm-signal" data-on={s.online}><i /><i /><i /><i /></div>
        <div className="md-feed">
          <ul>
            {s.home === 2 && (
              <li className={`home hm-enter ${s.pending ? "pending" : ""}`}>
                <span className="md-min">67'</span>
                <span className="md-kind">Goal</span>
                <span className="md-who">Wekesa<small> Gilgil Hornets</small></span>
                {s.pending && <em className={`md-wait ${s.sending ? "sending" : ""}`}>{s.sending ? "sending" : "not synced"}</em>}
              </li>
            )}
            <li className="away"><span className="md-min">52'</span><span className="md-kind">Goal</span><span className="md-who">Mwangi<small> Kekopey Falcons</small></span></li>
            <li className="home"><span className="md-min">31'</span><span className="md-kind">Goal</span><span className="md-who">Ochieng<small> Gilgil Hornets</small></span></li>
          </ul>
        </div>
      </div>
    </div>
  );
}
