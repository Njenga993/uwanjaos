import { useEffect, useMemo, useRef, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";

import { abandonmentText } from "../../components/OfficialsLine";
import { format, halfTime, kickOff, loadClock, minuteOf, nudge, saveClock, secondHalf } from "../../matchday/clock";
import { useMatchDay } from "../../matchday/useMatchDay";
import "../../matchday.css";

const KIND_LABEL = { goal: "Goal", own_goal: "Own goal", yellow: "Yellow card", red: "Red card", sub: "Substitution" };

function shortName(member) {
  return member ? member.name : "";
}

function useNow(running) {
  const [now, setNow] = useState(() => Date.now());
  useEffect(() => {
    if (!running) return undefined;
    const t = setInterval(() => setNow(Date.now()), 1000);
    return () => clearInterval(t);
  }, [running]);
  return now;
}

export default function MatchDayPage() {
  const { fixtureId } = useParams();
  const navigate = useNavigate();
  const md = useMatchDay(fixtureId);
  const { data, view } = md;

  const [clock, setClock] = useState(() => loadClock(fixtureId));
  const now = useNow(clock.phase === "running");
  const update = (next) => {
    setClock(next);
    saveClock(fixtureId, next);
  };

  const [sheet, setSheet] = useState(null); // { kind, side, step, member, minute }
  const [toast, setToast] = useState(null); // { text, row }
  const [ending, setEnding] = useState(false);
  const [pens, setPens] = useState({ home: "", away: "" });
  const toastTimer = useRef(null);

  const squads = data?.squads;
  const sorted = useMemo(() => {
    const order = (list = []) =>
      [...list].sort((a, b) => (a.shirt_number ?? 999) - (b.shirt_number ?? 999) || a.name.localeCompare(b.name));
    return { home: order(squads?.home), away: order(squads?.away) };
  }, [squads]);

  if (md.loading) return <p className="muted center-pad">Loading the match...</p>;
  if (!data) {
    return (
      <div className="container center-pad">
        <p className="notice error">{md.loadError || "Could not load this match."}</p>
        <button className="btn" onClick={md.syncNow}>Try again</button>{" "}
        <button className="btn secondary" onClick={() => navigate(-1)}>Back</button>
      </div>
    );
  }

  const fixture = data.fixture;
  const isCup = Boolean(fixture.stage);
  const level = view.score.home === view.score.away;
  const abandoned = data.abandonment?.open;
  const canRecord = data.can_edit && !abandoned;
  const open = canRecord && !view.played;
  const minute = minuteOf(clock, now);

  function openSheet(kind, side) {
    setSheet({ kind, side, step: "player", member: null, minute });
  }

  function save(extra) {
    const s = { ...sheet, ...extra };
    const body = { kind: s.kind, member: s.member.id, minute: s.minute };
    if (s.related) body.related = s.related.id;
    const text = `${KIND_LABEL[s.kind]}: ${shortName(s.member)} ${s.minute}'`;
    const clientId = md.addEvent({ ...body, label: text });
    setSheet(null);
    clearTimeout(toastTimer.current);
    setToast({ text, clientId });
    toastTimer.current = setTimeout(() => setToast(null), 7000);
  }

  function pick(member) {
    if (sheet.step === "player") {
      if (sheet.kind === "goal") return setSheet({ ...sheet, member, step: "assist" });
      if (sheet.kind === "sub") return setSheet({ ...sheet, member, step: "on" });
      return save({ member });
    }
    if (sheet.step === "assist") return save({ related: member });
    return save({ related: member }); // substitution: the player coming on
  }

  function undoToast() {
    const row = view.events.find((e) => e.client_id === toast.clientId);
    if (row) md.removeEvent(row);
    clearTimeout(toastTimer.current);
    setToast(null);
  }

  function confirmRemove(row) {
    const who = row.member?.name || "this event";
    if (window.confirm(`Remove ${KIND_LABEL[row.kind].toLowerCase()} (${who}, ${row.minute}')?`)) md.removeEvent(row);
  }

  function endMatch() {
    if (isCup && level) {
      if (pens.home === "" || pens.away === "" || Number(pens.home) === Number(pens.away)) return;
      md.finish({ home: Number(pens.home), away: Number(pens.away) });
    } else {
      md.finish(null);
    }
    setEnding(false);
  }

  const sheetSquad = sheet
    ? sorted[sheet.step === "on" || sheet.step === "assist" ? sheet.side : sheet.side].filter(
        (m) => !sheet.member || m.id !== sheet.member.id
      )
    : [];
  const sheetTitle = sheet
    ? {
        player: `${KIND_LABEL[sheet.kind]}: who?`,
        assist: "Assisted by? (optional)",
        on: "Who comes on?",
      }[sheet.step]
    : "";
  const sideName = (side) => (side === "home" ? fixture.home_team : fixture.away_team);

  return (
    <div className="md">
      <div className="md-top">
        <Link to="#" className="md-back" onClick={(e) => { e.preventDefault(); navigate(-1); }}>&larr; Fixtures</Link>
        <span className={`md-status ${md.online ? "on" : "off"}`} role="status">
          <i aria-hidden="true" />
          {md.syncing ? "Syncing..." : md.online ? (md.waiting ? `${md.waiting} waiting to sync` : "Online") : md.waiting ? `Offline: ${md.waiting} saved on this phone` : "Offline"}
        </span>
      </div>

      <section className="md-board" aria-label="Score">
        <div className="md-team"><span>{fixture.home_team}</span></div>
        <div className="md-score" aria-live="polite">{view.score.home} <b>-</b> {view.score.away}</div>
        <div className="md-team"><span>{fixture.away_team}</span></div>
      </section>
      {view.played && (
        <p className="md-state">
          {view.serverPlayed ? "Full time" : "Full time, waiting to sync"}
          {isCup && fixture.home_pens != null ? ` (pens ${fixture.home_pens}-${fixture.away_pens})` : ""}
          {view.pendingFullTime && (
            <button className="btn small secondary" onClick={md.cancelFinish}>Cancel</button>
          )}
        </p>
      )}

      {md.problems.map((p) => (
        <p key={p.key} className="notice error md-problem" role="alert">
          <span><b>{p.what}</b> could not be saved: {p.message}</span>
          <button className="btn small secondary" onClick={() => md.dismissProblem(p.key)}>OK</button>
        </p>
      ))}
      {abandoned && <p className="notice info">{abandonmentText(data.abandonment)}. Events are frozen until the committee decides.</p>}
      {!data.can_edit && <p className="notice info">You can follow this match, but only its referee or the organisers can record it.</p>}

      {open && (
        <section className="md-clock" aria-label="Match clock">
          <div className="md-time">{format(clock, now)}</div>
          <div className="md-clock-btns">
            {clock.phase === "idle" && <button className="btn" onClick={() => update(kickOff())}>Kick off</button>}
            {clock.phase === "running" && clock.half === 1 && <button className="btn secondary" onClick={() => update(halfTime(clock))}>Half time</button>}
            {clock.phase === "paused" && <button className="btn" onClick={() => update(secondHalf(clock))}>Start 2nd half</button>}
            {clock.phase !== "idle" && (
              <span className="md-nudge" aria-label="Adjust the clock">
                <button className="btn small secondary" onClick={() => update(nudge(clock, -1))} aria-label="One minute back">-1</button>
                <button className="btn small secondary" onClick={() => update(nudge(clock, 1))} aria-label="One minute forward">+1</button>
              </span>
            )}
          </div>
        </section>
      )}

      {open && (
        <section className="md-actions" aria-label="Record an event">
          {["home", "away"].map((side) => (
            <div key={side} className={`md-col ${side}`}>
              <h3>{sideName(side)}</h3>
              <button className="md-btn goal" onClick={() => openSheet("goal", side)}>Goal</button>
              <button className="md-btn yellow" onClick={() => openSheet("yellow", side)}>Yellow card</button>
              <button className="md-btn red" onClick={() => openSheet("red", side)}>Red card</button>
              <button className="md-btn sub" onClick={() => openSheet("sub", side)}>Substitution</button>
              <button className="md-btn og" onClick={() => openSheet("own_goal", side)}>Own goal</button>
            </div>
          ))}
        </section>
      )}

      <section className="md-feed" aria-label="Events">
        <h3>Events</h3>
        {view.events.length === 0 ? (
          <p className="muted">Nothing yet. Tap Goal, a card or a substitution above.</p>
        ) : (
          <ul>
            {[...view.events].reverse().map((e) => (
              <li key={e.id} className={`${e.side} ${e.pending ? "pending" : ""}`}>
                <span className="md-min">{e.minute}'</span>
                <span className={`md-kind k-${e.kind}`}>{KIND_LABEL[e.kind]}</span>
                <span className="md-who">
                  {e.member?.name}
                  {e.related && (e.kind === "sub" ? ` (off), ${e.related.name} on` : `, assist ${e.related.name}`)}
                  <small> {sideName(e.side)}</small>
                </span>
                {e.pending && <em className="md-wait">not synced</em>}
                {canRecord && !(view.played && (e.kind === "goal" || e.kind === "own_goal")) && (
                  <button className="md-x" aria-label={`Remove ${KIND_LABEL[e.kind]} ${e.minute}'`} onClick={() => confirmRemove(e)}>&times;</button>
                )}
              </li>
            ))}
          </ul>
        )}
      </section>

      {open && (
        <div className="md-end">
          <button className="btn" onClick={() => setEnding(true)}>Full time: {view.score.home} - {view.score.away}</button>
        </div>
      )}

      {toast && !view.played && (
        <div className="md-toast" role="status">
          <span>{toast.text}</span>
          <button onClick={undoToast}>Undo</button>
        </div>
      )}

      {sheet && (
        <div className="md-sheet-wrap" role="dialog" aria-modal="true" aria-label={sheetTitle}>
          <div className="md-sheet">
            <div className="md-sheet-head">
              <div>
                <h3>{sheetTitle}</h3>
                <p className="muted">{sideName(sheet.side)}</p>
              </div>
              <button className="md-x" aria-label="Close" onClick={() => setSheet(null)}>&times;</button>
            </div>
            <div className="md-minute">
              <button className="btn small secondary" aria-label="Minute back" onClick={() => setSheet({ ...sheet, minute: Math.max(1, sheet.minute - 1) })}>-</button>
              <span aria-live="polite"><b>{sheet.minute}'</b> minute</span>
              <button className="btn small secondary" aria-label="Minute forward" onClick={() => setSheet({ ...sheet, minute: Math.min(130, sheet.minute + 1) })}>+</button>
            </div>
            {sheet.step === "assist" && (
              <button className="btn secondary md-skip" onClick={() => save({})}>No assist</button>
            )}
            {sheetSquad.length === 0 ? (
              <p className="hint">This team has no players listed yet. League teams need approved player cards; tournament teams need a squad list.</p>
            ) : (
              <ul className="md-players">
                {sheetSquad.map((m) => (
                  <li key={m.id}>
                    <button onClick={() => pick(m)}>
                      <b>{m.shirt_number ?? "-"}</b>
                      <span>{m.name}</span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
          </div>
        </div>
      )}

      {ending && (
        <div className="md-sheet-wrap" role="dialog" aria-modal="true" aria-label="End the match">
          <div className="md-sheet md-confirm">
            <h3>End the match at {view.score.home} - {view.score.away}?</h3>
            <p className="muted">{fixture.home_team} v {fixture.away_team}. Goals lock at full time.</p>
            {isCup && level && (
              <div className="md-pens">
                <p className="hint">Level, so a knockout match needs a shoot-out winner.</p>
                <label>{fixture.home_team}<input type="number" inputMode="numeric" min="0" max="99" value={pens.home} onChange={(e) => setPens({ ...pens, home: e.target.value })} /></label>
                <label>{fixture.away_team}<input type="number" inputMode="numeric" min="0" max="99" value={pens.away} onChange={(e) => setPens({ ...pens, away: e.target.value })} /></label>
              </div>
            )}
            <div className="md-confirm-btns">
              <button className="btn secondary" onClick={() => setEnding(false)}>Not yet</button>
              <button className="btn" onClick={endMatch}>Yes, full time</button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
