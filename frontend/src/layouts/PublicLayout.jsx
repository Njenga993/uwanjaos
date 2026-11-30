import { Outlet } from "react-router-dom";

export default function PublicLayout() {
  return (
    <div className="shell">
      <header className="site-header">
        <div className="container header-inner">
          <span className="logo">UwanjaOS</span>
          <span className="tagline">the digital pitch for Kenyan football</span>
        </div>
      </header>

      <main className="container">
        <Outlet />
      </main>

      <footer className="site-footer">
        <div className="container">UwanjaOS - 2027</div>
      </footer>
    </div>
  );
}