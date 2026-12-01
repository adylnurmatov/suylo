import { Link } from "react-router-dom";
import { useQuery } from "@tanstack/react-query";
import { useTranslation } from "react-i18next";
import { api } from "../api/client";
import type { ErrorProfile } from "../api/types";

export function HomePage() {
  const { t } = useTranslation();
  const profile = useQuery({ queryKey: ["error-profile"], queryFn: () => api<ErrorProfile>("/users/me/error-profile?limit=5") });

  return (
    <div className="space-y-6">
      <div className="grid gap-4 sm:grid-cols-2">
        <ModeCard to="/sets?type=speaking" icon="🎙️" title={t("home.speak")} desc={t("home.speakDesc")} />
        <ModeCard to="/sets?type=writing" icon="✍️" title={t("home.write")} desc={t("home.writeDesc")} />
      </div>
      <section className="card">
        <div className="mb-3 flex items-center justify-between gap-3">
          <h2 className="text-lg font-semibold">{t("home.frequent")}</h2>
          {!!profile.data?.items.length && <Link to="/train" className="btn-primary">{t("home.train")}</Link>}
        </div>
        {profile.data && profile.data.items.length === 0 && <p className="text-slate-500">{t("home.noErrors")}</p>}
        <ul className="divide-y divide-slate-100">
          {profile.data?.items.map((i) => (
            <li key={`${i.category}:${i.code}`} className="flex items-center justify-between py-2.5">
              <span className="flex items-center gap-2">
                <span className="chip">{i.category === "sound" ? "🔊" : "✏️"}</span>
                <span className="font-medium">{i.label}</span>
              </span>
              <span className="text-sm text-slate-500">{t("home.times", { count: i.count })}</span>
            </li>
          ))}
        </ul>
      </section>
    </div>
  );
}

function ModeCard({ to, icon, title, desc }: { to: string; icon: string; title: string; desc: string }) {
  return (
    <Link to={to} className="card group transition hover:-translate-y-0.5 hover:shadow-md">
      <div className="mb-3 text-4xl">{icon}</div>
      <div className="text-xl font-bold group-hover:text-brand-600">{title}</div>
      <p className="mt-1 text-sm text-slate-600">{desc}</p>
    </Link>
  );
}
