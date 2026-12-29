import "../../matchday.css";

// A picture of the match-day screen, built from the real screen's styles.
// Dark on purpose, whatever theme the site is in. Not interactive.
export default function PhoneMock() {
  return (
    <div className="hm-phone" aria-hidden="true" inert>
      <div className="hm-phone-screen md">
        <div className="md-top">
          <span className="md-back">&larr; Fixtures</span>
          <span className="md-status off"><i />Offline: 2 saved on this phone</span>
        </div>
        <div className="md-board">
          <div className="md-team"><span>Gilgil Hornets</span></div>
          <div className="md-score">2 <b>-</b> 1</div>
          <div className="md-team"><span>Kekopey Falcons</span></div>
        </div>
        <div className="md-clock">
          <div className="md-time">67:12</div>
          <div className="md-clock-btns"><span className="btn small secondary">Half time</span></div>
        </div>
        <div className="md-actions">
          <div className="md-col home"><span className="md-btn goal">Goal</span><span className="md-btn yellow">Yellow card</span></div>
          <div className="md-col away"><span className="md-btn goal">Goal</span><span className="md-btn red">Red card</span></div>
        </div>
        <div className="md-feed">
          <ul>
            <li className="home pending"><span className="md-min">66'</span><span className="md-kind k-yellow">Yellow</span><span className="md-who">Ochieng<small> Gilgil Hornets</small></span><em className="md-wait">not synced</em></li>
            <li className="away"><span className="md-min">52'</span><span className="md-kind">Goal</span><span className="md-who">Wekesa<small> Kekopey Falcons</small></span></li>
          </ul>
        </div>
      </div>
    </div>
  );
}
