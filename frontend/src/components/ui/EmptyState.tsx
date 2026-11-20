import React from 'react';
import { cn } from '../../lib/utils';

export interface EmptyStateProps {
  title: string;
  description?: string;
  icon?: React.ElementType;
  action?: React.ReactNode;
  className?: string;
}

export const EmptyState: React.FC<EmptyStateProps> = ({
  title,
  description,
  icon: Icon,
  action,
  className,
}) => {
  return (
    <div
      className={cn(
        'p-10 sm:p-14 text-center rounded-[6px] border border-dashed border-[#D6D1C7] dark:border-[#383530] bg-[#FAF8F5]/50 dark:bg-[#1A1916]/50 flex flex-col items-center justify-center gap-3',
        className
      )}
    >
      {Icon && (
        <div className="w-10 h-10 rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] text-[#6E6B63] dark:text-[#A4A198] flex items-center justify-center">
          <Icon className="w-4 h-4" />
        </div>
      )}
      <div className="space-y-1 max-w-sm">
        <h4 className="text-body font-semibold text-ink dark:text-ink-dark">{title}</h4>
        {description && (
          <p className="text-secondary text-ink-muted dark:text-ink-dark-muted leading-relaxed">
            {description}
          </p>
        )}
      </div>
      {action && <div className="pt-2">{action}</div>}
    </div>
  );
};
