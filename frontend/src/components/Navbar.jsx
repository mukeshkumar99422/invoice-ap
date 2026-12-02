import { NavLink } from "react-router-dom";
import logo from "../assets/logo.png";
import githubLogo from "../assets/githubLogo.png";
import { GITHUB_URL } from "../config.js";

const LINKS = [
  { to: "/purchases", label: "Purchase Records" },
  { to: "/pending", label: "Pending Invoices" },
  { to: "/verified", label: "Verified Invoices" },
];

const linkClass = ({ isActive }) =>
  "relative px-3 py-2 text-sm font-medium transition-colors " +
  (isActive
    ? "text-blue-700 after:absolute after:inset-x-3 after:-bottom-[17px] after:h-0.5 after:bg-blue-700"
    : "text-slate-500 hover:text-slate-900");

export default function Navbar() {
  return (
    <header className="border-b border-slate-200 bg-white">
      <div className="mx-auto flex h-16 max-w-6xl items-center justify-between px-4">
        <div className="flex items-center gap-8">
          <NavLink to="/" aria-label="Home">
            <img src={logo} alt="Logo" className="h-11 w-auto" />
          </NavLink>
          <nav className="flex items-center gap-2">
            {LINKS.map((l) => (
              <NavLink key={l.to} to={l.to} className={linkClass}>
                {l.label}
              </NavLink>
            ))}
          </nav>
        </div>
        <a href={GITHUB_URL} target="_blank" rel="noopener noreferrer" aria-label="GitHub repository">
          <img src={githubLogo} alt="GitHub" className="h-9 w-9 transition-opacity hover:opacity-70" />
        </a>
      </div>
    </header>
  );
}
