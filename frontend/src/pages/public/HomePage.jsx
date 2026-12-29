import { Fragment, useEffect, useRef, useState } from "react";
import { Link } from "react-router-dom";

import { fetchHome } from "../../api/standings";
import Crest from "../../components/Crest";
import { useCountUp, useInView } from "../../components/home/hooks";
import OfflinePhone from "../../components/home/OfflinePhone";
import PhotoBg from "../../components/home/PhotoBg";
import RollingBall from "../../components/home/RollingBall";
import { PayScene, PlayScene, PublishScene, RegisterScene } from "../../components/home/Scenes";
import "../../home.css";

const KENYA = "Africa/Nairobi";
const dayOf = (iso) =>
  new Date(iso).toLocaleDateString("en-KE", { weekday: "short", day: "numeric", month: "short", timeZone: KENYA });
const timeOf = (iso) =>
  new Date(iso).toLocaleTimeString("en-KE", { hour: "2-digit", minute: "2-digit", hour12: false, timeZone: KENYA });

const STATE = { live: "In progress", upcoming: "Starting soon", finished: "Finished" };

const STEPS = [
  { Scene: RegisterScene, title: "Register your club and players", text: "Add players with a photo and ID. Duplicate registrations are caught for you, and every approved player gets a printable card." },
  { Scene: PayScene, title: "Pay the entry fee by M-Pesa", text: "Pay from your phone. The receipt appears the moment it clears, and your team is entered." },
  { Scene: PlayScene, title: "Referees record the match", text: "Goals, cards and substitutions save on the phone first, even with no signal. Full time takes the score from the goals." },
  { Scene: PublishScene, title: "The table updates itself", text: "Standings, top scorers and the match report appear on the public page as soon as a match is recorded." },
];

// One place to swap the photos. Put your own in frontend/public/photos/ and change these paths.
const PHOTOS = {
  hero: { src: "/auth-promo.jpg", position: "30% 50%" },
  club: { src: "/auth-promo.jpg", position: "8% 70%", zoom: 1.6 },
  organiser: { src: "/auth-promo.jpg", position: "62% 40%", zoom: 2.2 },
  referee: { src: "/auth-promo.jpg", position: "100% 30%", zoom: 1.8 },
  band: { src: "/auth-promo.jpg", position: "70% 50%" },
  close: { src: "/auth-promo.jpg", position: "20% 60%" },
};

const WAYS = [
  { key: "club", photo: PHOTOS.club, title: "Register your club", text: "Add your players, pay the entry fee by M-Pesa and print every player card.", cta: "Register your club", to: "/account/signup" },
  { key: "organiser", photo: PHOTOS.organiser, title: "Run a competition", text: "Create the league or cup, generate every fixture and publish live tables.", cta: "Start a competition", to: "/account/signup" },
  { key: "referee", photo: PHOTOS.referee, title: "Record a match", text: "Big buttons for goals and cards. It keeps working with no signal.", cta: "Sign in to record", to: "/account/login" },
];

function Plates({ home, away }) {
  const homeWon = home > away;
  const awayWon = away > home;
  return (
    <span className="hm-plates" aria-label={`${home} - ${away}`}>
      <span className={`hm-plate flip ${awayWon ? "dim" : ""}`}>{home}</span>
      <span className={`hm-plate flip ${homeWon ? "dim" : ""}`}>{away}</span>
    </span>
  );
}

function ResultRow({ f, i }) {
  return (
    <li className="hm-fix" style={{ "--i": i }}>
      <span className="hm-fix-home">{f.home}</span>
      <Plates home={f.home_goals} away={f.away_goals} />
      <span className="hm-fix-away">{f.away}</span>
    </li>
  );
}

function UpcomingRow({ f, i }) {
  return (
    <li className="hm-fix upcoming" style={{ "--i": i }}>
      <span className="hm-fix-home">{f.home}</span>
      <span className="hm-when"><b>{dayOf(f.kickoff)}</b>{timeOf(f.kickoff)}</span>
      <span className="hm-fix-away">{f.away}</span>
    </li>
  );
}

// Words slide up out of a mask, one after another.
function Rise({ text, start = 0 }) {
  return text.split(" ").map((w, i) => (
    <Fragment key={`${w}${i}`}>
      <span className="hm-w"><span style={{ "--i": i + start }}>{w}</span></span>{" "}
    </Fragment>
  ));
}

function Ticker({ items }) {
  const list = items.length ? items : [
    "Register your club and your players",
    "Pay entry fees by M-Pesa",
    "Record matches with no signal",
    "Live tables for every league",
  ];
  const track = (hidden) => (
    <ul className="hm-ticker-set" aria-hidden={hidden || undefined}>
      {list.map((t, i) => (
        <li key={`${t}${i}`}><i />{t}</li>
      ))}
    </ul>
  );
  return (
    <div className="hm-ticker" style={{ "--dur": `${Math.max(24, list.length * 6)}s` }}>
      <div className="hm-ticker-track">
        {track(false)}
        {track(true)}
      </div>
    </div>
  );
}

function Stat({ value, label, run }) {
  const n = useCountUp(value, run);
  return (
    <div className="hm-stat">
      <b>{n.toLocaleString("en-KE")}</b>
      <span>{label}</span>
    </div>
  );
}

function Steps() {
  const [active, setActive] = useState(0);
  const refs = useRef([]);

  useEffect(() => {
    if (!("IntersectionObserver" in window)) return undefined;
    const io = new IntersectionObserver((entries) => {
      entries.forEach((e) => {
        if (e.isIntersecting) setActive(Number(e.target.dataset.i));
      });
    }, { rootMargin: "-45% 0px -45% 0px" });
    refs.current.forEach((el) => el && io.observe(el));
    return () => io.disconnect();
  }, []);

  return (
    <div className="hm-steps">
      <div className="hm-steps-stage" aria-hidden="true">
        {STEPS.map(({ Scene }, i) => (
          <div key={i} className={`hm-stage-scene ${i === active ? "show" : ""}`}>
            <Scene on={i === active} />
          </div>
        ))}
        <div className="hm-stage-dots">
          {STEPS.map((_, i) => <i key={i} className={i === active ? "on" : ""} />)}
        </div>
      </div>
      <ol className="hm-steps-list">
        {STEPS.map(({ Scene, title, text }, i) => (
          <li key={title} data-i={i} ref={(el) => { refs.current[i] = el; }} className={i === active ? "active" : ""}>
            <div className="hm-step-inline" aria-hidden="true"><Scene on={i === active} /></div>
            <span className="hm-step-n">{i + 1}</span>
            <h3 className="hm-display">{title}</h3>
            <p>{text}</p>
          </li>
        ))}
      </ol>
    </div>
  );
}

function WayIn() {
  const [ref, seen] = useInView(0.15);
  return (
    <div ref={ref} className={`hm-ways ${seen ? "in" : ""}`}>
      {WAYS.map((w, i) => (
        <Link key={w.key} to={w.to} className="hm-way" style={{ "--i": i }}>
          <span className="hm-way-photo" aria-hidden="true">
            <img src={w.photo.src} alt="" style={{ objectPosition: w.photo.position, "--zoom": w.photo.zoom }} loading="lazy" />
          </span>
          <span className="hm-way-body">
            <h3 className="hm-display">{w.title}</h3>
            <span className="hm-way-text">{w.text}</span>
            <span className="hm-way-cta">{w.cta}</span>
          </span>
        </Link>
      ))}
    </div>
  );
}

export default function HomePage() {
  const [home, setHome] = useState(null);
  const [state, setState] = useState("loading"); // loading | ready | failed

  useEffect(() => {
    let cancelled = false;
    fetchHome()
      .then((d) => {
        if (cancelled) return;
        setHome(d);
        setState("ready");
      })
      .catch(() => !cancelled && setState("failed"));
    return () => {
      cancelled = true;
    };
  }, []);

  const featured = home?.featured;
  const competition = featured?.competition;
  const competitions = home?.competitions ?? [];

  const tickerItems = [
    ...(featured?.results ?? []).map((f) => `${f.home} ${f.home_goals} - ${f.away_goals} ${f.away}`),
    ...(featured?.upcoming ?? []).map((f) => `${f.home} v ${f.away}, ${dayOf(f.kickoff)} ${timeOf(f.kickoff)}`),
  ];

  const totals = {
    competitions: competitions.length,
    teams: competitions.reduce((n, c) => n + (c.teams || 0), 0),
    played: competitions.reduce((n, c) => n + (c.matches_played || 0), 0),
  };
  const [statsRef, statsSeen] = useInView(0.4);
  const [sheetRef, sheetSeen] = useInView(0.12);
  const [dirRef, dirSeen] = useInView(0.12);

  return (
    <div className="hm">
      {/* ------------------------------------------------------------ hero */}
      <section className="hm-hero">
        <PhotoBg {...PHOTOS.hero} parallax={0.18} />
        <div className="hm-scrim" aria-hidden="true" />
        <div className="hm-hero-grid">
          <div className="hm-hero-copy">
            <h1 className="hm-display"><Rise text="Your league deserves a proper scoreboard." /></h1>
            <p className="hm-lead hm-fade" style={{ "--i": 6 }}>
              Clubs register players and pay entry fees by M-Pesa. Referees record each match, even
              with no signal. Fans follow live tables, fixtures and top scorers.
            </p>
            <div className="hm-cta hm-fade" style={{ "--i": 7 }}>
              <Link to="/account/signup" className="hm-btn clay">Register your club</Link>
              <a href="#competitions" className="hm-btn line">Browse competitions</a>
            </div>
            <p className="hm-trust hm-fade" style={{ "--i": 8 }}>Free to follow. Aligned with FKF competition rules.</p>
          </div>

          <aside className="hm-live hm-card-in" aria-label="Live from the league">
            {featured ? (
              <>
                <p className="hm-live-label"><i /> {competition.name}</p>
                {home?.next_match && (
                  <Link to={`/competitions/${home.next_match.competition_id}/results`} className="hm-live-next">
                    <span className="muted">Next kickoff</span>
                    <b>{home.next_match.home}</b>
                    <em>v</em>
                    <b>{home.next_match.away}</b>
                    <span className="hm-live-when">{dayOf(home.next_match.kickoff)}, {timeOf(home.next_match.kickoff)}</span>
                  </Link>
                )}
                <ol className="hm-live-table">
                  {featured.table.slice(0, 3).map((r, i) => (
                    <li key={r.team_id} style={{ "--i": i }}>
                      <span>{r.position}</span>
                      <Crest src={r.crest} name={r.team} size={22} />
                      <b>{r.team}</b>
                      <span className="pts">{r.points}</span>
                    </li>
                  ))}
                </ol>
                <Link className="hm-live-link" to={`/competitions/${competition.id}/standings`}>Full table</Link>
              </>
            ) : (
              <>
                <p className="hm-live-label"><i /> Live from the league</p>
                <p className="hm-live-empty">{state === "loading" ? "Checking the fixtures." : "Your first competition will appear here with its table, results and top scorers."}</p>
                {state !== "loading" && <Link className="hm-live-link" to="/account/signup">Start a competition</Link>}
              </>
            )}
          </aside>
        </div>
      </section>

      <Ticker items={tickerItems} />

      {/* ----------------------------------------------------------- stats */}
      <section ref={statsRef} className="hm-stats">
        {state === "ready" && totals.competitions > 0 && (
          <div className="hm-wrap hm-stats-grid">
            <Stat value={totals.competitions} label="competitions on the platform" run={statsSeen} />
            <Stat value={totals.teams} label="teams entered" run={statsSeen} />
            <Stat value={totals.played} label="matches recorded" run={statsSeen} />
          </div>
        )}
      </section>

      {/* ------------------------------------------------------------ ways in */}
      <section className="hm-section hm-ways-section">
        <div className="hm-wrap">
          <h2 className="hm-display hm-h2-wide">Choose your way in.</h2>
          <WayIn />
          <p className="hm-follow">Just here to follow the football? <a href="#competitions">Browse the competitions</a>.</p>
        </div>
      </section>

      {/* -------------------------------------------------------- matchday */}
      <section id="matchday" className="hm-section">
        <div className="hm-wrap" ref={sheetRef}>
          {state === "ready" && featured ? (
            <div className={`hm-sheetwrap ${sheetSeen ? "in" : ""}`}>
              <header className="hm-sheet-head">
                <div>
                  <h2 className="hm-display">{competition.name}</h2>
                  <p className="muted">
                    {competition.organisation}
                    {competition.season ? `, ${competition.season}` : ""}. {competition.matches_played} of{" "}
                    {competition.matches_total} matches played.
                  </p>
                </div>
                <Link className="hm-textlink" to={`/competitions/${competition.id}/standings`}>
                  Full table and fixtures
                </Link>
              </header>

              <div className="hm-sheet">
                <div className="hm-table-wrap">
                  <table className="hm-table">
                    <caption className="visually-hidden">Top of the table</caption>
                    <thead>
                      <tr><th>#</th><th>Club</th><th>P</th><th>GD</th><th>Pts</th></tr>
                    </thead>
                    <tbody>
                      {featured.table.map((r, i) => (
                        <tr key={r.team_id} className={r.position === 1 ? "lead" : ""} style={{ "--i": i, "--w": `${Math.round((r.points / Math.max(1, featured.table[0].points)) * 100)}%` }}>
                          <td>{r.position}</td>
                          <td>
                            <Link to={`/teams/${r.team_id}`} className="hm-club">
                              <Crest src={r.crest} name={r.team} size={26} />
                              {r.team}
                            </Link>
                          </td>
                          <td>{r.played}</td>
                          <td>{r.goal_difference > 0 ? `+${r.goal_difference}` : r.goal_difference}</td>
                          <td className="pts"><span className="hm-pts-bar" />{r.points}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>

                <div className="hm-lists">
                  {featured.results.length > 0 && (
                    <div>
                      <h3>Latest results</h3>
                      <ul className="hm-fixlist">{featured.results.map((f, i) => <ResultRow key={f.id} f={f} i={i} />)}</ul>
                    </div>
                  )}
                  {featured.upcoming.length > 0 && (
                    <div>
                      <h3>Next fixtures</h3>
                      <ul className="hm-fixlist">{featured.upcoming.map((f, i) => <UpcomingRow key={f.id} f={f} i={i} />)}</ul>
                    </div>
                  )}
                </div>
              </div>

              {featured.scorers.length > 0 && (
                <div className="hm-scorers">
                  <h3>Top scorers</h3>
                  <ol>
                    {featured.scorers.map((s, i) => (
                      <li key={s.member_id} style={{ "--i": i }}>
                        <Link to={`/players/${s.member_id}`}>
                          <span className="hm-plate flip">{s.goals}</span>
                          <span className="hm-scorer-name">{s.name}<small>{s.club}</small></span>
                        </Link>
                      </li>
                    ))}
                  </ol>
                </div>
              )}
            </div>
          ) : (
            <div className="hm-empty">
              <h2 className="hm-display">{state === "loading" ? "Loading the latest matches." : state === "failed" ? "The latest matches did not load." : "The first season is waiting to be set up."}</h2>
              <p className="muted">
                {state === "failed"
                  ? "Check your connection and refresh the page."
                  : state === "loading"
                  ? "One moment."
                  : "Once a competition has fixtures, its table, results and top scorers appear here."}
              </p>
              {state === "ready" && <Link to="/account/signup" className="hm-btn solid">Start a competition</Link>}
            </div>
          )}
        </div>
      </section>

      {/* ------------------------------------------------------------ steps */}
      <section className="hm-section hm-story">
        <div className="hm-wrap">
          <h2 className="hm-display hm-h2-wide">From registration to the final table.</h2>
          <Steps />
        </div>
      </section>

      {/* ----------------------------------------------------- offline band */}
      <section className="hm-offline">
        <PhotoBg {...PHOTOS.band} parallax={0.2} drift={false} />
        <div className="hm-scrim heavy" aria-hidden="true" />
        <div className="hm-wrap hm-offline-grid">
          <div className="hm-offline-copy">
            <h2 className="hm-display">Record the match even when the signal drops.</h2>
            <ul>
              <li>Goals, cards and substitutions save on the phone first, then send themselves when it is back online.</li>
              <li>A weak signal can never record the same goal twice.</li>
              <li>Add UwanjaOS to your home screen and it opens like any other app.</li>
            </ul>
            <Link to="/portal" className="hm-btn chalk">Open match day</Link>
          </div>
          <OfflinePhone />
        </div>
      </section>

      {/* -------------------------------------------------- competitions */}
      <section id="competitions" className="hm-section hm-dir">
        <div className="hm-wrap" ref={dirRef}>
          <h2 className="hm-display">Competitions</h2>
          {state === "failed" && <p className="field-error">Could not load competitions. Please refresh.</p>}
          {state === "ready" && competitions.length === 0 && <p className="muted">No competitions yet. Check back soon.</p>}
          <ul className={`hm-dir-list ${dirSeen ? "in" : ""}`}>
            {competitions.map((c, i) => {
              const pct = c.matches_total ? Math.round((c.matches_played / c.matches_total) * 100) : 0;
              return (
                <li key={c.id} style={{ "--i": i }}>
                  <Link to={`/competitions/${c.id}/standings`} className="hm-dir-row">
                    <span className="hm-dir-name">{c.name}</span>
                    <span className="hm-dir-meta">
                      {c.organisation}{c.season ? `, ${c.season}` : ""}. {c.format_label}, {c.teams} teams.
                    </span>
                    <span className="hm-dir-progress">
                      <span className="hm-bar" role="img" aria-label={`${pct}% of matches played`}><i style={{ "--pct": `${pct}%` }} /></span>
                      <span>{c.matches_played} of {c.matches_total} played</span>
                    </span>
                    <span className={`hm-state ${c.state}`}>{STATE[c.state]}</span>
                  </Link>
                </li>
              );
            })}
          </ul>
        </div>
      </section>

      {/* ------------------------------------------------------------ end */}
      <section className="hm-close">
        <PhotoBg {...PHOTOS.close} parallax={0.15} />
        <div className="hm-scrim" aria-hidden="true" />
        <div className="hm-wrap hm-close-inner">
          <h2 className="hm-display">Your season starts with one registration.</h2>
          <p className="hm-lead">Free to follow. Aligned with FKF competition rules.</p>
          <div className="hm-cta">
            <Link to="/account/signup" className="hm-btn clay">Register your club</Link>
            <Link to="/account/signup" className="hm-btn line">Start a competition</Link>
          </div>
        </div>
        <RollingBall />
      </section>
    </div>
  );
}
