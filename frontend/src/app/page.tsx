'use client';

import Link from 'next/link';
import { useMemo } from 'react';
import { ArrowRight, Layers, ReceiptText, Sparkles, Wallet } from 'lucide-react';
import { useReport } from '@/utils/useReport';
import AnimatedNumber from '@/components/AnimatedNumber';
import SpendingCharts from '@/components/SpendingCharts';

import HistoryHeader from '@/components/HistoryHeader';
import { useDateRange } from '@/utils/useDateRange';
import { summarize, type Transaction } from '@/utils/dashboard';

const percent = new Intl.NumberFormat('en-US', { style: 'percent', maximumFractionDigits: 1, signDisplay: 'exceptZero' });

function SpendingLines() {
  return (
    <svg aria-hidden viewBox="0 0 180 90" className="pointer-events-none absolute right-0 bottom-0 w-1/2 text-mint">
      {Array.from({ length: 14 }, (_, i) => (
        <path key={i} d={`M0 95 C60 ${10 + i * 7}, 110 ${130 - i * 6}, 185 ${5 + i * 4}`}
          fill="none" stroke="currentColor" strokeWidth=".8" opacity={0.12 + i * 0.02} />
      ))}
    </svg>
  );
}

export default function Dashboard() {
  const { data, loading, error: failed, refresh } = useReport<Transaction[]>('/api/v1/transactions/');
  const dates = useDateRange('dashboard');
  const { period, selectRange } = dates;
  const { categories, spending, count, change } = useMemo(() => summarize(data ?? [], period), [data, period]);

  const metrics = [
    { label: 'Total spending', icon: Wallet, content: <AnimatedNumber value={spending} currency /> },
    { label: 'Transactions', icon: ReceiptText, content: <AnimatedNumber value={count} /> },
    { label: 'Top category', icon: Layers, content: categories[0]?.name ?? '—' },
  ];

  return (
    <main className="@container mx-auto max-w-[1500px] space-y-6 p-4 sm:p-7 xl:p-10">
      <HistoryHeader title="Dashboard" dates={dates} refresh={refresh} loading={loading} />

      {failed ? (
        <section role="alert" className="card p-8 text-center">
          <h2 className="font-semibold">Couldn’t load your transactions</h2>
          <button className="mt-3 text-sm text-mint hover:underline" onClick={refresh}>Try again</button>
        </section>
      ) : (
        <div className="space-y-5" aria-busy={loading}>
          {loading && <span role="status" className="sr-only">Loading dashboard</span>}
          <div className="grid grid-cols-2 gap-3 @2xl:grid-cols-3 @2xl:gap-5">
            {metrics.map(({ label, icon: Icon, content }, i) => (
              <section key={label} className={`card relative overflow-hidden p-4 transition motion-safe:hover:-translate-y-0.5 hover:shadow-xl @2xl:p-6
                ${i === 0 ? 'col-span-2 border-mint/20 bg-linear-to-br from-[#16352e] to-[#12201e] @2xl:col-span-1' : ''}`}>
                {i === 0 && <SpendingLines />}
                <h2 className="relative flex flex-wrap items-center gap-2.5 text-sm font-medium text-gray-300">
                  <span className="rounded-xl bg-mint/10 p-2 text-mint"><Icon size={18} /></span>
                  {label}
                </h2>
                {loading ? <div className="skeleton mt-5 h-9 w-3/5" /> : (
                  <p key={period?.dates ?? 'all'} className="relative mt-5 text-xl font-semibold tracking-tight wrap-anywhere @2xl:text-2xl @4xl:text-3xl">{content}</p>
                )}
                {i === 0 && !loading && period && spending > 0 && (
                  <p className="relative mt-2 text-xs leading-5 text-gray-300">
                    {change === null ? 'No prior spending to compare' : (
                      <>
                        <span className={change > 0 ? 'font-semibold text-red-300' : 'font-semibold text-mint'}>
                          {percent.format(change)}
                        </span> vs {period.previousDates}
                      </>
                    )}
                  </p>
                )}
              </section>
            ))}
          </div>
          <div className="grid gap-5 @4xl:grid-cols-[minmax(0,1.8fr)_minmax(300px,1fr)]">
            {loading ? ['bars', 'donut'].map(type => (
              <div key={type} className="card h-[420px] p-6">
                <div className="skeleton mb-8 h-6 w-44" />
                <div className={type === 'bars' ? 'skeleton h-72' : 'skeleton mx-auto size-44 rounded-full'} />
                {type === 'donut' && <div className="skeleton mt-6 h-24" />}
              </div>
            )) : categories.length ? <SpendingCharts categories={categories} /> : data?.length ? (
              <section className="card col-span-full px-6 py-16 text-center">
                <h2 className="text-lg font-semibold">{count ? 'No expenses to show' : 'No transactions in this range'}</h2>
                {count > 0 && <p className="mt-2 text-sm text-muted">Only positive amounts count toward spending.</p>}
                {period ? (
                  <button onClick={() => selectRange({ label: 'All time' })} className="mt-3 text-sm text-mint hover:underline">
                    Show all transactions
                  </button>
                ) : (
                  <Link href="/transactions" className="mt-3 inline-block text-sm text-mint hover:underline">View transactions</Link>
                )}
              </section>
            ) : (
              <section className="card col-span-full px-6 py-16 text-center">
                <ReceiptText className="mx-auto mb-4 text-mint" />
                <h2 className="text-lg font-semibold">No transactions yet</h2>
                <p className="mt-2 text-sm text-muted">Upload a statement to see your spending by category.</p>
                <Link href="/transactions" className="mt-6 inline-block rounded-xl bg-mint px-4 py-3 text-sm font-semibold text-canvas transition hover:brightness-110">Go to transactions</Link>
              </section>
            )}
          </div>
        </div>
      )}
      <Link href="/ai-chat" className="card group flex items-center gap-3 bg-panel/60 p-5 text-sm font-medium backdrop-blur-lg transition hover:border-mint/30 hover:bg-hover">
        <Sparkles className="shrink-0 text-mint" size={19} />
        Ask AI about your spending
        <ArrowRight className="ml-auto text-muted transition group-hover:translate-x-1 group-hover:text-mint" size={18} />
      </Link>
    </main>
  );
}
