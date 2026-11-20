import React from 'react';
import { cn } from '../../lib/utils';

export interface InputProps extends React.InputHTMLAttributes<HTMLInputElement> {
  error?: boolean;
}

export const Input = React.forwardRef<HTMLInputElement, InputProps>(
  ({ className, type = 'text', error, ...props }, ref) => {
    return (
      <input
        type={type}
        ref={ref}
        className={cn(
          'w-full px-3 py-1.5 text-secondary rounded-[6px] border bg-white dark:bg-[#201F1C] text-ink dark:text-ink-dark',
          'placeholder:text-ink-faint dark:placeholder:text-ink-dark-faint',
          'transition-colors duration-150',
          'focus:outline-none focus:ring-1 focus:ring-[#1F5D50] focus:border-[#1F5D50]',
          'disabled:cursor-not-allowed disabled:opacity-50',
          error
            ? 'border-[#DC2626] focus:ring-[#DC2626] focus:border-[#DC2626]'
            : 'border-[#E6E1D8] dark:border-[#2E2C28]',
          className
        )}
        {...props}
      />
    );
  }
);

Input.displayName = 'Input';

export interface SelectProps extends React.SelectHTMLAttributes<HTMLSelectElement> {
  error?: boolean;
}

export const Select = React.forwardRef<HTMLSelectElement, SelectProps>(
  ({ className, error, children, ...props }, ref) => {
    return (
      <select
        ref={ref}
        className={cn(
          'px-3 py-1.5 text-secondary font-medium rounded-[6px] border bg-white dark:bg-[#201F1C] text-ink dark:text-ink-dark',
          'transition-colors duration-150',
          'focus:outline-none focus:ring-1 focus:ring-[#1F5D50] focus:border-[#1F5D50]',
          'disabled:cursor-not-allowed disabled:opacity-50 cursor-pointer',
          error
            ? 'border-[#DC2626] focus:ring-[#DC2626] focus:border-[#DC2626]'
            : 'border-[#E6E1D8] dark:border-[#2E2C28]',
          className
        )}
        {...props}
      >
        {children}
      </select>
    );
  }
);

Select.displayName = 'Select';

export interface TextareaProps extends React.TextareaHTMLAttributes<HTMLTextAreaElement> {
  error?: boolean;
}

export const Textarea = React.forwardRef<HTMLTextAreaElement, TextareaProps>(
  ({ className, error, ...props }, ref) => {
    return (
      <textarea
        ref={ref}
        className={cn(
          'w-full px-3 py-2 text-body rounded-[6px] border bg-white dark:bg-[#201F1C] text-ink dark:text-ink-dark',
          'placeholder:text-ink-faint dark:placeholder:text-ink-dark-faint',
          'transition-colors duration-150',
          'focus:outline-none focus:ring-1 focus:ring-[#1F5D50] focus:border-[#1F5D50]',
          'disabled:cursor-not-allowed disabled:opacity-50',
          error
            ? 'border-[#DC2626] focus:ring-[#DC2626] focus:border-[#DC2626]'
            : 'border-[#E6E1D8] dark:border-[#2E2C28]',
          className
        )}
        {...props}
      />
    );
  }
);

Textarea.displayName = 'Textarea';
