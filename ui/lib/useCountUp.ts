import { useEffect, useRef, useState } from "react";

/**
 * Tween a numeric value from 0 to `target` over `durationMs` using
 * requestAnimationFrame. Useful for summary-card "tick up" effects.
 *
 * Returns an integer if `target` is an integer; otherwise returns a
 * number with one decimal preserved.
 */
export function useCountUp(target: number, durationMs = 700): number {
  const [value, setValue] = useState(0);
  const start = useRef<number | null>(null);
  const frame = useRef<number | null>(null);

  useEffect(() => {
    start.current = null;
    if (frame.current !== null) cancelAnimationFrame(frame.current);

    const isInt = Number.isInteger(target);

    function step(ts: number) {
      if (start.current === null) start.current = ts;
      const elapsed = ts - start.current;
      const t = Math.min(1, elapsed / durationMs);
      // ease-out cubic
      const eased = 1 - Math.pow(1 - t, 3);
      const next = target * eased;
      setValue(isInt ? Math.round(next) : Math.round(next * 10) / 10);
      if (t < 1) {
        frame.current = requestAnimationFrame(step);
      } else {
        setValue(target);
      }
    }

    frame.current = requestAnimationFrame(step);
    return () => {
      if (frame.current !== null) cancelAnimationFrame(frame.current);
    };
  }, [target, durationMs]);

  return value;
}
