import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useAuth } from "../auth";

export function Layout() {
  const { t, i18n } = useTranslation();
  const { user, logout } = useAuth();
  const nav = useNavigate();
  const link = ({ isActive }: { isActive: boolean }) =>
    `rounded-lg px-3 py-2 text-sm font-medium ${isActive ? "bg-brand-50 text-brand-700" : "text-slate-600 hover:text-slate-900"}`;

  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-10 border-b border-slate-200 bg-white/90 backdrop-blur">
        <div className="mx-auto flex max-w-4xl items-center gap-2 px-4 py-2.5">
          <NavLink to="/" className="mr-2 flex items-center gap-2 text-lg font-bold text-brand-600">
            <img src="/favicon.svg" alt="" className="h-7 w-7" /> Süylö
          </NavLink>
          {user && (
            <nav className="hidden gap-1 sm:flex">
              <NavLink to="/" end className={link}>{t("nav.home")}</NavLink>
              <NavLink to="/sets" className={link}>{t("nav.sets")}</NavLink>
              <NavLink to="/profile" className={link}>{t("nav.profile")}</NavLink>
              {user.role === "admin" && <NavLink to="/admin" className={link}>{t("nav.admin")}</NavLink>}
            </nav>
          )}
          <div className="ml-auto flex items-center gap-2">
            <select
              aria-label="language"
              className="rounded-lg border border-slate-200 bg-white px-2 py-1.5 text-sm"
              value={i18n.language}
              onChange={(e) => void i18n.changeLanguage(e.target.value)}
            >
              <option value="ru">RU</option>
              <option value="ky">KY</option>
            </select>
            {user ? (
              <button className="text-sm text-slate-500 hover:text-slate-900" onClick={() => { logout(); nav("/login"); }}>
                {t("nav.logout")}
              </button>
            ) : (
              <NavLink to="/login" className="text-sm text-brand-600">{t("nav.login")}</NavLink>
            )}
          </div>
        </div>
      </header>
      <main className="mx-auto w-full max-w-4xl flex-1 px-4 py-6 pb-24 sm:pb-6">
        <Outlet />
      </main>
      {user && (
        <nav className="fixed inset-x-0 bottom-0 z-10 grid grid-cols-3 border-t border-slate-200 bg-white sm:hidden">
          {[
            ["/", t("nav.home")],
            ["/sets", t("nav.sets")],
            ["/profile", t("nav.profile")],
          ].map(([to, label]) => (
            <NavLink key={to} to={to} end={to === "/"}
              className={({ isActive }) => `py-3 text-center text-sm ${isActive ? "font-semibold text-brand-600" : "text-slate-500"}`}>
              {label}
            </NavLink>
          ))}
        </nav>
      )}
    </div>
  );
}
