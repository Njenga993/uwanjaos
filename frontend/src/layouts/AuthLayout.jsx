import { Outlet } from "react-router-dom";

import { BrandLockup } from "../components/AuthBrand";
import ThemeToggle from "../components/ThemeToggle";

import "../auth.css";

// Wraps the account pages that are not the log in / sign up card: check your
// email, confirm email, forgot password, choose a new password. Same colours,
// fields and buttons as the log in card, in a single centred card.
export default function AuthLayout() {
  return (
    <div className="auth-container">
      <ThemeToggle className="floating" />
      <div className="auth-box single">
        <div className="auth-single-top">
          <BrandLockup light />
        </div>
        <main className="auth-single-body">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
