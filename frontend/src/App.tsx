import { lazy, Suspense } from "react";
import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./auth/AuthContext";
import { Layout } from "./components/Layout";
import { REPORT_PERMS, RETENTION_PERMS, allowed } from "./components/shell/nav";
import { Loading } from "./components/ui";
import { AccountPage } from "./pages/AccountPage";
import { HomePage } from "./pages/HomePage";
import { LoginPage, MfaSetupPage, MfaVerifyPage, PasswordChangePage } from "./pages/LoginPage";
import { LdapPage } from "./pages/admin/LdapPage";
import { OrgPage } from "./pages/admin/OrgPage";
import { RolesPage } from "./pages/admin/RolesPage";
import { SettingsPage } from "./pages/admin/SettingsPage";
import { UserDetailPage } from "./pages/admin/UserDetailPage";
import { UsersPage } from "./pages/admin/UsersPage";
import { SmtpPage } from "./pages/admin/SmtpPage";
import { TemplatesPage } from "./pages/admin/TemplatesPage";
import { AreaStatusPage } from "./pages/hr/AreaStatusPage";
import { CaseDetailPage } from "./pages/hr/CaseDetailPage";
import { CasesPage } from "./pages/hr/CasesPage";
import { EmployeeDetailPage } from "./pages/hr/EmployeeDetailPage";
import { EmployeesPage } from "./pages/hr/EmployeesPage";
import { ImportPage } from "./pages/hr/ImportPage";
import { PhysicianCasePage, PhysicianPage } from "./pages/hr/PhysicianPage";
import { PlanningPage } from "./pages/hr/PlanningPage";
import { MeasuresPage } from "./pages/hr/catalog/MeasuresPage";
import { ProfilesPage } from "./pages/hr/catalog/ProfilesPage";
import { LocationsPage, ProvidersPage } from "./pages/hr/catalog/ProvidersPage";

// Software-Info und Handbuch enthalten umfangreiche Texte und werden erst bei Bedarf geladen.
const SoftwareInfoPage = lazy(() => import("./pages/info/SoftwareInfoPage"));
const HandbookPage = lazy(() => import("./pages/info/HandbookPage"));
const AuditPage = lazy(() => import("./pages/admin/AuditPage").then((m) => ({ default: m.AuditPage })));
const SystemPage = lazy(() => import("./pages/admin/SystemPage").then((m) => ({ default: m.SystemPage })));
// Jahresplanung (Phase 4) als eigenes Bundle
const AnnualPlansPage = lazy(() =>
  import("./pages/hr/plan/AnnualPlansPage").then((m) => ({ default: m.AnnualPlansPage })),
);
const AnnualPlanPage = lazy(() =>
  import("./pages/hr/plan/AnnualPlanPage").then((m) => ({ default: m.AnnualPlanPage })),
);
// Termine und Schreiben (Phase 2) als eigenes Bundle
const LettersPage = lazy(() =>
  import("./pages/hr/letters/LettersPage").then((m) => ({ default: m.LettersPage })),
);
const LetterDetailPage = lazy(() =>
  import("./pages/hr/letters/LetterDetailPage").then((m) => ({ default: m.LetterDetailPage })),
);
const AppointmentsPage = lazy(() =>
  import("./pages/hr/letters/AppointmentsPage").then((m) => ({ default: m.AppointmentsPage })),
);
const AppointmentDetailPage = lazy(() =>
  import("./pages/hr/letters/AppointmentsPage").then((m) => ({ default: m.AppointmentDetailPage })),
);
const LetterTemplatesPage = lazy(() =>
  import("./pages/hr/letters/TemplatesPage").then((m) => ({ default: m.TemplatesPage })),
);
const TemplateDetailPage = lazy(() =>
  import("./pages/hr/letters/TemplatesPage").then((m) => ({ default: m.TemplateDetailPage })),
);
const LetterheadsPage = lazy(() =>
  import("./pages/hr/letters/LetterheadsPage").then((m) => ({ default: m.LetterheadsPage })),
);

// Auswertungen, Aufbewahrung, Löschprüfung, Prüfeinsicht (Phase 5) als eigenes Bundle
const ReportsPage = lazy(() =>
  import("./pages/hr/privacy/ReportsPage").then((m) => ({ default: m.ReportsPage })),
);
const RetentionPage = lazy(() =>
  import("./pages/hr/privacy/RetentionPage").then((m) => ({ default: m.RetentionPage })),
);
const DeletionsPage = lazy(() =>
  import("./pages/hr/privacy/DeletionsPage").then((m) => ({ default: m.DeletionsPage })),
);
const DeletionDetailPage = lazy(() =>
  import("./pages/hr/privacy/DeletionsPage").then((m) => ({ default: m.DeletionDetailPage })),
);
const InspectionPage = lazy(() =>
  import("./pages/hr/privacy/InspectionPage").then((m) => ({ default: m.InspectionPage })),
);
// Mobile Quittierung mit Kamera-Scanner (Phase 3) als eigenes Bundle
const MobilePage = lazy(() =>
  import("./pages/hr/mobile/MobilePage").then((m) => ({ default: m.MobilePage })),
);
const QrLetterPage = lazy(() =>
  import("./pages/hr/mobile/MobilePage").then((m) => ({ default: m.QrLetterPage })),
);
const ReferenceLetterPage = lazy(() =>
  import("./pages/hr/mobile/MobilePage").then((m) => ({ default: m.ReferenceLetterPage })),
);

function Guard({ perm, children }: { perm: string | string[]; children: React.ReactElement }) {
  const { can } = useAuth();
  return allowed(perm, can) ? children : <Navigate to="/" replace />;
}

export function App() {
  const { me, loading } = useAuth();
  if (loading)
    return (
      <div className="auth-page">
        <Loading />
      </div>
    );
  if (!me) return <LoginPage />;
  if (me.session_stage === "password_change_required") return <PasswordChangePage />;
  if (me.session_stage === "mfa_setup_required") return <MfaSetupPage />;
  if (me.session_stage === "mfa_required") return <MfaVerifyPage />;
  return (
    <Routes>
      <Route element={<Layout />}>
        <Route index element={<HomePage />} />
        <Route path="konto" element={<AccountPage />} />
        <Route
          path="admin/software-info"
          element={
            <Suspense fallback={<Loading />}>
              <SoftwareInfoPage />
            </Suspense>
          }
        />
        <Route
          path="admin/handbuch/:book?"
          element={
            <Suspense fallback={<Loading />}>
              <HandbookPage />
            </Suspense>
          }
        />
        <Route
          path="admin/benutzer"
          element={
            <Guard perm="system.users.manage">
              <UsersPage />
            </Guard>
          }
        />
        <Route
          path="admin/benutzer/:id"
          element={
            <Guard perm="system.users.manage">
              <UserDetailPage />
            </Guard>
          }
        />
        <Route
          path="admin/rollen"
          element={
            <Guard perm="system.roles.manage">
              <RolesPage />
            </Guard>
          }
        />
        <Route
          path="admin/organisation"
          element={
            <Guard perm="system.org.manage">
              <OrgPage />
            </Guard>
          }
        />
        <Route
          path="admin/ldap"
          element={
            <Guard perm="system.ldap.manage">
              <LdapPage />
            </Guard>
          }
        />
        <Route
          path="admin/einstellungen"
          element={
            <Guard perm="system.settings.manage">
              <SettingsPage />
            </Guard>
          }
        />
        <Route
          path="admin/protokoll"
          element={
            <Guard perm="audit.read">
              <Suspense fallback={<Loading />}>
                <AuditPage />
              </Suspense>
            </Guard>
          }
        />
        <Route
          path="admin/system"
          element={
            <Guard perm="system.info.read">
              <Suspense fallback={<Loading />}>
                <SystemPage />
              </Suspense>
            </Guard>
          }
        />
        <Route
          path="faelle"
          element={
            <Guard perm="case.read">
              <CasesPage />
            </Guard>
          }
        />
        <Route
          path="faelle/:id"
          element={
            <Guard perm="case.read">
              <CaseDetailPage />
            </Guard>
          }
        />
        <Route
          path="bereichsstatus"
          element={
            <Guard perm="case.read_status">
              <AreaStatusPage />
            </Guard>
          }
        />
        <Route
          path="beschaeftigte"
          element={
            <Guard perm="employee.read">
              <EmployeesPage />
            </Guard>
          }
        />
        <Route
          path="beschaeftigte/import"
          element={
            <Guard perm="employee.import">
              <ImportPage />
            </Guard>
          }
        />
        <Route
          path="beschaeftigte/:id"
          element={
            <Guard perm="employee.read">
              <EmployeeDetailPage />
            </Guard>
          }
        />
        <Route
          path="katalog/massnahmen"
          element={
            <Guard perm="catalog.read">
              <MeasuresPage />
            </Guard>
          }
        />
        <Route
          path="katalog/profile"
          element={
            <Guard perm="catalog.read">
              <ProfilesPage />
            </Guard>
          }
        />
        <Route
          path="katalog/dienste"
          element={
            <Guard perm="catalog.read">
              <ProvidersPage />
            </Guard>
          }
        />
        <Route
          path="katalog/standorte"
          element={
            <Guard perm="catalog.read">
              <LocationsPage />
            </Guard>
          }
        />
        <Route
          path="betriebsarzt"
          element={
            <Guard perm="completion.confirm_physician">
              <PhysicianPage />
            </Guard>
          }
        />
        <Route
          path="betriebsarzt/mobil"
          element={
            <Guard perm="completion.confirm_physician">
              <Suspense fallback={<Loading />}>
                <MobilePage />
              </Suspense>
            </Guard>
          }
        />
        <Route
          path="betriebsarzt/schreiben/:reference"
          element={
            <Guard perm="completion.confirm_physician">
              <Suspense fallback={<Loading />}>
                <ReferenceLetterPage />
              </Suspense>
            </Guard>
          }
        />
        <Route
          path="q/:token"
          element={
            <Guard perm="completion.confirm_physician">
              <Suspense fallback={<Loading />}>
                <QrLetterPage />
              </Suspense>
            </Guard>
          }
        />
        <Route
          path="betriebsarzt/:id"
          element={
            <Guard perm="completion.confirm_physician">
              <PhysicianCasePage />
            </Guard>
          }
        />
        <Route
          path="auswertungen"
          element={
            <Guard perm={REPORT_PERMS}>
              <Suspense fallback={<Loading />}>
                <ReportsPage />
              </Suspense>
            </Guard>
          }
        />
        <Route
          path="aufbewahrung"
          element={
            <Guard perm={RETENTION_PERMS}>
              <Suspense fallback={<Loading />}>
                <RetentionPage />
              </Suspense>
            </Guard>
          }
        />
        <Route
          path="loeschpruefung"
          element={
            <Guard perm="deletion.execute">
              <Suspense fallback={<Loading />}>
                <DeletionsPage />
              </Suspense>
            </Guard>
          }
        />
        <Route
          path="loeschpruefung/:id"
          element={
            <Guard perm="deletion.execute">
              <Suspense fallback={<Loading />}>
                <DeletionDetailPage />
              </Suspense>
            </Guard>
          }
        />
        <Route
          path="pruefeinsicht"
          element={
            <Guard perm={RETENTION_PERMS}>
              <Suspense fallback={<Loading />}>
                <InspectionPage />
              </Suspense>
            </Guard>
          }
        />
        <Route
          path="schreiben"
          element={
            <Guard perm="letter.manage">
              <Suspense fallback={<Loading />}>
                <LettersPage />
              </Suspense>
            </Guard>
          }
        />
        <Route
          path="schreiben/:id"
          element={
            <Guard perm="letter.manage">
              <Suspense fallback={<Loading />}>
                <LetterDetailPage />
              </Suspense>
            </Guard>
          }
        />
        <Route
          path="termine"
          element={
            <Guard perm="appointment.read">
              <Suspense fallback={<Loading />}>
                <AppointmentsPage />
              </Suspense>
            </Guard>
          }
        />
        <Route
          path="termine/:id"
          element={
            <Guard perm="appointment.read">
              <Suspense fallback={<Loading />}>
                <AppointmentDetailPage />
              </Suspense>
            </Guard>
          }
        />
        <Route
          path="textvorlagen"
          element={
            <Guard perm="lettertemplate.manage">
              <Suspense fallback={<Loading />}>
                <LetterTemplatesPage />
              </Suspense>
            </Guard>
          }
        />
        <Route
          path="textvorlagen/:id"
          element={
            <Guard perm="lettertemplate.manage">
              <Suspense fallback={<Loading />}>
                <TemplateDetailPage />
              </Suspense>
            </Guard>
          }
        />
        <Route
          path="briefpapier"
          element={
            <Guard perm="lettertemplate.manage">
              <Suspense fallback={<Loading />}>
                <LetterheadsPage />
              </Suspense>
            </Guard>
          }
        />
        <Route
          path="planung"
          element={
            <Guard perm="planning.aggregate">
              <PlanningPage />
            </Guard>
          }
        />
        <Route
          path="jahresplanung"
          element={
            <Guard perm="plan.read">
              <Suspense fallback={<Loading />}>
                <AnnualPlansPage />
              </Suspense>
            </Guard>
          }
        />
        <Route
          path="jahresplanung/:id"
          element={
            <Guard perm="plan.read">
              <Suspense fallback={<Loading />}>
                <AnnualPlanPage />
              </Suspense>
            </Guard>
          }
        />
        <Route
          path="admin/e-mail"
          element={
            <Guard perm="system.smtp.manage">
              <SmtpPage />
            </Guard>
          }
        />
        <Route
          path="admin/vorlagen"
          element={
            <Guard perm="config.templates.manage">
              <TemplatesPage />
            </Guard>
          }
        />
        <Route path="*" element={<Navigate to="/" replace />} />
      </Route>
    </Routes>
  );
}
