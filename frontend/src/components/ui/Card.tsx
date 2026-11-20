import React from 'react';
import { cn } from '../../lib/utils';

export interface CardProps extends React.HTMLAttributes<HTMLDivElement> {
  variant?: 'default' | 'subtle';
}

export const Card = React.forwardRef<HTMLDivElement, CardProps>(
  ({ className, variant = 'default', children, ...props }, ref) => {
    return (
      <div
        ref={ref}
        className={cn(
          'rounded-[6px] border transition-colors duration-150',
          variant === 'default' &&
            'bg-white dark:bg-[#201F1C] border-[#E6E1D8] dark:border-[#2E2C28] text-[#1A1A17] dark:text-[#EAE7E1]',
          variant === 'subtle' &&
            'bg-[#F4F1EA] dark:bg-[#262420] border-[#E6E1D8] dark:border-[#2E2C28] text-[#1A1A17] dark:text-[#EAE7E1]',
          className
        )}
        {...props}
      >
        {children}
      </div>
    );
  }
);

Card.displayName = 'Card';

export const CardHeader: React.FC<React.HTMLAttributes<HTMLDivElement>> = ({
  className,
  children,
  ...props
}) => (
  <div
    className={cn('p-4 sm:p-5 border-b border-[#E6E1D8] dark:border-[#2E2C28]', className)}
    {...props}
  >
    {children}
  </div>
);

export const CardContent: React.FC<React.HTMLAttributes<HTMLDivElement>> = ({
  className,
  children,
  ...props
}) => <div className={cn('p-4 sm:p-5', className)} {...props}>{children}</div>;

export const CardFooter: React.FC<React.HTMLAttributes<HTMLDivElement>> = ({
  className,
  children,
  ...props
}) => (
  <div
    className={cn(
      'p-4 sm:p-5 border-t border-[#E6E1D8] dark:border-[#2E2C28] bg-[#FAF8F5]/60 dark:bg-[#1C1B18]/60 rounded-b-[6px]',
      className
    )}
    {...props}
  >
    {children}
  </div>
);
