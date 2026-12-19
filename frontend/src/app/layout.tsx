'use client';

import { Inter } from 'next/font/google';
import { usePathname } from 'next/navigation';
import Sidebar from '@/components/Sidebar';
import AuthGuard from '@/components/AuthGuard';
import './globals.css';

const inter = Inter({ subsets: ['latin'] });

export default function RootLayout({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  return (
    <html lang="en" className="dark">
      <body className={`${inter.className} antialiased`}>
        <AuthGuard>
          {pathname === '/auth' ? <main>{children}</main> : (
            <div className="md:flex">
              <Sidebar />
              <div className="min-w-0 flex-1">
                <div key={pathname} className="page-entry">{children}</div>
              </div>
            </div>
          )}
        </AuthGuard>
      </body>
    </html>
  );
}
