import { RefreshCw } from 'lucide-react';
import DateFilter from './DateFilter';
import type { useDateRange } from '@/utils/useDateRange';

export default function HistoryHeader({ title, dates, refresh, loading }: {
  title: string;
  dates: ReturnType<typeof useDateRange>;
  refresh: () => void;
  loading: boolean;
}) {
  const { range, today, period, selectRange } = dates;
  return (
    <header className="flex flex-wrap items-center justify-between gap-4 pb-1">
      <div>
        <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">{title}</h1>
        <p className="mt-1.5 text-sm text-muted" aria-live="polite">{period?.dates ?? 'All transactions'}</p>
      </div>
      <div className="flex w-full items-center gap-2 @2xl:w-auto">
        <DateFilter range={range} today={today} onChange={selectRange} />
        <button onClick={refresh} disabled={loading} aria-label={`Refresh ${title}`}
          className="flex items-center gap-2 rounded-xl border border-line bg-panel/75 p-3 text-sm font-medium shadow-sm backdrop-blur-md transition hover:bg-hover active:scale-95 disabled:opacity-60 sm:px-4">
          <RefreshCw size={16} className={loading ? 'animate-spin' : ''} />
          <span className="hidden sm:inline">Refresh</span>
        </button>
      </div>
    </header>
  );
}
