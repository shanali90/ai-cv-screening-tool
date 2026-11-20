import React, { useState } from 'react';
import { NavLink, Outlet, useNavigate } from 'react-router-dom';
import {
  Briefcase,
  LayoutDashboard,
  Users,
  LogOut,
  Menu,
  X,
} from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { ThemeToggle } from './ThemeToggle';
import { cn } from '../lib/utils';
import { useQuery } from '@tanstack/react-query';
import { getAiHealth } from '../api/candidates';
import { getConfig } from '../api/auth';

export const Layout: React.FC = () => {
  const { user, logout } = useAuth();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [isProbingAi, setIsProbingAi] = useState(false);
  const navigate = useNavigate();

  const {
    data: aiHealth,
    isLoading: aiLoading,
    isError: aiError,
    refetch: refetchAiHealth,
  } = useQuery({
    queryKey: ['ai-health'],
    queryFn: () => getAiHealth(false),
    staleTime: 5 * 60_000,
    retry: 0,
  });

  const handleManualAiProbe = async () => {
    setIsProbingAi(true);
    try {
      await getAiHealth(true);
      await refetchAiHealth();
    } finally {
      setIsProbingAi(false);
    }
  };

  const { data: config } = useQuery({
    queryKey: ['app-config'],
    queryFn: getConfig,
    staleTime: 5 * 60_000,
  });

  const handleLogout = async () => {
    await logout();
    navigate('/login');
  };

  const navItems = [
    {
      to: '/dashboard',
      label: 'Dashboard',
      icon: LayoutDashboard,
    },
    {
      to: '/jobs',
      label: 'Jobs',
      icon: Briefcase,
    },
    {
      to: '/candidates',
      label: 'Candidates',
      icon: Users,
    },
  ];

  return (
    <div className="min-h-screen flex bg-[#FAF8F5] dark:bg-[#171614] text-[#1A1A17] dark:text-[#EAE7E1] font-sans">
      {/* Mobile Backdrop */}
      {mobileMenuOpen && (
        <div
          onClick={() => setMobileMenuOpen(false)}
          className="fixed inset-0 z-40 bg-[#171614]/40 backdrop-blur-xs lg:hidden transition-opacity duration-150"
          aria-hidden="true"
        />
      )}

      {/* Sidebar */}
      <aside
        className={cn(
          'fixed inset-y-0 left-0 z-50 w-60 bg-white dark:bg-[#1E1D1A] border-r border-[#E6E1D8] dark:border-[#2E2C28] flex flex-col justify-between transition-transform duration-150 ease-in-out lg:translate-x-0',
          mobileMenuOpen ? 'translate-x-0' : '-translate-x-full'
        )}
      >
        <div>
          {/* Logo / Wordmark with small geometric mark */}
          <div className="flex items-center justify-between h-14 px-5 border-b border-[#E6E1D8] dark:border-[#2E2C28]">
            <div className="flex items-center gap-2.5">
              <span className="w-2.5 h-2.5 bg-[#1F5D50] dark:bg-[#34A08B] rounded-[2px]" aria-hidden="true" />
              <span className="font-sans font-semibold text-base tracking-tight text-[#1A1A17] dark:text-[#EAE7E1]">
                CV Screener
              </span>
            </div>
            <button
              onClick={() => setMobileMenuOpen(false)}
              className="lg:hidden p-1.5 rounded-[6px] text-ink-muted hover:text-ink dark:text-ink-dark-muted dark:hover:text-ink-dark"
              aria-label="Close navigation"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          {/* Navigation Links */}
          <nav className="p-3 space-y-1">
            {navItems.map((item) => {
              const Icon = item.icon;
              return (
                <NavLink
                  key={item.to}
                  to={item.to}
                  onClick={() => setMobileMenuOpen(false)}
                  className={({ isActive }) =>
                    cn(
                      'flex items-center gap-2.5 px-3 py-2 rounded-[6px] text-secondary font-medium transition-colors duration-150',
                      isActive
                        ? 'bg-[#EDF5F3] text-[#1F5D50] dark:bg-[#19332D] dark:text-[#38A189] font-semibold'
                        : 'text-ink-muted hover:text-ink hover:bg-[#F4F1EA] dark:text-ink-dark-muted dark:hover:text-ink-dark dark:hover:bg-[#262420]'
                    )
                  }
                >
                  <Icon className="w-4 h-4 shrink-0" />
                  <span>{item.label}</span>
                </NavLink>
              );
            })}
          </nav>
        </div>

        {/* User profile, AI status indicator dot & Logout */}
        <div className="p-3 border-t border-[#E6E1D8] dark:border-[#2E2C28] space-y-2">
          {/* AI Status: small dot with tooltip at bottom of sidebar */}
          <div className="px-2 py-1 flex items-center justify-between text-caption text-ink-muted dark:text-ink-dark-muted">
            <div className="flex items-center gap-2">
              {aiLoading ? (
                <span className="w-2 h-2 rounded-full bg-[#9E9B93] dark:bg-[#6B6861]" title="Checking Gemini status..." />
              ) : aiHealth?.status === 'quota_fallback' ? (
                <div
                  className="flex items-center gap-1.5"
                  title={aiHealth.message || 'AI daily quota reached on primary model; running with fallback model.'}
                >
                  <span className="w-2 h-2 rounded-full bg-[#D97706]" />
                  <span className="text-[#D97706] font-medium text-[11px]">AI quota reached, using fallback model</span>
                </div>
              ) : aiError || aiHealth?.status === 'error' ? (
                <div className="flex items-center gap-1.5">
                  <span className="w-2 h-2 rounded-full bg-[#DC2626]" />
                  <span className="text-[#DC2626] dark:text-[#F87171]">AI offline</span>
                  <button
                    onClick={handleManualAiProbe}
                    disabled={isProbingAi}
                    className="ml-1 text-[10px] underline hover:text-ink dark:hover:text-ink-dark disabled:opacity-50"
                  >
                    {isProbingAi ? 'Testing...' : 'Test AI now'}
                  </button>
                </div>
              ) : (
                <div
                  className="flex items-center gap-1.5"
                  title={`Gemini ${aiHealth?.active_model || aiHealth?.model || 'operational'} (${aiHealth?.cached ? 'cached' : `${aiHealth?.latency_ms}ms`})`}
                >
                  <span className="w-2 h-2 rounded-full bg-[#1F5D50] dark:bg-[#34A08B]" />
                  <span>AI operational</span>
                  <button
                    onClick={handleManualAiProbe}
                    disabled={isProbingAi}
                    title="Run manual Gemini live probe (rate limited 1/min)"
                    className="ml-1 text-[10px] text-ink-muted hover:text-ink dark:hover:text-ink-dark underline disabled:opacity-50"
                  >
                    {isProbingAi ? 'Testing...' : 'Test AI now'}
                  </button>
                </div>
              )}
            </div>
            <ThemeToggle />
          </div>

          <div className="flex items-center justify-between p-2 rounded-[6px] bg-[#FAF8F5] dark:bg-[#262420] border border-[#E6E1D8] dark:border-[#2E2C28]">
            <div className="min-w-0 flex-1 pr-2">
              <p className="text-secondary font-medium text-ink dark:text-ink-dark truncate">
                {user?.email}
              </p>
              <p className="text-caption text-ink-muted dark:text-ink-dark-muted">Recruiter</p>
            </div>
            <button
              onClick={handleLogout}
              className="p-1.5 rounded-[4px] text-ink-muted hover:text-[#DC2626] dark:text-ink-dark-muted dark:hover:text-[#F87171] transition-colors"
              title="Sign out"
              aria-label="Sign out"
            >
              <LogOut className="w-3.5 h-3.5" />
            </button>
          </div>
        </div>
      </aside>

      {/* Main Content Area */}
      <div className="flex-1 lg:pl-60 flex flex-col min-h-screen">
        {/* Subtle mobile top bar only */}
        <header className="lg:hidden sticky top-0 z-30 h-12 bg-white/95 dark:bg-[#1E1D1A]/95 border-b border-[#E6E1D8] dark:border-[#2E2C28] flex items-center justify-between px-4">
          <div className="flex items-center gap-2">
            <span className="w-2.5 h-2.5 bg-[#1F5D50] dark:bg-[#34A08B] rounded-[2px]" />
            <span className="font-sans font-semibold text-sm text-ink dark:text-ink-dark">
              CV Screener
            </span>
          </div>
          <button
            onClick={() => setMobileMenuOpen(true)}
            className="p-1.5 rounded-[6px] text-ink-muted hover:bg-[#F4F1EA] dark:text-ink-dark-muted dark:hover:bg-[#262420]"
            aria-label="Open navigation"
          >
            <Menu className="w-4 h-4" />
          </button>
        </header>

        {/* Page Content */}
        <main className="flex-1 p-5 md:p-8 max-w-6xl w-full mx-auto">
          {config?.demo_mode && (
            <div
              data-testid="demo-data-banner"
              className="mb-5 px-3.5 py-2 rounded-[6px] bg-[#FAF8F5] dark:bg-[#201F1C] border border-[#E6E1D8] dark:border-[#2E2C28] flex items-center justify-between text-xs text-ink-muted dark:text-ink-dark-muted shadow-2xs"
            >
              <div className="flex items-center gap-2">
                <span className="w-1.5 h-1.5 rounded-full bg-[#D97706]" aria-hidden="true" />
                <span>
                  <strong className="font-semibold text-ink dark:text-ink-dark">Demo data active</strong> — Viewing pre-populated sample recruitment records.
                </span>
              </div>
              <span className="text-[11px] font-mono px-1.5 py-0.5 rounded-[4px] bg-[#F0EDE6] dark:bg-[#2B2925] text-ink-muted dark:text-ink-dark-muted">
                DEMO_MODE
              </span>
            </div>
          )}
          <Outlet />
        </main>
      </div>
    </div>
  );
};
