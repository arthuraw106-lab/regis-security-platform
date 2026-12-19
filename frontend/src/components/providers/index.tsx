'use client';

import { QueryClient, QueryClientProvider } from '@tanstack/react-query';
import { ReactQueryDevtools } from '@tanstack/react-query-devtools';
import { useState, useEffect } from 'react';
import { Toaster } from '@/components/ui/toaster';
import { ThemeProvider } from '@/components/providers/theme-provider';
import { LocaleProvider } from '@/components/providers/locale-provider';
import { RealtimeProvider } from '@/components/providers/realtime-provider';
import { AuthProvider } from '@/components/providers/auth-provider';
import { ProjectProvider } from '@/components/providers/project-provider';

export function Providers({ children }: { children: React.ReactNode }) {
  const [queryClient] = useState(
    () =>
      new QueryClient({
        defaultOptions: {
          queries: {
            staleTime: 30_000,
            retry: 1,
            refetchOnWindowFocus: false,
          },
        },
      })
  );

  return (
    <QueryClientProvider client={queryClient}>
      <ThemeProvider attribute="class" defaultTheme="dark" enableSystem>
        <LocaleProvider defaultLocale="en" locales={['en', 'fa']}>
          <AuthProvider>
            <ProjectProvider>
              <RealtimeProvider>
                {children}
                <Toaster />
                <ReactQueryDevtools initialIsOpen={false} />
              </RealtimeProvider>
            </ProjectProvider>
          </AuthProvider>
        </LocaleProvider>
      </ThemeProvider>
    </QueryClientProvider>
  );
}