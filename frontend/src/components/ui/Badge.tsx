import React from 'react';
import { cn } from '../../lib/utils';

export type RecommendationType = 'Shortlist' | 'Maybe' | 'Reject' | string | null | undefined;

export interface BadgeProps extends React.HTMLAttributes<HTMLSpanElement> {
  variant?: 'default' | 'shortlist' | 'maybe' | 'reject' | 'ml' | 'neutral';
  size?: 'sm' | 'md';
  dot?: boolean;
}

export const Badge: React.FC<BadgeProps> = ({
  className,
  variant = 'default',
  size = 'md',
  dot = false,
  children,
  ...props
}) => {
  const base =
    'inline-flex items-center gap-1.5 font-medium rounded-[6px] border select-none transition-colors duration-150';

  const sizes = {
    sm: 'text-caption px-2 py-0.5',
    md: 'text-secondary px-2.5 py-0.5',
  };

  const variants = {
    default:
      'bg-[#F4F1EA] dark:bg-[#262420] text-ink dark:text-ink-dark border-[#E6E1D8] dark:border-[#2E2C28]',
    shortlist:
      'bg-[#F2F7F4] dark:bg-[#1A2E26] text-[#1F5D50] dark:text-[#4ADE80] border-[#D1E6DC] dark:border-[#204A3B]',
    maybe:
      'bg-[#FEF9EE] dark:bg-[#2E2413] text-[#B45309] dark:text-[#FBBF24] border-[#FDE68A] dark:border-[#4B3B1F]',
    reject:
      'bg-[#FEF2F2] dark:bg-[#2E1818] text-[#B91C1C] dark:text-[#F87171] border-[#FECACA] dark:border-[#4A2424]',
    ml:
      'bg-[#F4F1EA] dark:bg-[#262420] text-[#1F5D50] dark:text-[#38A189] border-[#D8D2C5] dark:border-[#383530] text-caption font-medium',
    neutral:
      'bg-transparent text-ink-muted dark:text-ink-dark-muted border-[#E6E1D8] dark:border-[#2E2C28]',
  };

  const dotColors = {
    default: 'bg-ink-muted dark:bg-ink-dark-muted',
    shortlist: 'bg-[#1F5D50] dark:bg-[#4ADE80]',
    maybe: 'bg-[#D97706] dark:bg-[#FBBF24]',
    reject: 'bg-[#DC2626] dark:bg-[#F87171]',
    ml: 'bg-[#1F5D50] dark:bg-[#38A189]',
    neutral: 'bg-ink-faint dark:bg-ink-dark-faint',
  };

  return (
    <span className={cn(base, sizes[size], variants[variant], className)} {...props}>
      {dot && <span className={cn('w-1.5 h-1.5 rounded-full shrink-0', dotColors[variant])} />}
      {children}
    </span>
  );
};

export const RecommendationBadge: React.FC<{
  recommendation?: RecommendationType;
  className?: string;
  size?: 'sm' | 'md';
  title?: string;
}> = ({ recommendation, className, size = 'sm', title }) => {
  if (!recommendation) {
    return (
      <span className={cn('text-caption text-ink-muted dark:text-ink-dark-muted', className)}>
        —
      </span>
    );
  }

  const recNormalized =
    recommendation === 'Shortlist'
      ? 'shortlist'
      : recommendation === 'Maybe'
      ? 'maybe'
      : recommendation === 'Reject'
      ? 'reject'
      : 'default';

  const defaultTitle =
    recommendation === 'Shortlist'
      ? 'Score ≥ 75 — Strong match against requirements'
      : recommendation === 'Maybe'
      ? 'Score 50–74 — Moderate fit, human review recommended'
      : recommendation === 'Reject'
      ? 'Score < 50 — Gaps in required skills or experience'
      : undefined;

  return (
    <Badge
      variant={recNormalized}
      dot
      size={size}
      className={className}
      title={title || defaultTitle}
    >
      {recommendation}
    </Badge>
  );
};
