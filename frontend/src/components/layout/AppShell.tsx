import { useState, type ReactNode } from "react";
import { Menu, Moon, Sun, X } from "lucide-react";
import type { EditionSummary, HealthResponse } from "../../types/api";
import type { ThemeMode } from "../../hooks/useTheme";
import { NAV_ITEMS, type NavSectionId } from "./navItems";

interface AppShellProps {
  activeSection: NavSectionId;
  onNavigate: (section: NavSectionId) => void;
  editions: EditionSummary[];
  selectedEdition: string;
  onSelectEdition: (code: string) => void;
  health: HealthResponse | null;
  theme: ThemeMode;
  onToggleTheme: () => void;
  children: ReactNode;
}

export function AppShell({
  activeSection,
  onNavigate,
  editions,
  selectedEdition,
  onSelectEdition,
  health,
  theme,
  onToggleTheme,
  children,
}: AppShellProps) {
  const [mobileNavOpen, setMobileNavOpen] = useState(false);

  const activeNav = NAV_ITEMS.find((item) => item.id === activeSection);
  const isHealthy = health?.status === "ok" && health?.database === "ok";

  const handleSelectNav = (id: NavSectionId) => {
    onNavigate(id);
    setMobileNavOpen(false);
  };

  const sidebarContent = (
    <div className="flex flex-col h-full">
      {/* Brand Wordmark */}
      <div className="px-5 py-5 border-b border-lab-border flex items-center justify-between">
        <div className="flex items-center gap-2.5">
          <div className="h-7 w-7 rounded border border-lab-gold/60 bg-lab-gold-soft flex items-center justify-center">
            <span className="font-serif text-sm font-semibold text-lab-gold">B</span>
          </div>
          <div>
            <div className="text-sm font-semibold tracking-wide text-lab-text">
              BibliaX
            </div>
            <div className="text-[10px] uppercase tracking-widest text-lab-muted">
              Text Research Lab
            </div>
          </div>
        </div>
        <button
          type="button"
          aria-label="Close navigation menu"
          onClick={() => setMobileNavOpen(false)}
          className="lg:hidden p-1 text-lab-muted hover:text-lab-text"
        >
          <X className="h-4 w-4" />
        </button>
      </div>

      {/* Primary Navigation */}
      <nav aria-label="Primary navigation" className="flex-1 px-3 py-4 space-y-1">
        {NAV_ITEMS.map((item) => {
          const Icon = item.icon;
          const isActive = activeSection === item.id;
          return (
            <button
              key={item.id}
              type="button"
              onClick={() => handleSelectNav(item.id)}
              aria-current={isActive ? "page" : undefined}
              className={`w-full flex items-center gap-3 px-3 py-2.5 rounded-md text-left transition-colors border ${
                isActive
                  ? "bg-lab-gold-soft border-lab-gold/40 text-lab-text"
                  : "border-transparent text-lab-muted hover:text-lab-text hover:bg-lab-elevated/60"
              }`}
            >
              <Icon
                className={`h-4 w-4 shrink-0 ${
                  isActive ? "text-lab-gold" : "text-lab-muted"
                }`}
              />
              <div className="min-w-0">
                <div className="text-sm font-medium leading-tight">{item.label}</div>
                <div className="text-[11px] text-lab-muted truncate mt-0.5">
                  {item.shortDesc}
                </div>
              </div>
            </button>
          );
        })}
      </nav>

      {/* Subtle Footer */}
      <div className="px-5 py-4 border-t border-lab-border text-[11px] text-lab-muted space-y-1.5">
        <div className="flex items-center justify-between">
          <span>API Status</span>
          <span className="inline-flex items-center gap-1.5 font-mono text-[10px]">
            <span
              className={`h-1.5 w-1.5 rounded-full ${
                health === null
                  ? "bg-lab-muted"
                  : isHealthy
                    ? "bg-emerald-500"
                    : "bg-amber-500"
              }`}
            />
            {health === null ? "checking" : isHealthy ? "online" : "degraded"}
          </span>
        </div>
        <div className="flex items-center justify-between text-[10px] opacity-80">
          <span>BibliaX v0.1.0</span>
          <span>M4 Research UI</span>
        </div>
      </div>
    </div>
  );

  return (
    <div className="min-h-screen flex bg-lab-bg text-lab-text">
      {/* Desktop Persistent Sidebar */}
      <aside className="hidden lg:block w-64 shrink-0 border-r border-lab-border bg-lab-surface sticky top-0 h-screen">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileNavOpen && (
        <div className="fixed inset-0 z-50 lg:hidden flex">
          <div
            className="fixed inset-0 bg-black/60"
            onClick={() => setMobileNavOpen(false)}
          />
          <aside className="relative w-64 max-w-[80vw] bg-lab-surface border-r border-lab-border h-full z-10">
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main Content Workspace */}
      <div className="flex-1 flex flex-col min-w-0">
        {/* Top Utility Header */}
        <header className="sticky top-0 z-30 h-14 border-b border-lab-border bg-lab-surface/95 backdrop-blur-sm px-4 sm:px-6 flex items-center justify-between gap-4">
          <div className="flex items-center gap-3 min-w-0">
            <button
              type="button"
              aria-label="Open navigation menu"
              onClick={() => setMobileNavOpen(true)}
              className="lg:hidden p-1.5 rounded border border-lab-border text-lab-muted hover:text-lab-text"
            >
              <Menu className="h-4 w-4" />
            </button>
            <div className="min-w-0">
              <h1 className="text-sm font-semibold text-lab-text truncate">
                {activeNav?.label}
              </h1>
              <p className="text-[11px] text-lab-muted hidden sm:block truncate">
                {activeNav?.shortDesc}
              </p>
            </div>
          </div>

          <div className="flex items-center gap-2.5 shrink-0">
            <label htmlFor="global-edition-select" className="sr-only">
              Active Bible Edition
            </label>
            <div className="flex items-center gap-2 border border-lab-border bg-lab-bg rounded px-2.5 py-1">
              <span className="text-[11px] uppercase tracking-wider text-lab-muted hidden sm:inline">
                Edition
              </span>
              <select
                id="global-edition-select"
                value={selectedEdition}
                onChange={(e) => onSelectEdition(e.target.value)}
                disabled={editions.length === 0}
                className="bg-transparent text-xs font-mono font-medium text-lab-text focus:outline-none cursor-pointer"
              >
                {editions.length === 0 ? (
                  <option value={selectedEdition}>{selectedEdition}</option>
                ) : (
                  editions.map((ed) => (
                    <option key={ed.id} value={ed.code} className="bg-lab-surface text-lab-text">
                      {ed.code} — {ed.name}
                    </option>
                  ))
                )}
              </select>
            </div>

            <button
              type="button"
              onClick={onToggleTheme}
              aria-label={`Switch to ${theme === "dark" ? "light" : "dark"} theme`}
              title={`Switch to ${theme === "dark" ? "warm light" : "dark charcoal"} theme`}
              className="inline-flex items-center gap-1.5 px-2.5 py-1.5 text-xs border border-lab-border bg-lab-bg hover:border-lab-gold/60 text-lab-muted hover:text-lab-text rounded transition-colors"
            >
              {theme === "dark" ? (
                <>
                  <Sun className="h-3.5 w-3.5 text-lab-gold" />
                  <span className="hidden md:inline">Light</span>
                </>
              ) : (
                <>
                  <Moon className="h-3.5 w-3.5 text-lab-gold" />
                  <span className="hidden md:inline">Charcoal</span>
                </>
              )}
            </button>
          </div>
        </header>

        <main className="flex-1 px-4 sm:px-6 lg:px-8 py-6 max-w-7xl w-full mx-auto">
          {children}
        </main>
      </div>
    </div>
  );
}
