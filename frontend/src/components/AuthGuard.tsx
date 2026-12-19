// frontend/src/components/AuthGuard.tsx
'use client';
import { useEffect, useSyncExternalStore } from 'react';
import { useRouter, usePathname } from 'next/navigation';
import { useAuthStore } from '@/store/useAuthStore';
import { RefreshCw } from 'lucide-react';

const subscribe = () => () => {};

export default function AuthGuard({ children }: { children: React.ReactNode }) {
  const router = useRouter();
  const pathname = usePathname();
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
  // Render the same pending state during SSR and the first hydration pass.
  const hydrated = useSyncExternalStore(subscribe, () => true, () => false);

  useEffect(() => {
    if (hydrated && pathname !== '/auth' && !isAuthenticated) router.replace('/auth');
  }, [hydrated, isAuthenticated, pathname, router]);

  // If on /auth, render children directly without sidebar offset
  if (pathname === '/auth') {
    return <>{children}</>;
  }

  // Show brief loading spinner while validating auth state
  if (!hydrated || !isAuthenticated) {
    return (
      <div className="flex items-center justify-center h-screen bg-canvas text-muted">
        <RefreshCw className="animate-spin h-8 w-8 mr-3 text-emerald-400" />
        <span>Authenticating session...</span>
      </div>
    );
  }

  return <>{children}</>;
}
