export const presets = ['Last 7 days', 'Last 30 days', 'Last 90 days', 'This month', 'This year', 'All time'] as const;
export type Range = { label: typeof presets[number] } | { label: 'Custom range'; from: string; to: string };
export type Transaction = { amount: number | string; category: string; timestamp: string };
const day = 86400000;

// Encode local calendar dates as UTC midnights so DST never changes the day count.
function calendarDay(date: Date) {
  return Date.UTC(date.getFullYear(), date.getMonth(), date.getDate());
}

export function dateInput(date: Date) {
  return new Date(calendarDay(date)).toISOString().slice(0, 10);
}

function validDate(value: unknown): value is string {
  return typeof value === 'string' && /^\d{4}-\d{2}-\d{2}$/.test(value)
    && Number.isFinite(Date.parse(value)) && new Date(value).toISOString().startsWith(value);
}

export function readRange(saved: string | null): Range {
  try {
    const range = JSON.parse(saved ?? 'null');
    if (presets.includes(range?.label)) return { label: range.label };
    if (range?.label === 'Custom range' && validDate(range.from) && validDate(range.to)
        && range.from <= range.to) return range;
  } catch {
    // Ignore corrupt preferences.
  }
  return { label: 'Last 30 days' };
}

const dateLabel = new Intl.DateTimeFormat('en-US', {
  timeZone: 'UTC', month: 'short', day: 'numeric', year: 'numeric',
});

export function periodFor(range: Range, today: string) {
  if (range.label === 'All time') return null;
  const end = Date.parse(range.label === 'Custom range' ? range.to : today);
  let start: number;
  switch (range.label) {
    case 'Custom range': start = Date.parse(range.from); break;
    case 'This month': start = Date.parse(today.slice(0, 8) + '01'); break;
    case 'This year': start = Date.parse(today.slice(0, 4) + '-01-01'); break;
    case 'Last 7 days': start = end - 6 * day; break;
    case 'Last 30 days': start = end - 29 * day; break;
    case 'Last 90 days': start = end - 89 * day; break;
  }
  const previousStart = start - (end - start + day);
  return {
    start, end, previousStart,
    dates: dateLabel.formatRange(start, end),
    previousDates: dateLabel.formatRange(previousStart, start - day),
  };
}

export function filterTransactions<T extends Transaction & { merchant: string }>(
  rows: T[], period: ReturnType<typeof periodFor>, search: string, category: string,
) {
  const query = search.trim().toLowerCase();
  return rows.filter(row => {
    if (category && row.category !== category) return false;
    if (query && !row.merchant.toLowerCase().includes(query)) return false;
    if (!period) return true;
    const date = calendarDay(new Date(row.timestamp));
    return date >= period.start && date <= period.end;
  });
}

export function summarize(transactions: Transaction[], period: ReturnType<typeof periodFor>) {
  const totals = new Map<string, number>();
  let spending = 0;
  let count = 0;
  let previous = 0;
  for (const transaction of transactions) {
    const cents = Math.round(Number(transaction.amount) * 100);
    if (period) {
      const date = calendarDay(new Date(transaction.timestamp));
      if (!Number.isFinite(date) || date < period.previousStart || date > period.end) continue;
      if (date < period.start) {
        if (cents > 0) previous += cents;
        continue;
      }
    }
    count++;
    if (cents <= 0) continue;
    const name = transaction.category || 'Uncategorized';
    spending += cents;
    totals.set(name, (totals.get(name) ?? 0) + cents);
  }
  const categories = Array.from(totals, ([name, value]) => ({ name, value: value / 100 }))
    .sort((a, b) => b.value - a.value);
  const change = previous > 0 && spending > 0 ? (spending - previous) / previous : null;
  return { spending: spending / 100, count, categories, change };
}
