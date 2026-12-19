import { useEffect, useMemo, useState } from 'react';
import { dateInput, periodFor, readRange, type Range } from './dashboard';

export function useDateRange(page: 'dashboard' | 'transactions') {
  const preference = `financeai.${page}.range`;
  const [range, setRange] = useState(() => readRange(typeof window === 'undefined' ? null : localStorage.getItem(preference)));
  const [today, setToday] = useState(() => dateInput(new Date()));
  const period = useMemo(() => periodFor(range, today), [range, today]);

  function selectRange(next: Range) {
    setRange(next);
    localStorage.setItem(preference, JSON.stringify(next));
  }

  useEffect(() => {
    const midnight = new Date();
    midnight.setHours(24, 0, 0, 0);
    const timer = setTimeout(() => setToday(dateInput(new Date())), midnight.getTime() - Date.now());
    return () => clearTimeout(timer);
  }, [today]);

  return { range, today, period, selectRange };
}
