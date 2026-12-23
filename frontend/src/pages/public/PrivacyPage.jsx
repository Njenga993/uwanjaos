import { Link } from "react-router-dom";

// Plain-language privacy notice (Kenya Data Protection Act, 2019).
export default function PrivacyPage() {
  return (
    <article className="legal">
      <p className="eyebrow">Legal</p>
      <h1>Privacy notice</h1>
      <p className="muted">Last updated 20 December 2026</p>

      <p>
        UwanjaOS is a platform that helps football leagues, tournaments and clubs in Kenya run
        competitions. This page explains what personal information we hold, why, who can see it,
        and what you can do about it. It is written under the Kenya Data Protection Act, 2019.
      </p>

      <h2>Who we are</h2>
      <p>
        UwanjaOS is run by Kspace in Kenya. We decide why and how the information on the platform
        is used, so we are the data controller. To reach us, use the <Link to="/contact">contact page</Link>.
      </p>

      <h2>What we hold</h2>
      <ul>
        <li>
          <strong>Your account:</strong> your email address and a scrambled (hashed) password. We
          never see or store your password in readable form.
        </li>
        <li>
          <strong>Clubs:</strong> the club name, county, home ground and crest, and the competitions it
          enters.
        </li>
        <li>
          <strong>Players:</strong> name, date of birth, ID or passport number, a passport-style photo
          and playing position, entered by the player&apos;s club to register them, plus shirt number,
          squad lists, lineups, goals, cards and match results.
        </li>
        <li>
          <strong>Payments:</strong> the M-Pesa phone number used to pay an entry fee, the amount and the
          M-Pesa receipt number. We do not see or store your M-Pesa PIN.
        </li>
        <li>
          <strong>Match officials:</strong> name and the matches they are appointed to.
        </li>
        <li>
          <strong>Messages:</strong> what you send through the contact form.
        </li>
      </ul>

      <h2>Why we use it</h2>
      <p>
        To register clubs and players, run fixtures and tables, check that a player is eligible and
        not registered twice, collect entry fees, show results and statistics, keep the platform
        secure, and answer your messages. We do not sell personal information and we do not show
        advertising.
      </p>

      <h2>Who can see what</h2>
      <ul>
        <li>
          <strong>Everyone on the public site</strong> sees match information: team and player names,
          shirt numbers, positions, lineups, scores, goals, cards, standings, and the names of match
          officials.
        </li>
        <li>
          <strong>Only the player&apos;s club managers and the organisers of a competition the player
          is registered in</strong> can see a player&apos;s date of birth, ID number and photo. Only the
          club and the organiser can see payment details.
        </li>
        <li>
          Our own administrators can access the database to run and support the service.
        </li>
      </ul>

      <h2>Players under 18</h2>
      <p>
        Clubs register their players and must have the consent of a parent or guardian before adding
        anyone under 18. If you are a parent or guardian and have a concern, contact us and we will
        look into it promptly.
      </p>

      <h2>Who processes it for us</h2>
      <p>
        We use cloud hosting, file storage and email-delivery providers, and Safaricom for M-Pesa.
        Some of these providers keep data outside Kenya. We choose providers that protect data and we
        give them only what they need to do their job.
      </p>

      <h2>How long we keep it</h2>
      <p>
        For as long as your account, club or registration is active and as long as the competition
        records need it. Match results and statistics are part of a competition&apos;s history and may
        be kept after a player leaves, but we will remove or anonymise personal details such as ID
        number, date of birth and photo when you ask us to and there is no good reason to keep them.
      </p>

      <h2>Your rights</h2>
      <p>You can ask us to:</p>
      <ul>
        <li>tell you what we hold about you and give you a copy;</li>
        <li>correct information that is wrong or out of date;</li>
        <li>delete your information;</li>
        <li>stop using it for a purpose you object to.</li>
      </ul>
      <p>
        Use the <Link to="/contact">contact page</Link> and say which right you want to use. We may
        need to confirm who you are first. If you are not happy with our answer, you can complain to the
        Office of the Data Protection Commissioner (odpc.go.ke).
      </p>

      <h2>Cookies</h2>
      <p>
        We use only the cookies needed to keep you signed in and to protect forms from forgery. We do
        not use advertising or tracking cookies.
      </p>

      <h2>Security</h2>
      <p>
        Connections are encrypted, passwords are hashed, uploaded files are kept private, and access
        to personal details is limited by role. No system is perfect, so if we find a problem that
        puts your information at risk we will tell the people affected and the Data Protection
        Commissioner as the law requires.
      </p>

      <h2>Changes</h2>
      <p>If we change this notice we will update the date at the top. Big changes will be announced on the site.</p>
    </article>
  );
}
