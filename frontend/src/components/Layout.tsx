import React from 'react';
import {
  Activity,
  LayoutDashboard,
  Mic,
  ShieldAlert,
  Sliders,
  Stethoscope,
} from 'lucide-react';

export type NavRoute = 'dashboard' | 'new' | 'review' | 'settings';

interface LayoutProps {
  activeRoute: NavRoute;
  onNavigate: (route: NavRoute) => void;
  children: React.ReactNode;
}

export const Layout: React.FC<LayoutProps> = ({ activeRoute, onNavigate, children }) => {
  const navItems: Array<{ id: NavRoute; label: string; icon: React.ReactNode }> = [
    { id: 'dashboard', label: 'OPD Dashboard', icon: <LayoutDashboard className="h-4 w-4" /> },
    { id: 'new', label: 'New Consultation', icon: <Mic className="h-4 w-4" /> },
    { id: 'settings', label: 'System & Evaluation', icon: <Sliders className="h-4 w-4" /> },
  ];

  return (
    <div className="min-h-screen flex flex-col bg-slate-50 text-slate-900">
      {/* Top Clinical Header */}
      <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
        <div className="mx-auto flex h-15 max-w-[1600px] items-center justify-between px-4 sm:px-6">
          <button
            onClick={() => onNavigate('dashboard')}
            className="flex items-center gap-2.5 text-left focus:outline-none"
          >
            <div className="flex h-9 w-9 items-center justify-center rounded-lg bg-teal-700 text-white shadow-xs">
              <Stethoscope className="h-5 w-5" />
            </div>
            <div>
              <div className="flex items-center gap-2">
                <span className="text-base font-bold tracking-tight text-slate-900">
                  VaaniVeda
                </span>
                <span className="rounded bg-teal-50 px-1.5 py-0.5 text-[10px] font-semibold uppercase tracking-wider text-teal-700 border border-teal-200">
                  Hinglish OPD Scribe
                </span>
              </div>
              <p className="text-[11px] text-slate-500">
                Evidence-Linked Ambient Clinical Documentation
              </p>
            </div>
          </button>

          <nav className="flex items-center gap-1">
            {navItems.map((item) => {
              const isActive = activeRoute === item.id;
              return (
                <button
                  key={item.id}
                  onClick={() => onNavigate(item.id)}
                  className={`inline-flex items-center gap-2 rounded-lg px-3.5 py-2 text-sm font-medium transition-colors ${
                    isActive
                      ? 'bg-teal-50 text-teal-800 border border-teal-200'
                      : 'text-slate-600 hover:bg-slate-100 hover:text-slate-900'
                  }`}
                >
                  {item.icon}
                  <span className="hidden sm:inline">{item.label}</span>
                </button>
              );
            })}
          </nav>

          <div className="hidden md:flex items-center gap-2 text-xs text-slate-500">
            <Activity className="h-3.5 w-3.5 text-emerald-600" />
            <span>OPD Ready</span>
          </div>
        </div>

        {/* Clinical Safety Disclaimer Strip */}
        <div className="border-t border-amber-200/80 bg-amber-50/90 px-4 py-1.5 text-center text-[11px] text-amber-900">
          <span className="inline-flex items-center gap-1.5 font-medium">
            <ShieldAlert className="h-3.5 w-3.5 shrink-0 text-amber-700" />
            Clinical Safety Notice: AI-assisted documentation only — never an autonomous diagnostic or prescribing tool. Every clinical note requires verification and explicit approval by a qualified doctor.
          </span>
        </div>
      </header>

      <main className="mx-auto w-full max-w-[1600px] flex-1 px-4 py-5 sm:px-6">{children}</main>
    </div>
  );
};
