import { useState, useEffect } from 'react';

/**
 * Lightweight accessible count-up hook for KPI numbers.
 * Respects `prefers-reduced-motion: reduce` by instantly setting the target.
 *
 * @param target The target number to count up to.
 * @param duration Duration of the animation in milliseconds (default: 450ms).
 */
export function useCountUp(target: number = 0, duration: number = 450): number {
  const [count, setCount] = useState<number>(0);

  useEffect(() => {
    // Instantly return target if reduced motion is requested
    if (
      typeof window !== 'undefined' &&
      window.matchMedia('(prefers-reduced-motion: reduce)').matches
    ) {
      setCount(target);
      return;
    }

    if (target === 0) {
      setCount(0);
      return;
    }

    let startTimestamp: number | null = null;
    let animationFrameId: number;

    const step = (timestamp: number) => {
      if (!startTimestamp) startTimestamp = timestamp;
      const elapsed = timestamp - startTimestamp;
      const progress = Math.min(elapsed / duration, 1);
      
      // ease-out cubic curve
      const easeProgress = 1 - Math.pow(1 - progress, 3);
      setCount(Math.round(easeProgress * target));

      if (progress < 1) {
        animationFrameId = requestAnimationFrame(step);
      } else {
        setCount(target);
      }
    };

    animationFrameId = requestAnimationFrame(step);

    return () => {
      if (animationFrameId) {
        cancelAnimationFrame(animationFrameId);
      }
    };
  }, [target, duration]);

  return count;
}
