import { useEffect, useState } from 'react';

const dollars = new Intl.NumberFormat('en-US', { style: 'currency', currency: 'USD' });
const integer = new Intl.NumberFormat('en-US');
export const money = (amount: number) => dollars.format(amount);

export default function AnimatedNumber({ value, currency = false }: { value: number; currency?: boolean }) {
  const [progress, setProgress] = useState(0);
  const format = currency ? money : integer.format;

  useEffect(() => {
    const motion = window.matchMedia('(prefers-reduced-motion: reduce)');
    const start = performance.now();
    let frame: number;
    function tick(now: number) {
      const t = motion.matches ? 1 : Math.min(1, Math.max(0, now - start) / 800);
      setProgress(1 - (1 - t) ** 3);
      if (t < 1) frame = requestAnimationFrame(tick);
    }
    frame = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(frame);
  }, []);

  return (
    <>
      <span className="sr-only">{format(value)}</span>
      <span aria-hidden>{format(value * progress)}</span>
    </>
  );
}
