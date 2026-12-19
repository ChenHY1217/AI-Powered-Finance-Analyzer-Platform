import { useRef, useState } from 'react';
import { CalendarDays, ChevronDown, Pencil } from 'lucide-react';
import { presets, type Range } from '@/utils/dashboard';

export default function DateFilter({ range, today, onChange }: {
  range: Range;
  today: string;
  onChange: (range: Range) => void;
}) {
  const dialog = useRef<HTMLDialogElement>(null);
  const [from, setFrom] = useState('');
  const [to, setTo] = useState('');

  function edit() {
    setFrom(range.label === 'Custom range' ? range.from : '');
    setTo(range.label === 'Custom range' ? range.to : today);
    dialog.current?.showModal();
  }

  return (
    <>
      <div className="relative flex flex-1 items-center rounded-xl border border-line bg-panel/75 text-sm transition hover:bg-hover">
        <CalendarDays size={16} className="pointer-events-none absolute left-3 text-mint" />
        <select aria-label="Date range" value={range.label}
          className="w-full cursor-pointer appearance-none rounded-xl py-3 pr-9 pl-10 font-medium"
          onChange={event => {
            const preset = presets.find(label => label === event.target.value);
            if (preset) onChange({ label: preset });
            else edit();
          }}>
          {[...presets, 'Custom range'].map(label => <option className="bg-panel" key={label}>{label}</option>)}
        </select>
        <ChevronDown size={15} className="pointer-events-none absolute right-3 text-muted" />
      </div>
      {range.label === 'Custom range' && (
        <button className="icon-button" onClick={edit} aria-label="Edit custom range" title="Edit custom range">
          <Pencil size={16} />
        </button>
      )}
      <dialog ref={dialog} aria-labelledby="range-heading"
        className="card m-auto w-96 max-w-[calc(100%-2rem)] bg-panel p-6 text-ink backdrop:bg-black/60 backdrop:backdrop-blur-sm">
        <form className="space-y-5" onSubmit={event => {
          event.preventDefault();
          onChange({ label: 'Custom range', from, to });
          dialog.current?.close();
        }}>
          <h2 id="range-heading" className="text-lg font-semibold">Custom date range</h2>
          <label className="block text-sm text-muted">Start date
            <input type="date" required value={from} max={to || undefined}
              onChange={event => setFrom(event.target.value)}
              className="mt-2 block w-full rounded-xl border border-line bg-canvas p-3 text-ink" />
          </label>
          <label className="block text-sm text-muted">End date
            <input type="date" required value={to} min={from}
              onChange={event => setTo(event.target.value)}
              className="mt-2 block w-full rounded-xl border border-line bg-canvas p-3 text-ink" />
          </label>
          <div className="flex justify-end gap-3 text-sm font-medium">
            <button type="button" onClick={() => dialog.current?.close()} className="rounded-xl px-4 py-3 hover:bg-hover">Cancel</button>
            <button className="rounded-xl bg-mint px-4 py-3 text-canvas hover:brightness-110">Apply dates</button>
          </div>
        </form>
      </dialog>
    </>
  );
}
