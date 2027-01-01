import React, { useState } from "react";
import { NavLink, useNavigate } from "react-router-dom";
import {
  Activity,
  ClipboardCheck,
  Download,
  FileText,
  Home,
  Lock,
  Menu,
  Plug,
  Server,
  Settings,
  Stethoscope,
  UserCheck,
  X,
} from "lucide-react";
import { useSessionStore } from "@/stores/sessionStore";
import { ResearchBadge } from "@/components/ResearchBadge";
import { ConnectionStatusPill } from "@/components/ConnectionStatusPill";

interface AppShellProps {
  children: React.ReactNode;
  onEndSession?: () => void;
  onFocusObservations?: () => void;
}

export const AppShell: React.FC<AppShellProps> = ({
  children,
  onEndSession,
  onFocusObservations,
}) => {
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const sessionId = useSessionStore((s) => s.sessionId);
  const latestTurn = useSessionStore((s) => s.latestTurn);
  const navigate = useNavigate();

  const consultationPath = sessionId ? `/consultation/${encodeURIComponent(sessionId)}` : "/consultation";
  const assessmentPath = sessionId ? `/assessment/${encodeURIComponent(sessionId)}` : null;

  const linkClass = ({ isActive }: { isActive: boolean }) =>
    `flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm font-medium transition ${
      isActive
        ? "bg-[#E1EFF8] text-[#183247] border border-[#65B6DF]/55 font-semibold"
        : "text-[#183247] hover:bg-[#F7FBFF] border border-transparent"
    }`;

  return (
    <div className="min-h-screen bg-[#F7FBFF] text-[#183247] flex flex-col">
      {/* Skip-to-main accessibility landmark */}
      <a
        href="#main-content"
        className="sr-only focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50 focus:rounded-lg focus:bg-[#216690] focus:px-4 focus:py-2 focus:text-white"
      >
        Skip to consultation workspace
      </a>

      {/* Clean Top Hospital Bar */}
      <header className="sticky top-0 z-30 border-b border-[#DCE8F0] bg-white">
        <div className="mx-auto flex max-w-[1640px] items-center justify-between gap-3 px-4 py-2.5">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
              className="rounded-lg p-1.5 text-[#183247] hover:bg-[#E1EFF8] lg:hidden"
              aria-label="Toggle navigation menu"
              aria-expanded={mobileMenuOpen}
              aria-controls="primary-navigation"
            >
              {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
            <NavLink to="/" className="flex items-center gap-2.5">
              <div className="flex h-8 w-8 items-center justify-center rounded-xl bg-[#216690] text-white shadow-xs">
                <Stethoscope className="h-4.5 w-4.5" aria-hidden="true" />
              </div>
              <div>
                <span className="text-base font-bold tracking-tight text-[#183247]">SympAkin</span>
                <span className="ml-2 hidden sm:inline text-xs font-medium text-[#516575]">
                  Virtual Consultation Research Suite
                </span>
              </div>
            </NavLink>
          </div>

          <div className="hidden md:block">
            <ResearchBadge />
          </div>

          <div className="flex items-center gap-2 text-xs">
            <ConnectionStatusPill />
            {sessionId && (
              <span className="rounded-full border border-[#DCE8F0] bg-[#F7FBFF] px-2.5 py-1 font-mono text-[#183247]">
                Rev {latestTurn?.revision ?? 1} · Confirmed {latestTurn?.confirmed_evidence_count ?? 0}
              </span>
            )}
          </div>
        </div>
      </header>

      <div className="mx-auto flex w-full max-w-[1640px] flex-1 gap-4 px-3 py-3 lg:px-4">
        {/* Compact Left Navigation (~210px on desktop, slide-over drawer on mobile) */}
        <aside
          id="primary-navigation"
          aria-label="Primary navigation"
          className={`${
            mobileMenuOpen ? "fixed inset-y-14 left-2 z-40 w-64 shadow-xl" : "hidden"
          } max-lg:max-h-[calc(100dvh-4rem)] max-lg:overflow-y-auto lg:static lg:block lg:w-[196px] lg:shrink-0 rounded-xl border border-[#DCE8F0] bg-white p-2.5`}
        >
          <nav className="flex flex-col gap-1">
            <NavLink to="/" end className={linkClass} onClick={() => setMobileMenuOpen(false)}>
              <Home className="h-4 w-4 text-[#226087]" />
              <span>Reception</span>
            </NavLink>
            <NavLink to={consultationPath} className={linkClass} onClick={() => setMobileMenuOpen(false)}>
              <Activity className="h-4 w-4 text-[#226087]" />
              <span>Consultation Room</span>
            </NavLink>
            <NavLink to="/body-map" className={linkClass} onClick={() => setMobileMenuOpen(false)}>
              <UserCheck className="h-4 w-4 text-[#226087]" />
              <span>3D Body Map</span>
            </NavLink>
            {onFocusObservations && (
              <button
                type="button"
                onClick={() => {
                  onFocusObservations();
                  setMobileMenuOpen(false);
                }}
                className="flex items-center gap-2.5 rounded-xl px-3 py-2 text-left text-sm font-medium text-[#183247] hover:bg-[#F7FBFF]"
              >
                <ClipboardCheck className="h-4 w-4 text-[#1E6B52]" />
                <span>Confirmed Notes ({latestTurn?.confirmed_evidence_count ?? 0})</span>
              </button>
            )}
            {assessmentPath ? (
              <NavLink to={assessmentPath} className={linkClass} onClick={() => setMobileMenuOpen(false)}>
                <FileText className="h-4 w-4 text-[#226087]" />
                <span>Assessment Summary</span>
              </NavLink>
            ) : (
              <span className="flex items-center gap-2.5 rounded-xl px-3 py-2 text-sm font-medium text-[#516575] cursor-not-allowed">
                <FileText className="h-4 w-4" />
                <span>Assessment Summary</span>
              </span>
            )}
            <hr className="my-2 border-[#DCE8F0]" />
            <NavLink to="/downloads" className={linkClass} onClick={() => setMobileMenuOpen(false)}>
              <Download className="h-4 w-4 text-[#226087]" />
              <span>Downloads</span>
            </NavLink>
            <NavLink to="/connect" className={linkClass} onClick={() => setMobileMenuOpen(false)}>
              <Plug className="h-4 w-4 text-[#226087]" />
              <span>Connect Engine</span>
            </NavLink>
            <NavLink to="/settings" className={linkClass} onClick={() => setMobileMenuOpen(false)}>
              <Settings className="h-4 w-4 text-[#516575]" />
              <span>Settings</span>
            </NavLink>
            <NavLink to="/privacy" className={linkClass} onClick={() => setMobileMenuOpen(false)}>
              <Lock className="h-4 w-4 text-[#516575]" />
              <span>Local Privacy</span>
            </NavLink>
            <NavLink to="/system" className={linkClass} onClick={() => setMobileMenuOpen(false)}>
              <Server className="h-4 w-4 text-[#516575]" />
              <span>System Status</span>
            </NavLink>

            {sessionId && (
              <div className="mt-4 pt-3 border-t border-[#DCE8F0]">
                <button
                  type="button"
                  onClick={() => {
                    if (onEndSession) {
                      onEndSession();
                    } else {
                      navigate("/");
                    }
                    setMobileMenuOpen(false);
                  }}
                  className="w-full rounded-xl border border-[#FECDCA] bg-[#FEF3F2] px-3 py-2 text-xs font-semibold text-[#B42318] hover:bg-[#FEE4E2]"
                >
                  End Consultation Session
                </button>
              </div>
            )}
          </nav>
        </aside>

        <main id="main-content" className="min-w-0 flex-1">
          {children}
        </main>
      </div>
    </div>
  );
};
