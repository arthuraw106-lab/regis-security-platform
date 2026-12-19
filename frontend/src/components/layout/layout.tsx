'use client';

import * as React from 'react';
import { Navigation } from '@/components/layout/navigation';
import { cn } from '@/lib/utils';

export function Layout({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex h-screen bg-background font-sans antialiased">
      <Navigation />
      <main
        className={cn(
          'flex-1 overflow-auto transition-all duration-200',
          'lg:ml-64'
        )}
      >
        <div className="p-4 lg:p-6">
          {children}
        </div>
      </main>
    </div>
  );
}