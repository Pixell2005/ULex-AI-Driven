import UniversityLogo from "../UniversityLogo";
import { useState } from "react";
import { Outlet, NavLink, useNavigate } from "react-router";
import {
  LayoutDashboard, BookOpen, ClipboardList, User,
  FileText, Users, BarChart2, Star, UserPlus, GraduationCap,
  BookUser, School, Layers, Menu, X, LogOut, ChevronRight,
} from "lucide-react";
import { useApp } from "../../context/AppContext";
import { panelistSavedOnly } from "../../lib/panelist-mode";

const studentNav = [
  { to: "/student", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/student/practice", label: "Practice", icon: BookOpen },
  { to: "/student/history", label: "History", icon: ClipboardList },
  { to: "/student/profile", label: "Profile", icon: User },
];

const teacherNav = [
  { to: "/teacher", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/teacher/materials", label: "Materials", icon: FileText },
  { to: "/teacher/students", label: "Students", icon: Users },
  { to: "/teacher/profile", label: "Profile", icon: User },
];

const adminNav = [
  { to: "/admin", label: "Dashboard", icon: LayoutDashboard, end: true },
  { to: "/admin/registrations", label: "Registrations", icon: UserPlus },
  { to: "/admin/students", label: "Students", icon: GraduationCap },
  { to: "/admin/teachers", label: "Teachers", icon: BookUser },
  { to: "/admin/classes", label: "Classes", icon: School },
  { to: "/admin/levels", label: "Levels", icon: Layers },
  { to: "/admin/recommendations", label: "Recommendations", icon: Star },
  { to: "/admin/profile", label: "Profile", icon: User },
];

const roleColors: Record<string, string> = {
  student: "bg-white/15 text-white",
  teacher: "bg-white/15 text-white",
  admin: "bg-white/15 text-white",
};

const roleLabels: Record<string, string> = {
  student: "Student",
  teacher: "Teacher",
  admin: "Admin",
};

export default function AppShell() {
  const { user, logout } = useApp();
  const navigate = useNavigate();
  const [sidebarOpen, setSidebarOpen] = useState(false);
  const [showLogoutConfirm, setShowLogoutConfirm] = useState(false);

  // RequireRole only mounts this layout after a valid profile is loaded.
  if (!user) return null;
  const role = user.role;
  const roleNav = role === "teacher" ? teacherNav : role === "admin" ? adminNav : studentNav;
  const nav = panelistSavedOnly ? roleNav.filter(item => item.to === "/student/history") : roleNav;

  async function handleLogout() {
    await logout();
    navigate("/");
  }


  const initials = user?.name
    ? user.name.split(" ").map((w) => w[0]).join("").slice(0, 2).toUpperCase()
    : "U";

  const SidebarContent = () => (
    <div className="flex flex-col h-full">
      {/* Logo */}
      <div className="classroom-brand px-5 pt-6 pb-5 flex items-center gap-3">
        <UniversityLogo className="h-12 w-12 drop-shadow-sm" />
        <div><span className="classroom-brand-name text-lg font-800 text-white tracking-tight">ULex</span>
          <p className="mt-0.5 text-[10px] font-500 tracking-wide text-white/60">Universitas Klabat</p></div>
      </div>

      <p className="classroom-side-caption">Your learning corner</p>

      {/* Role badge */}
      <div className="classroom-role px-5 pb-4">
        <span className={`inline-flex items-center px-2.5 py-1 rounded-lg text-xs font-600 ${roleColors[role]}`}>
          {roleLabels[role]}
        </span>
      </div>

      <div className="classroom-sidebar-rule mx-4 border-t border-white/10 mb-4" />

      {/* Nav items */}
      <nav className="classroom-nav flex-1 px-3 space-y-0.5 overflow-y-auto">
        {nav.map(({ to, label, icon: Icon, end }) => (
          <NavLink
            key={to}
            to={to}
            end={end}
            onClick={() => setSidebarOpen(false)}
            className={({ isActive }) =>
              `ulex-nav-link ${label.length > 13 ? "classroom-nav-link--long " : ""}flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-500 transition-all duration-150 group ${
                isActive
                  ? "bg-white/15 text-white"
                  : "text-white/60 hover:bg-white/8 hover:text-white/90"
              }`
            }
          >
            {({ isActive }) => (
              <>
                <Icon size={18} className={isActive ? "text-white" : "text-white/50 group-hover:text-white/80"} />
                <span>{label}</span>
                {isActive && <div className="ulex-nav-dot ml-auto w-1.5 h-1.5 rounded-full" style={{ backgroundColor: "#edb34f" }} />}
              </>
            )}
          </NavLink>
        ))}
      </nav>

      <div className="mx-4 border-t border-white/10 mt-4" />

      {/* User profile */}
      <div className="p-4">
        <div className={`flex items-center gap-3 p-2 rounded-xl${panelistSavedOnly ? "" : " hover:bg-white/10 transition-colors cursor-pointer"}`}
          onClick={panelistSavedOnly ? undefined : () => navigate(`/${role}/profile`)}>
          <div className="ulex-user-avatar w-8 h-8 rounded-full bg-white/20 flex items-center justify-center text-white text-xs font-700 flex-shrink-0">
            {initials}
          </div>
          <div className="flex-1 min-w-0">
            <p className="text-sm font-600 text-white truncate">{user?.name ?? "Demo User"}</p>
            <p className="text-xs text-white/50 truncate">{user?.email ?? "demo@unklab.ac.id"}</p>
          </div>
        </div>
        <button
          onClick={() => setShowLogoutConfirm(true)}
          className="mt-1 w-full flex items-center gap-2 px-3 py-2 rounded-xl text-sm text-white/50 hover:bg-white/10 hover:text-white/80 transition-colors"
        >
          <LogOut size={16} />
          Sign out
        </button>
      </div>
    </div>
  );

  return (
    <div className="ulex-app flex h-full bg-page">
      {/* Desktop sidebar */}
      <aside className="ulex-sidebar hidden min-[641px]:flex flex-col w-64 flex-shrink-0">
        <SidebarContent />
      </aside>

      {/* Mobile sidebar overlay */}
      {sidebarOpen && (
        <div className="min-[641px]:hidden fixed inset-0 z-40 flex">
          <div className="fixed inset-0 bg-black/30 backdrop-blur-sm" onClick={() => setSidebarOpen(false)} />
          <aside className="ulex-sidebar relative w-72 h-full shadow-2xl z-50 flex flex-col">
            <button
              aria-label="Close navigation menu"
              onClick={() => setSidebarOpen(false)}
              className="absolute top-4 right-4 p-2 rounded-lg text-gray-400 hover:text-gray-600"
            >
              <X size={20} />
            </button>
            <SidebarContent />
          </aside>
        </div>
      )}

      {/* Main content */}
      <div className="flex-1 flex flex-col min-w-0 overflow-hidden">
        {/* Mobile top bar */}
        <header className="ulex-mobile-bar min-[641px]:hidden flex items-center justify-between px-4 pb-3 text-white" style={{ backgroundColor: "var(--ulex-sidebar)", paddingTop: "calc(env(safe-area-inset-top) + 0.75rem)" }}>
          <button aria-label="Open navigation menu" aria-expanded={sidebarOpen} onClick={() => setSidebarOpen(true)} className="p-2 -ml-2 text-white/70 hover:text-white">
            <Menu size={22} />
          </button>
          <div className="flex items-center gap-2">
            <UniversityLogo className="h-8 w-8" />
            <span className="font-800 text-white">ULex</span>
          </div>
          <div className="ulex-user-avatar w-8 h-8 rounded-full bg-white/20 flex items-center justify-center text-white text-xs font-700">
            {initials}
          </div>
        </header>

        {/* Page content */}
        <main className="classroom-content flex-1 overflow-y-auto">
          {panelistSavedOnly && <p className="border-b border-brand-100 bg-brand-50 px-4 py-3 text-sm text-brand-800" role="status">
            Panelist demo · Saved results only. New practice and audio playback are unavailable.
            {role !== "student" && " Use a Student account to view its saved practices."}
          </p>}
          <Outlet />
        </main>
      </div>

      {/* Logout confirmation modal */}
      {showLogoutConfirm && (
        <div className="fixed inset-0 z-50 flex items-center justify-center">
          <div className="fixed inset-0 bg-black/30 backdrop-blur-sm" onClick={() => setShowLogoutConfirm(false)} />
          <div className="relative bg-white rounded-2xl shadow-2xl p-6 w-full max-w-sm mx-4">
            <div className="flex items-center gap-3 mb-4">
              <div className="w-10 h-10 rounded-full bg-red-100 flex items-center justify-center">
                <LogOut size={18} className="text-red-600" />
              </div>
              <div>
                <p className="font-700 text-gray-900">Sign out</p>
                <p className="text-sm text-gray-500">Are you sure you want to sign out?</p>
              </div>
            </div>
            <div className="flex gap-2 justify-end mt-6">
              <button
                onClick={() => setShowLogoutConfirm(false)}
                className="px-4 py-2 text-sm font-500 text-gray-600 bg-gray-100 rounded-xl hover:bg-gray-200 transition-colors"
              >
                Cancel
              </button>
              <button
                onClick={handleLogout}
                className="px-4 py-2 text-sm font-500 text-white bg-red-500 rounded-xl hover:bg-red-600 transition-colors"
              >
                Sign out
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
