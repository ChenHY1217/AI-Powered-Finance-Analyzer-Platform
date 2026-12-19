import {
  BarChart, Bar, CartesianGrid, Cell, Pie, PieChart, ResponsiveContainer, Tooltip, XAxis, YAxis,
} from 'recharts';
import { money } from './AnimatedNumber';

const palette = ['#34d399', '#62b6ef', '#a99af9', '#f4bd68', '#f88f9c', '#65d6d5'];
const compact = new Intl.NumberFormat('en-US', { notation: 'compact', currency: 'USD', style: 'currency' });
const tooltip = {
  contentStyle: { background: '#111316ef', border: '1px solid #363c43', borderRadius: 12, fontSize: 13 },
  itemStyle: { color: '#f3f4f6' },
  formatter: (value: unknown) => money(Number(value)),
};

type Category = { name: string; value: number };

export default function SpendingCharts({ categories }: { categories: Category[] }) {
  const slices = categories.filter(item => item.value > 0);
  const animate = typeof window !== 'undefined' && !window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  return (
    <>
      <section className="card flex flex-col p-5 sm:p-6">
        <h2 className="text-lg font-semibold tracking-tight">Spending by category</h2>
        <div className="mt-6 flex-1 overflow-x-auto">
          <div className="h-full min-h-72" style={{ minWidth: categories.length * 94 }}>
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={categories} margin={{ top: 10, right: 8 }}>
                <defs>
                  <linearGradient id="bar-fill" x1="0" x2="0" y1="0" y2="1">
                    <stop stopColor="#42e2ab" />
                    <stop offset="1" stopColor="#059669" stopOpacity={0.55} />
                  </linearGradient>
                </defs>
                <CartesianGrid vertical={false} stroke="#34383f" strokeDasharray="4 5" />
                <XAxis dataKey="name" tickLine={false} axisLine={false} stroke="#adb4be" fontSize={12}
                  tickMargin={10} height={38} interval={0}
                  tickFormatter={(name: string) => name.length > 11 ? name.slice(0, 10) + '…' : name} />
                <YAxis width={60} tickFormatter={compact.format} tickLine={false} axisLine={false}
                  tickMargin={9} stroke="#9ca3af" fontSize={11} />
                <Tooltip {...tooltip} cursor={{ fill: '#ffffff05' }} />
                <Bar name="Spending" dataKey="value" fill="url(#bar-fill)" maxBarSize={58}
                  radius={[8, 8, 0, 0]} isAnimationActive={animate} animationDuration={600} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>
      </section>
      <section className="card p-5 sm:p-6">
        <h2 className="text-lg font-semibold tracking-tight">Category breakdown</h2>
        <div className="relative my-3 h-48">
          {slices.length > 0 && (
            <ResponsiveContainer width="100%" height="100%">
              <PieChart>
                <Pie data={slices} dataKey="value" innerRadius={64} outerRadius={88} stroke="none"
                  paddingAngle={slices.length > 1 ? Math.min(3, 60 / slices.length) : 0}
                  startAngle={90} endAngle={-270} cornerRadius={4} isAnimationActive={animate}
                  animationBegin={0} animationDuration={600}>
                  {slices.map(({ name }, i) => <Cell key={name} fill={palette[i % palette.length]} />)}
                </Pie>
                <Tooltip {...tooltip} wrapperStyle={{ zIndex: 2 }} />
              </PieChart>
            </ResponsiveContainer>
          )}
          <div className="pointer-events-none absolute inset-0 grid place-content-center text-center">
            <strong className="text-2xl font-semibold">{categories.length}</strong>
            <span className="text-xs text-muted">{categories.length === 1 ? 'Category' : 'Categories'}</span>
          </div>
        </div>
        <ul className="max-h-36 space-y-3 overflow-y-auto text-sm">
          {categories.map(({ name, value }, i) => (
            <li key={name} className="flex items-center gap-2.5">
              <span className="size-2.5 shrink-0 rounded-full" style={{ background: palette[i % palette.length] }} />
              <span className="truncate text-muted" title={name}>{name}</span>
              <span className="ml-auto font-medium">{money(value)}</span>
            </li>
          ))}
        </ul>
      </section>
    </>
  );
}
