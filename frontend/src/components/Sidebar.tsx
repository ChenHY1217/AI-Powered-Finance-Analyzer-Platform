'use client';

import Brand from './Brand';
import Link from 'next/link';
import { usePathname, useRouter } from 'next/navigation';
import { useEffect, useRef, useState } from 'react';
import {
  LayoutDashboard, LogOut, Menu, PanelLeftClose,
  PanelLeftOpen, ReceiptText, Sparkles, TrendingUp, X,
} from 'lucide-react';
import { useAuthStore } from '@/store/useAuthStore';

const links = [
  { name: 'Dashboard', href: '/', icon: LayoutDashboard },
  { name: 'Transactions', href: '/transactions', icon: ReceiptText },
  { name: 'Forecasting', href: '/forecasting', icon: TrendingUp },
  { name: 'AI Assistant', href: '/ai-chat', icon: Sparkles },
];
const preference = 'financeai.sidebar.collapsed';

function Navigation({ compact = false, close }: { compact?: boolean; close?: () => void }) {
  const pathname = usePathname();
  const router = useRouter();
  const { email, logout } = useAuthStore();

  return (
    <>
      <nav aria-label="Main" className="mt-8 space-y-1.5">
        {links.map(({ name, href, icon: Icon }) => (
          <Link key={href} href={href} onNavigate={close}
            aria-current={pathname === href ? 'page' : undefined}
            aria-label={name} title={compact ? name : undefined}
            className={`flex h-11 items-center gap-3 rounded-xl text-sm font-medium transition-colors
              ${compact ? 'justify-center' : 'px-3.5'}
              ${pathname === href ? 'bg-accent/12 text-mint' : 'text-muted hover:bg-hover hover:text-ink'}`}>
            <Icon size={19} />
            {!compact && name}
          </Link>
        ))}
      </nav>
      <div className="mt-auto pt-8">
        <div className="flex items-center justify-center gap-2.5 border-t border-line pt-4">
          {!compact && <>
            <span className="grid size-9 shrink-0 place-items-center rounded-full bg-mint/10 font-semibold text-mint">
              {email?.[0]?.toUpperCase() || 'A'}
            </span>
            <span className="min-w-0 flex-1 text-sm font-medium">Account
              <span className="block truncate text-xs font-normal text-muted" title={email ?? undefined}>{email}</span>
            </span>
          </>}
          <button title="Sign out" aria-label="Sign out" className="icon-button hover:text-danger"
            onClick={() => { logout(); router.push('/auth'); }}>
            <LogOut size={18} />
          </button>
        </div>
      </div>
    </>
  );
}

export default function Sidebar() {
  const [collapsed, setCollapsed] = useState(() =>
    typeof window !== 'undefined' && localStorage.getItem(preference) === 'true'
  );
  const drawer = useRef<HTMLDialogElement>(null);
  const label = collapsed ? 'Expand sidebar' : 'Collapse sidebar';
  const pathname = usePathname();

  useEffect(() => {
    const desktop = window.matchMedia('(min-width: 48rem)');
    const close = () => drawer.current?.close();
    close();
    desktop.addEventListener('change', close);
    return () => desktop.removeEventListener('change', close);
  }, [pathname]);

  return (
    <>
      <aside className={`sticky top-0 hidden h-dvh shrink-0 flex-col overflow-x-hidden overflow-y-auto border-r border-line bg-rail/90 py-5 backdrop-blur-xl transition-[width] duration-250 md:flex ${collapsed ? 'w-18 px-3' : 'w-64 px-4'}`}>
        <div className="flex items-center justify-between">
          {!collapsed && <Brand />}
          <button className="icon-button mx-auto last:ml-auto last:mr-0" title={label} aria-label={label}
            aria-expanded={!collapsed} onClick={() => {
              setCollapsed(!collapsed);
              localStorage.setItem(preference, String(!collapsed));
            }}>
            {collapsed ? <PanelLeftOpen size={20} /> : <PanelLeftClose size={20} />}
          </button>
        </div>
        <Navigation compact={collapsed} />
      </aside>
      <header className="sticky top-0 z-20 flex items-center justify-between border-b border-line bg-rail/85 px-4 py-3 backdrop-blur-xl md:hidden">
        <Brand />
        <button className="icon-button" aria-label="Open navigation" onClick={() => drawer.current?.showModal()}>
          <Menu size={21} />
        </button>
      </header>
      <dialog ref={drawer} aria-label="Navigation" className="drawer m-0 h-dvh max-h-none w-72 bg-rail text-ink backdrop:bg-black/60 backdrop:backdrop-blur-sm"
        onClick={event => { if (event.target === event.currentTarget) drawer.current?.close(); }}>
        <div className="flex min-h-full flex-col p-5">
          <div className="flex items-center justify-between">
            <Brand />
            <button className="icon-button" aria-label="Close navigation" onClick={() => drawer.current?.close()}><X /></button>
          </div>
          <Navigation close={() => drawer.current?.close()} />
        </div>
      </dialog>
    </>
  );
}
