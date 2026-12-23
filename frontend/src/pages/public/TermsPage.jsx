import { Link } from "react-router-dom";

export default function TermsPage() {
  return (
    <article className="legal">
      <p className="eyebrow">Legal</p>
      <h1>Terms of use</h1>
      <p className="muted">Last updated 20 December 2026</p>

      <p>
        These terms apply when you use UwanjaOS. By creating an account you agree to them and to our{" "}
        <Link to="/privacy">privacy notice</Link>.
      </p>

      <h2>What UwanjaOS is</h2>
      <p>
        A platform where organisers run football competitions and clubs register, enter and manage
        their teams. Each competition is run by its organiser, who sets its rules, fees and
        decisions. UwanjaOS provides the tools and is not a party to the organiser&apos;s decisions or
        to the matches themselves.
      </p>

      <h2>Your account</h2>
      <ul>
        <li>Give a real email address that you can read, and keep your password private.</li>
        <li>You are responsible for what is done with your account.</li>
        <li>Tell us if you think someone else has used it.</li>
      </ul>

      <h2>Clubs and club managers</h2>
      <ul>
        <li>Give accurate details about your club, players and officials.</li>
        <li>
          Only register a person if they, or for anyone under 18 their parent or guardian, have agreed
          to their details being held and shown as described in the privacy notice.
        </li>
        <li>Only register a player once, and only players who are eligible under the competition&apos;s rules.</li>
        <li>Upload only photos and crests you have the right to use.</li>
      </ul>

      <h2>Organisers</h2>
      <ul>
        <li>You are responsible for your competition&apos;s rules, fees, fixtures, results and disciplinary decisions.</li>
        <li>Use players&apos; personal details only to run your competition, and keep them confidential.</li>
      </ul>

      <h2>Entry fees and payments</h2>
      <p>
        Entry fees are paid by M-Pesa to the competition&apos;s organiser. A payment is confirmed when
        Safaricom confirms it. Refunds are decided by the organiser under the competition&apos;s rules.
      </p>

      <h2>What you must not do</h2>
      <ul>
        <li>Enter false information or pretend to be someone else.</li>
        <li>Try to get into accounts or data that are not yours, or disrupt the service.</li>
        <li>Collect other people&apos;s personal details from the platform for any other purpose.</li>
        <li>Post anything unlawful, abusive or that infringes someone&apos;s rights.</li>
      </ul>
      <p>We may suspend or remove accounts or content that break these terms.</p>

      <h2>The service</h2>
      <p>
        We work to keep UwanjaOS available and accurate, but we do not promise it will never be
        interrupted or free of errors. Check important fixtures and results with your organiser.
        To the extent the law allows, we are not liable for losses that come from using, or being
        unable to use, the platform, other than losses we cause by our own serious fault.
      </p>

      <h2>Changes and law</h2>
      <p>
        We may update these terms and will change the date above when we do. Using the platform after
        a change means you accept it. These terms are governed by the laws of Kenya. Questions? Use the{" "}
        <Link to="/contact">contact page</Link>.
      </p>
    </article>
  );
}
