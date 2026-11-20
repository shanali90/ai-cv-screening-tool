import React from 'react';
import { cn } from '../../lib/utils';

export interface ButtonProps extends React.ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: 'primary' | 'secondary' | 'ghost' | 'danger';
  size?: 'sm' | 'md' | 'lg';
  isLoading?: boolean;
}

export const Button = React.forwardRef<HTMLButtonElement, ButtonProps>(
  (
    {
      className,
      variant = 'secondary',
      size = 'md',
      isLoading = false,
      disabled,
      children,
      ...props
    },
    ref
  ) => {
    const baseStyles =
      'inline-flex items-center justify-center gap-1.5 font-medium rounded-[6px] transition-colors duration-150 focus-visible:outline-none focus-visible:ring-1 focus-visible:ring-[#1F5D50] disabled:opacity-50 disabled:cursor-not-allowed select-none';

    const variants = {
      primary:
        'bg-[#1F5D50] hover:bg-[#184B41] active:bg-[#133A32] text-white shadow-none border border-transparent dark:bg-[#256F60] dark:hover:bg-[#1F5D50]',
      secondary:
        'bg-white dark:bg-[#201F1C] border border-[#E6E1D8] dark:border-[#2E2C28] text-[#1A1A17] dark:text-[#EAE7E1] hover:bg-[#F4F1EA] dark:hover:bg-[#262420] active:bg-[#ECE8DF]',
      ghost:
        'bg-transparent text-ink-muted dark:text-ink-dark-muted hover:text-ink dark:hover:text-ink-dark hover:bg-[#F4F1EA] dark:hover:bg-[#262420]',
      danger:
        'bg-white dark:bg-[#201F1C] border border-[#F87171]/40 text-[#DC2626] dark:text-[#F87171] hover:bg-[#FEF2F2] dark:hover:bg-[#331818]',
    };

    const sizes = {
      sm: 'text-caption px-2.5 py-1',
      md: 'text-secondary px-3 py-1.5',
      lg: 'text-body px-4 py-2',
    };

    return (
      <button
        ref={ref}
        disabled={disabled || isLoading}
        className={cn(baseStyles, variants[variant], sizes[size], className)}
        {...props}
      >
        {children}
      </button>
    );
  }
);

Button.displayName = 'Button';
