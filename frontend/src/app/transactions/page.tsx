'use client';

import { useMemo, useRef, useState } from 'react';
import { FileSpreadsheet, Search, Upload, LoaderCircle } from 'lucide-react';
import HistoryHeader from '@/components/HistoryHeader';
import { money } from '@/components/AnimatedNumber';
import { api, errorMessage } from '@/utils/api';
import { filterTransactions, type Transaction } from '@/utils/dashboard';
import { useDateRange } from '@/utils/useDateRange';
import { useReport } from '@/utils/useReport';

type Row = Transaction & { id: number; merchant: string };
const colors = ['bg-mint/10 text-mint', 'bg-sky-400/10 text-sky-300', 'bg-violet-400/10 text-violet-300',
  'bg-amber-400/10 text-amber-300', 'bg-rose-400/10 text-rose-300'];
const date = new Intl.DateTimeFormat('en-US', { month: 'short', day: 'numeric', year: 'numeric' });

function StatementUpload({ onComplete }: { onComplete: () => void }) {
  const input = useRef<HTMLInputElement>(null);
  const [busy, setBusy] = useState(false);
  const [dragging, setDragging] = useState(false);
  const [notice, setNotice] = useState<{ error: boolean; text: string }>();

  async function upload(file?: File) {
    if (!file || busy) return;
    if (!file.name.endsWith('.csv')) {
      setNotice({ error: true, text: 'Choose a .csv file.' });
      return;
    }
    const body = new FormData();
    body.append('file', file);
    setBusy(true);
    setNotice(undefined);
    try {
      const result = await api.post<Row[]>('/api/v1/transactions/upload', body, {
        headers: { 'Content-Type': 'multipart/form-data' },
      });
      const count = result.data.length;
      setNotice({ error: false, text: `Imported ${count} transaction${count === 1 ? '' : 's'}. Current filters still apply.` });
      onComplete();
    } catch (error) {
      setNotice({ error: true, text: errorMessage(error, 'Upload failed. Check the CSV and try again.') });
    } finally {
      setBusy(false);
    }
  }

  return (
    <section className={`card bg-linear-to-br from-mint/5 to-transparent p-5 sm:p-6 ${dragging ? 'border-mint' : ''}`}
      onDragOver={event => { event.preventDefault(); setDragging(true); }}
      onDragLeave={() => setDragging(false)}
      onDrop={event => {
        event.preventDefault();
        setDragging(false);
        if (event.dataTransfer.files.length > 1) setNotice({ error: true, text: 'Drop one CSV at a time.' });
        else upload(event.dataTransfer.files[0]);
      }}>
      <div className="flex flex-wrap items-center gap-4">
        <FileSpreadsheet aria-hidden className="hidden rounded-xl bg-mint/10 p-3 text-mint @xl:block" size={48} />
        <div className="min-w-48 flex-1">
          <h2 className="font-semibold">Import a statement</h2>
          <p className="mt-1 text-sm leading-6 text-muted">Drop a CSV here with date, merchant and amount columns. Category is optional.</p>
        </div>
        <input type="file" hidden accept=".csv" ref={input} onChange={event => {
          upload(event.target.files?.[0]);
          event.target.value = '';
        }} />
        <button className="primary" disabled={busy} onClick={() => input.current?.click()}>
          {busy ? <LoaderCircle size={17} className="animate-spin" /> : <Upload size={17} />}
          {busy ? 'Importing…' : 'Upload CSV'}
        </button>
      </div>
      {notice && <p role="status" className={`mt-4 text-sm wrap-anywhere ${notice.error ? 'text-danger' : 'text-mint'}`}>{notice.text}</p>}
    </section>
  );
}

export default function TransactionsPage() {
  const dates = useDateRange('transactions');
  const { data, loading, error, refresh } = useReport<Row[]>('/api/v1/transactions/');
  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('');
  const categories = useMemo(() => [...new Set(data?.map(row => row.category))].sort(), [data]);
  const rows = useMemo(() => filterTransactions(data ?? [], dates.period, search, category),
    [data, dates.period, search, category]);

  function clear() {
    setSearch('');
    setCategory('');
    dates.selectRange({ label: 'All time' });
  }

  return (
    <main className="@container mx-auto max-w-[1500px] space-y-6 p-4 sm:p-7 xl:p-10">
      <HistoryHeader title="Transactions" dates={dates} refresh={refresh} loading={loading} />
      <StatementUpload onComplete={refresh} />
      <section className="card overflow-hidden">
        <div className="flex flex-wrap items-center gap-3 p-4 sm:p-6">
          <h2 aria-live="polite" className="mr-auto w-full font-semibold @3xl:w-auto">
            Activity {!loading && data && !error && <span className="ml-1 text-sm font-normal text-muted">{rows.length} of {data.length}</span>}
          </h2>
          <div className="relative w-full @xl:w-56">
            <Search className="absolute top-3.5 left-3.5 text-muted" size={16} />
            <input type="search" className="field pl-10" aria-label="Search by merchant" placeholder="Search by merchant"
              value={search} onChange={event => setSearch(event.target.value)} />
          </div>
          <select className="field @xl:w-44" aria-label="Category" value={category} onChange={event => setCategory(event.target.value)}>
            <option value="">All categories</option>
            {categories.map(name => <option key={name}>{name}</option>)}
          </select>
          <button onClick={clear} className="py-2 text-sm text-mint hover:underline">Clear filters</button>
        </div>
        {loading ? (
          <div role="status" aria-label="Loading transactions" className="space-y-3 p-5">
            {[1,2,3,4,5].map(i => <div key={i} className="skeleton h-12" />)}
          </div>
        ) : error ? (
          <p role="alert" className="p-8 text-center">Couldn’t load transactions. <button onClick={refresh} className="text-mint">Retry</button></p>
        ) : !rows.length ? (
          <p className="border-t border-line px-5 py-14 text-center text-muted">
            {data?.length ? 'No matches. Try a wider date range or clear your filters.' : 'Upload a statement to see your transactions here.'}
          </p>
        ) : (
          <table className="block w-full text-left text-sm @2xl:table">
            <thead className="sr-only bg-canvas/50 text-xs text-muted @2xl:not-sr-only">
              <tr><th className="px-6 py-4">Merchant</th><th>Date</th><th>Category</th><th className="px-6 text-right">Amount</th></tr>
            </thead>
            <tbody className="block divide-y divide-line border-t border-line @2xl:table-row-group">
              {rows.map(row => (
                <tr key={row.id} className="grid grid-cols-[1fr_auto] items-center gap-2 p-4 transition-colors hover:bg-hover @2xl:table-row">
                  <td className="font-medium wrap-anywhere @2xl:max-w-60 @2xl:px-6 @2xl:py-4">{row.merchant}</td>
                  <td className="row-start-2 text-xs whitespace-nowrap text-muted @2xl:pr-3 @2xl:text-sm">{date.format(new Date(row.timestamp))}</td>
                  <td className="row-start-3 @2xl:max-w-48">
                    <span className={`inline-block rounded-full px-3 py-1 text-xs font-medium wrap-anywhere ${colors[categories.indexOf(row.category) % colors.length]}`}>
                      {row.category}
                    </span>
                  </td>
                  <td className="col-start-2 row-start-1 text-right font-semibold @2xl:px-6">{money(Number(row.amount))}</td>
                </tr>
              ))}
            </tbody>
          </table>
        )}
      </section>
    </main>
  );
}
