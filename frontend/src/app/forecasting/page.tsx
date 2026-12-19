'use client';

import Link from 'next/link';
import { isAxiosError } from 'axios';
import { CalendarDays, ChartSpline, TrendingUp } from 'lucide-react';
import { Area, AreaChart, CartesianGrid, ResponsiveContainer, Tooltip, XAxis, YAxis } from 'recharts';
import AnimatedNumber, { money } from '@/components/AnimatedNumber';
import { useReport } from '@/utils/useReport';

interface Point { date: string; amount: number }
interface Forecast {
  historical: Point[];
  forecast: Point[];
  metrics: { historical_average_daily: number; predicted_cumulative_next_month: number };
}

const day = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', timeZone: 'UTC' });
const compact = new Intl.NumberFormat('en-US', { notation: 'compact', style: 'currency', currency: 'USD' });

function Projection({ data }: { data: Forecast }) {
  const timeline = [
    ...data.historical.map(point => ({ date: point.date, actual: point.amount })),
    ...data.forecast.map(point => ({ date: point.date, projected: point.amount })),
  ];
  return (
    <>
      <div className="grid gap-5 @xl:grid-cols-2">
        <section className="card p-6">
          <h2 className="flex items-center gap-3 text-sm text-gray-300"><CalendarDays size={19} className="text-mint" />Average per spending day</h2>
          <p className="mt-4 text-3xl font-semibold tracking-tight wrap-anywhere"><AnimatedNumber value={data.metrics.historical_average_daily} currency /></p>
        </section>
        <section className="card border-mint/20 bg-linear-to-br from-[#16352e] to-[#12201e] p-6">
          <h2 className="flex items-center gap-3 text-sm text-gray-300"><TrendingUp size={19} className="text-mint" />Projected total · Next 30 days</h2>
          <p className="mt-4 text-3xl font-semibold tracking-tight wrap-anywhere"><AnimatedNumber value={data.metrics.predicted_cumulative_next_month} currency /></p>
        </section>
      </div>
      <section className="card p-4 sm:p-6">
        <div className="mb-8 flex flex-wrap items-center justify-between gap-4">
          <h2 className="text-lg font-semibold">Daily spending</h2>
          <div className="flex items-center gap-2 text-xs text-gray-300">
            <span className="w-5 border-t-2 border-mint" />Historical
            <span className="ml-3 w-5 border-t-2 border-dashed border-sky-300" />Projected
          </div>
        </div>
        <div className="h-72 sm:h-96">
          <ResponsiveContainer width="100%" height="100%">
            <AreaChart data={timeline} margin={{ right: 12, top: 8 }}>
              <defs>
                <linearGradient id="actual-fill" x1="0" x2="0" y1="0" y2="1">
                  <stop stopColor="#34d399" stopOpacity={0.32} />
                  <stop offset="1" stopColor="#34d399" stopOpacity={0} />
                </linearGradient>
              </defs>
              <CartesianGrid vertical={false} strokeDasharray="4 5" stroke="#34383f" />
              <XAxis dataKey="date" tickFormatter={value => day.format(new Date(value))} minTickGap={24}
                stroke="#adb4be" fontSize={11} axisLine={false} tickLine={false} tickMargin={10} />
              <YAxis tickFormatter={compact.format} width={52} stroke="#adb4be" fontSize={11} axisLine={false} tickLine={false} />
              <Tooltip formatter={value => money(Number(value))} itemStyle={{ color: '#f3f4f6' }}
                contentStyle={{ background: '#111316ef', border: '1px solid #363c43', borderRadius: 12, fontSize: 13 }} />
              <Area dataKey="actual" name="Historical" stroke="#34d399" fill="url(#actual-fill)" strokeWidth={2} dot={false} animationDuration={600} />
              <Area dataKey="projected" name="Projected" stroke="#7dd3fc" strokeDasharray="5 5" fill="#7dd3fc" fillOpacity={0.08} strokeWidth={2} dot={false} animationDuration={600} />
            </AreaChart>
          </ResponsiveContainer>
        </div>
        <p className="mt-5 text-xs text-muted">The dashed line estimates future spending based on your transaction history.</p>
      </section>
    </>
  );
}

export default function ForecastingView() {
  const { data, loading, error, refresh } = useReport<Forecast>('/api/v1/analytics/forecast');
  const needsHistory = isAxiosError(error) && error.response?.status === 400;
  return (
    <main className="@container mx-auto max-w-[1500px] space-y-6 p-4 sm:p-7 xl:p-10">
      <header>
        <h1 className="text-2xl font-semibold tracking-tight sm:text-3xl">Forecasting</h1>
        <p className="mt-1.5 text-sm text-muted">Your spending history and 30-day outlook</p>
      </header>
      {loading ? (
        <div role="status" aria-label="Loading forecast" className="space-y-5">
          <div className="grid gap-5 @xl:grid-cols-2"><div className="skeleton h-32" /><div className="skeleton h-32" /></div>
          <div className="skeleton h-96" />
        </div>
      ) : data && !error ? <Projection data={data} /> : (
        <section className="card px-5 py-16 text-center">
          <ChartSpline className="mx-auto mb-5 text-mint" size={36} />
          <h2 className="text-xl font-semibold">{needsHistory ? 'Your forecast needs more history' : 'Couldn’t load your forecast'}</h2>
          {needsHistory && <p className="mt-2 text-sm text-muted">Import expenses from at least five different days to see a forecast.</p>}
          <div className="mt-6 flex flex-wrap justify-center gap-4">
            {needsHistory && <Link className="primary" href="/transactions">Go to transactions</Link>}
            <button onClick={refresh} className="rounded-xl border border-line px-4 py-3 text-sm hover:bg-hover">Try again</button>
          </div>
        </section>
      )}
    </main>
  );
}
