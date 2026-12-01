import { createBrowserRouter, Navigate, type RouteObject } from "react-router";
import Landing from "./pages/auth/Landing";
import Login from "./pages/auth/Login";
import Register from "./pages/auth/Register";
import ForgotPassword from "./pages/auth/ForgotPassword";
import ResetPassword from "./pages/auth/ResetPassword";
import AcceptInvite from "./pages/auth/AcceptInvite";
import AppShell from "./components/layout/AppShell";
import RequireRole from "./components/auth/RequireRole";
import { panelistSavedOnly } from "./lib/panelist-mode";

// ── Dev / test pages (not in production navigation) ──────────────────────────
import AITest from "./pages/dev/AITest";

// Student pages
import StudentDashboard from "./pages/student/Dashboard";
import ChooseChapter from "./pages/student/ChooseChapter";
import ChooseMaterial from "./pages/student/ChooseMaterial";
import MaterialDetail from "./pages/student/MaterialDetail";
import GeneratePractice from "./pages/student/GeneratePractice";
import Exercise from "./pages/student/Exercise";
import Result from "./pages/student/Result";
import Progress from "./pages/student/Progress";
import History from "./pages/student/History";
import PracticeDetail from "./pages/student/PracticeDetail";
import StudentProfile from "./pages/student/Profile";

// Teacher pages
import TeacherDashboard from "./pages/teacher/Dashboard";
import Materials from "./pages/teacher/Materials";
import AddMaterial from "./pages/teacher/AddMaterial";
import TeacherStudents from "./pages/teacher/Students";
import StudentAnalytics from "./pages/teacher/StudentAnalytics";
import TeacherAIReview from "./pages/teacher/TeacherAIReview";
import LevelRecommendation from "./pages/teacher/LevelRecommendation";
import TeacherProfile from "./pages/teacher/Profile";

// Admin pages
import AdminDashboard from "./pages/admin/Dashboard";
import Registrations from "./pages/admin/Registrations";
import RegistrationDetail from "./pages/admin/RegistrationDetail";
import AdminStudents from "./pages/admin/Students";
import AdminStudentDetail from "./pages/admin/StudentDetail";
import Teachers from "./pages/admin/Teachers";
import Classes from "./pages/admin/Classes";
import Levels from "./pages/admin/Levels";
import AdminRecommendations from "./pages/admin/Recommendations";
import RecommendationReview from "./pages/admin/RecommendationReview";
import AdminProfile from "./pages/admin/Profile";

const standardRoutes: RouteObject[] = [
  { path: "/", Component: Landing },
  { path: "/login", Component: Login },
  { path: "/register", Component: Register },
  { path: "/forgot-password", Component: ForgotPassword },
  { path: "/reset-password", Component: ResetPassword },
  { path: "/accept-invite", Component: AcceptInvite },

  {
    path: "/student",
    element: <RequireRole role="student"><AppShell /></RequireRole>,
    children: [
      { index: true, Component: StudentDashboard },
      { path: "practice", Component: ChooseChapter },
      { path: "practice/:chapterId", Component: ChooseMaterial },
      { path: "practice/:chapterId/:materialId", Component: MaterialDetail },
      { path: "practice/:chapterId/:materialId/generate", Component: GeneratePractice },
      { path: "practice/:chapterId/:materialId/exercise", Component: Exercise },
      { path: "result", Component: Result },
      { path: "progress", Component: Progress },
      { path: "history", Component: History },
      { path: "history/:id", Component: PracticeDetail },
      { path: "profile", Component: StudentProfile },
    ],
  },

  {
    path: "/teacher",
    element: <RequireRole role="teacher"><AppShell /></RequireRole>,
    children: [
      { index: true, Component: TeacherDashboard },
      { path: "materials", Component: Materials },
      { path: "materials/add", Component: AddMaterial },
      { path: "students", Component: TeacherStudents },
      { path: "students/:id", Component: StudentAnalytics },
      { path: "students/:id/ai-reviews/:sessionId", Component: TeacherAIReview },
      { path: "students/:id/recommend", Component: LevelRecommendation },
      { path: "profile", Component: TeacherProfile },
    ],
  },

  {
    path: "/admin",
    element: <RequireRole role="admin"><AppShell /></RequireRole>,
    children: [
      { index: true, Component: AdminDashboard },
      { path: "registrations", Component: Registrations },
      { path: "registrations/:id", Component: RegistrationDetail },
      { path: "students", Component: AdminStudents },
      { path: "students/:id", Component: AdminStudentDetail },
      { path: "teachers", Component: Teachers },
      { path: "classes", Component: Classes },
      { path: "levels", Component: Levels },
      { path: "recommendations", Component: AdminRecommendations },
      { path: "recommendations/:id", Component: RecommendationReview },
      { path: "profile", Component: AdminProfile },
    ],
  },

  ...(import.meta.env.DEV ? [
    { path: "/dev/ai-test", element: <RequireRole role="admin"><AITest /></RequireRole> },
  ] : []),

  { path: "*", element: <Navigate to="/" replace /> },
];

export const appRoutes: RouteObject[] = panelistSavedOnly ? [
  { path: "/login", Component: Login },
  {
    path: "/student",
    element: <RequireRole role="student"><AppShell /></RequireRole>,
    children: [
      { index: true, element: <Navigate to="history" replace /> },
      { path: "history", Component: History },
      { path: "history/:id", Component: PracticeDetail },
      { path: "result", Component: Result },
      { path: "*", element: <Navigate to="/student/history" replace /> },
    ],
  },
  ...(["teacher", "admin"] as const).map(role => ({
    path: `/${role}/*`,
    element: <RequireRole role={role}><AppShell /></RequireRole>,
  })),
  { path: "*", element: <Navigate to="/login" replace /> },
] : standardRoutes;

export const router = createBrowserRouter(appRoutes);
