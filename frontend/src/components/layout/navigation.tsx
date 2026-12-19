'use client';

import * as React from 'react';
import Link from 'next/link';
import { usePathname } from 'next/navigation';
import { cn } from '@/lib/utils';
import { Button } from '@/components/ui/button';
import { Separator } from '@/components/ui/separator';
import { ScrollArea } from '@/components/ui/scroll-area';
import {
  LayoutDashboard,
  FolderKanban,
  Bot,
  Cpu,
  Code,
  BookOpen,
  Search,
  BarChart,
  FileText,
  Settings,
  Menu,
  ChevronLeft,
  Sun,
  Moon,
  Monitor,
  Activity,
  Brain,
  FileSearch,
} from 'lucide-react';
import { useTheme } from '@/components/providers/theme-provider';
import { useLocale } from '@/components/providers/locale-provider';
import { useAuth } from '@/components/providers/auth-provider';

const navigation = [
  { name: 'nav.dashboard', href: '/', icon: LayoutDashboard },
  { name: 'nav.projects', href: '/projects', icon: FolderKanban },
  { name: 'nav.agents', href: '/agents', icon: Bot },
  { name: 'nav.runs', href: '/runs', icon: Activity },
  { name: 'nav.models', href: '/models', icon: Cpu },
  { name: 'nav.skills', href: '/skills', icon: Code },
  { name: 'nav.dictionary', href: '/dictionary', icon: BookOpen },
  { name: 'nav.knowledge', href: '/knowledge', icon: Brain },
  { name: 'nav.search', href: '/search', icon: Search },
  { name: 'nav.analytics', href: '/analytics', icon: BarChart },
  { name: 'nav.audit', href: '/audit', icon: FileText },
  { name: 'nav.assessments', href: '/assessments', icon: FileSearch },
  { name: 'nav.settings', href: '/settings', icon: Settings },
];

export function Navigation() {
  const pathname = usePathname();
  const { theme, setTheme, resolvedTheme } = useTheme();
  const { locale, setLocale, locales } = useLocale();
  const { user, isAuthenticated } = useAuth();
  const [collapsed, setCollapsed] = React.useState(false);
  const [mobileOpen, setMobileOpen] = React.useState(false);

  const toggleTheme = () => {
    if (theme === 'system') {
      setTheme(resolvedTheme === 'dark' ? 'light' : 'dark');
    } else {
      setTheme(theme === 'dark' ? 'light' : 'dark');
    }
  };

  const themeIcon = theme === 'system' ? Monitor : theme === 'dark' ? Moon : Sun;

  return (
    <>
      <button
        className="lg:hidden fixed top-4 left-4 z-50 p-2 rounded-md bg-background border"
        onClick={() => setMobileOpen(true)}
        aria-label="Open menu"
      >
        <Menu className="h-5 w-5" />
      </button>

      {mobileOpen && (
        <div
          className="fixed inset-0 z-40 bg-black/50 lg:hidden"
          onClick={() => setMobileOpen(false)}
          aria-hidden="true"
        />
      )}

      <aside
        className={cn(
          'fixed left-0 top-0 z-30 h-screen border-r bg-card transition-all duration-200 flex flex-col',
          collapsed ? 'w-16' : 'w-64',
          mobileOpen ? 'translate-x-0' : '-translate-x-full lg:translate-x-0'
        )}
      >
        <div className="flex h-16 items-center justify-between px-4 border-b">
          {!collapsed && (
            <Link href="/" className="font-mono text-xl font-bold text-primary">
              REGIS
            </Link>
          )}
          <button
            onClick={() => setCollapsed(!collapsed)}
            className="p-1 rounded-md hover:bg-accent transition-colors"
            aria-label={collapsed ? 'Expand sidebar' : 'Collapse sidebar'}
          >
            {collapsed ? <ChevronLeft className="h-5 w-5 rotate-180" /> : <ChevronLeft className="h-5 w-5" />}
          </button>
        </div>

        <nav className="flex-1 overflow-y-auto p-3" role="navigation" aria-label="Main navigation">
          <ScrollArea className="h-full">
            <ul className="space-y-1" role="list">
              {navigation.map((item) => {
                const isActive = pathname === item.href || (item.href !== '/' && pathname.startsWith(item.href));
                return (
                  <li key={item.name}>
                    <Link
                      href={item.href}
                      className={cn(
                        'flex items-center gap-3 rounded-md px-3 py-2 text-sm font-medium transition-colors',
                        isActive
                          ? 'bg-primary text-primary-foreground'
                          : 'text-muted-foreground hover:bg-accent hover:text-accent-foreground',
                        collapsed && 'justify-center'
                      )}
                      aria-current={isActive ? 'page' : undefined}
                    >
                      <item.icon className="h-5 w-5 flex-shrink-0" aria-hidden="true" />
                      {!collapsed && <span>{item.name}</span>}
                    </Link>
                  </li>
                );
              })}
            </ul>
          </ScrollArea>
        </nav>

        <div className="border-t p-3 space-y-2">
          <div className="flex items-center gap-2">
            <button
              onClick={toggleTheme}
              className="flex-1 flex items-center gap-2 rounded-md px-3 py-2 text-sm font-medium text-muted-foreground hover:bg-accent hover:text-accent-foreground transition-colors"
            >
              {theme === 'system' ? (
                <Monitor className="h-4 w-4" />
              ) : theme === 'dark' ? (
                <Moon className="h-4 w-4" />
              ) : (
                <Sun className="h-4 w-4" />
              )}
              {!collapsed && <span>Theme</span>}
            </button>
          </div>
          <div className="flex items-center gap-2">
            <select
              value={locale}
              onChange={(e) => setLocale(e.target.value as 'en' | 'fa')}
              className="flex-1 rounded-md border border-input bg-background px-2 py-1.5 text-sm"
              aria-label="Language"
            >
              {locales.map((l) => (
                <option key={l} value={l}>
                  {l === 'en' ? 'English' : 'فارسی'}
                </option>
              ))}
            </select>
          </div>
          {user && !collapsed && (
            <div className="flex items-center gap-3 px-2 py-2">
              <div className="h-8 w-8 rounded-full bg-primary flex items-center justify-center text-primary-foreground text-sm font-medium">
                {user.name.charAt(0).toUpperCase()}
              </div>
              <div className="flex-1 min-w-0">
                <p className="text-sm font-medium truncate">{user.name}</p>
                <p className="text-xs text-muted-foreground truncate">{user.email}</p>
              </div>
            </div>
          )}
        </div>
      </aside>
    </>
  );
}