import { Route, Routes } from "react-router-dom";

import { RequireAuth, RequireWorkspace } from "./auth/RequireAuth";
import PageMeta from "./components/PageMeta";
import AuthLayout from "./layouts/AuthLayout";
import PortalLayout from "./layouts/PortalLayout";
import PublicLayout from "./layouts/PublicLayout";
import CheckEmailPage from "./pages/auth/CheckEmailPage";
import ForgotPasswordPage from "./pages/auth/ForgotPasswordPage";
import LoginPage from "./pages/auth/LoginPage";
import ResetPasswordPage from "./pages/auth/ResetPasswordPage";
import SignupPage from "./pages/auth/SignupPage";
import VerifyEmailPage from "./pages/auth/VerifyEmailPage";
import NotFound from "./pages/NotFound";
import HomePage from "./pages/public/HomePage";
import ContactPage from "./pages/public/ContactPage";
import PrivacyPage from "./pages/public/PrivacyPage";
import TermsPage from "./pages/public/TermsPage";
import NewsPage from "./pages/public/NewsPage";
import PlayersPage from "./pages/public/PlayersPage";
import NewsPostPage from "./pages/public/NewsPostPage";
import CompetitionManagePage from "./pages/portal/CompetitionManagePage";
import OfficialHome from "./pages/portal/OfficialHome";
import MatchDayPage from "./pages/portal/MatchDayPage";
import OfficialsPage from "./pages/portal/OfficialsPage";
import OrganiserHome from "./pages/portal/OrganiserHome";
import PortalHome from "./pages/portal/PortalHome";
import ProfilePage from "./pages/portal/ProfilePage";
import RegisterClubPage from "./pages/portal/RegisterClubPage";
import TeamHome from "./pages/portal/TeamHome";
import PlayerProfilePage from "./pages/public/PlayerProfilePage";
import ResultsPage from "./pages/public/ResultsPage";
import TeamPublicPage from "./pages/public/TeamPublicPage";
import FairplayPage from "./pages/public/FairplayPage";
import FormPage from "./pages/public/FormPage";
import SearchPage from "./pages/public/SearchPage";
import StandingsPage from "./pages/public/StandingsPage";
import TopScorersPage from "./pages/public/TopScorersPage";

export default function App() {
  return (
    <>
      <PageMeta />
      <Routes>
        {/* Public area: no login needed */}
        <Route element={<PublicLayout />}>
          <Route index element={<HomePage />} />
          <Route
            path="competitions/:competitionId/standings"
            element={<StandingsPage />}
          />
          <Route
            path="competitions/:competitionId/results"
            element={<ResultsPage />}
          />
          <Route path="competitions/:competitionId/form" element={<FormPage />} />
          <Route path="competitions/:competitionId/fairplay" element={<FairplayPage />} />
          <Route
            path="competitions/:competitionId/scorers"
            element={<TopScorersPage />}
          />
          <Route path="players" element={<PlayersPage />} />
          <Route path="players/:memberId" element={<PlayerProfilePage />} />
          <Route path="teams/:teamId" element={<TeamPublicPage />} />
          <Route path="search" element={<SearchPage />} />
          <Route path="news" element={<NewsPage />} />
          <Route path="news/:slug" element={<NewsPostPage />} />
          <Route path="contact" element={<ContactPage />} />
          <Route path="privacy" element={<PrivacyPage />} />
          <Route path="terms" element={<TermsPage />} />
        </Route>

        {/* Account pages. These paths match the links in allauth's emails. */}
        <Route path="account">
          {/* Log in and sign up are one animated card that draws its own page. */}
          <Route path="login" element={<LoginPage />} />
          <Route path="signup" element={<SignupPage />} />
          {/* Everything else shares one simple card (see layouts/AuthLayout.jsx). */}
          <Route element={<AuthLayout />}>
            <Route path="check-email" element={<CheckEmailPage />} />
            <Route path="verify-email/:key" element={<VerifyEmailPage />} />
            <Route path="password/reset" element={<ForgotPasswordPage />} />
            <Route path="password/reset/key/:key" element={<ResetPasswordPage />} />
          </Route>
        </Route>

        {/* Portal: logged in, one area per kind of workspace */}
        <Route path="portal" element={<RequireAuth />}>
          <Route element={<PortalLayout />}>
            <Route index element={<PortalHome />} />
            <Route path="register-club" element={<RegisterClubPage />} />
            <Route path="profile" element={<ProfilePage />} />
            <Route path="team/:clubId" element={<RequireWorkspace kind="team" />}>
              <Route index element={<TeamHome />} />
            </Route>
            <Route path="officiating" element={<OfficialHome />} />
            {/* Match-day mode: the live scoring screen. The server decides who may record. */}
            <Route path="match/:fixtureId" element={<MatchDayPage />} />
            <Route
              path="org/:orgSlug"
              element={<RequireWorkspace kind="organiser" />}
            >
              <Route index element={<OrganiserHome />} />
              <Route path="officials" element={<OfficialsPage />} />
              <Route
                path="competitions/:competitionId"
                element={<CompetitionManagePage />}
              />
            </Route>
          </Route>
        </Route>

        <Route path="*" element={<NotFound />} />
      </Routes>
    </>
  );
}
