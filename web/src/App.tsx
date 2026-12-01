import type { ReactNode } from "react";
import { Navigate, Route, Routes, useLocation } from "react-router-dom";
import { useTranslation } from "react-i18next";
import { useAuth } from "./auth";
import { Layout } from "./components/Layout";
import { Loading } from "./components/ui";
import { LoginPage, RegisterPage } from "./pages/Auth";
import { HomePage } from "./pages/Home";
import { SetPage, SetsPage } from "./pages/Sets";
import { SpeakPage } from "./pages/Speak";
import { WritePage } from "./pages/Write";
import { ProfilePage, TrainPage } from "./pages/Profile";
import { AdminKeysPage, AdminLayout, AdminSetPage, AdminSetsPage, AdminStatsPage } from "./pages/admin/Admin";

function RequireAuth({ children, admin = false }: { children: ReactNode; admin?: boolean }) {
  const { user, loading } = useAuth();
  const loc = useLocation();
  if (loading) return <Loading />;
  if (!user) return <Navigate to="/login" replace state={{ from: loc.pathname }} />;
  if (admin && user.role !== "admin") return <Navigate to="/" replace />;
  return <>{children}</>;
}

function NotFound() {
  const { t } = useTranslation();
  return <p className="py-10 text-center text-slate-500">{t("errors.notFound")}</p>;
}

export default function App() {
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/" element={<RequireAuth><HomePage /></RequireAuth>} />
        <Route path="/sets" element={<RequireAuth><SetsPage /></RequireAuth>} />
        <Route path="/sets/:setId" element={<RequireAuth><SetPage /></RequireAuth>} />
        <Route path="/speak/:phraseId" element={<RequireAuth><SpeakPage /></RequireAuth>} />
        <Route path="/write/:phraseId" element={<RequireAuth><WritePage /></RequireAuth>} />
        <Route path="/profile" element={<RequireAuth><ProfilePage /></RequireAuth>} />
        <Route path="/train" element={<RequireAuth><TrainPage /></RequireAuth>} />
        <Route path="/admin" element={<RequireAuth admin><AdminLayout /></RequireAuth>}>
          <Route index element={<AdminSetsPage />} />
          <Route path="sets/:setId" element={<AdminSetPage />} />
          <Route path="stats" element={<AdminStatsPage />} />
          <Route path="keys" element={<AdminKeysPage />} />
        </Route>
        <Route path="*" element={<NotFound />} />
      </Route>
    </Routes>
  );
}
