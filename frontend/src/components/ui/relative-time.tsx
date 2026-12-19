'use client';

import { useEffect, useState } from 'react';

interface RelativeTimeProps {
  date: string | Date;
  locale?: 'en' | 'fa';
  className?: string;
  showTimeOnly?: boolean;
}

export function RelativeTime({ date, locale = 'en', className, showTimeOnly = false }: RelativeTimeProps) {
  const [relativeTime, setRelativeTime] = useState<string>('');
  const [mounted, setMounted] = useState(false);

  useEffect(() => {
    setMounted(true);
    const update = () => {
      const d = new Date(date);
      const now = new Date();
      const diff = now.getTime() - d.getTime();

      if (showTimeOnly) {
        setRelativeTime(d.toLocaleTimeString(locale === 'fa' ? 'fa-IR' : 'en-US', {
          hour: '2-digit',
          minute: '2-digit',
          second: '2-digit',
        }));
        return;
      }

      if (diff < 60000) {
        setRelativeTime(locale === 'fa' ? 'همین الان' : 'just now');
      } else if (diff < 3600000) {
        const mins = Math.floor(diff / 60000);
        setRelativeTime(locale === 'fa' ? `${mins} دقیقه پیش` : `${mins}m ago`);
      } else if (diff < 86400000) {
        const hours = Math.floor(diff / 3600000);
        setRelativeTime(locale === 'fa' ? `${hours} ساعت پیش` : `${hours}h ago`);
      } else if (diff < 604800000) {
        const days = Math.floor(diff / 86400000);
        setRelativeTime(locale === 'fa' ? `${days} روز پیش` : `${days}d ago`);
      } else {
        const d = new Date(date);
        setRelativeTime(d.toLocaleDateString(locale === 'fa' ? 'fa-IR' : 'en-US', {
          year: 'numeric',
          month: 'short',
          day: 'numeric',
          hour: '2-digit',
          minute: '2-digit',
        }));
      }
    };
    update();
    const interval = setInterval(update, 60000);
    return () => clearInterval(interval);
  }, [date, locale, showTimeOnly]);

  if (!mounted) {
    return <span className={className} data-relative-time={new Date(date).toISOString()} />;
  }

  return <span className={className}>{relativeTime}</span>;
}