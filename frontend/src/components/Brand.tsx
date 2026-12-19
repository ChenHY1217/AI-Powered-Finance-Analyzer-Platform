import { ChartNoAxesCombined } from 'lucide-react';

export default function Brand() {
  return (
    <div className="flex items-center gap-2.5 text-xl font-bold tracking-tight">
      <span className="grid size-9 place-items-center rounded-xl bg-mint text-canvas">
        <ChartNoAxesCombined size={23} strokeWidth={2.5} />
      </span>
      <span>Finance<span className="text-mint">AI</span></span>
    </div>
  );
}
