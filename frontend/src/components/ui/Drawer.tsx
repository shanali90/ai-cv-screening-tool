import React, { useEffect } from 'react';
import { X } from 'lucide-react';
import { cn } from '../../lib/utils';

export interface DrawerProps {
  isOpen: boolean;
  onClose: () => void;
  title?: React.ReactNode;
  subtitle?: React.ReactNode;
  children: React.ReactNode;
  footer?: React.ReactNode;
  maxWidth?: string;
}

export const Drawer: React.FC<DrawerProps> = ({
  isOpen,
  onClose,
  title,
  subtitle,
  children,
  footer,
  maxWidth = 'max-w-xl',
}) => {
  // ESC key handler
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    if (isOpen) {
      document.body.style.overflow = 'hidden';
      window.addEventListener('keydown', handleKeyDown);
    }
    return () => {
      document.body.style.overflow = 'unset';
      window.removeEventListener('keydown', handleKeyDown);
    };
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end" role="dialog" aria-modal="true">
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-[#171614]/40 backdrop-blur-[2px] transition-opacity duration-150"
        onClick={onClose}
        aria-hidden="true"
      />

      {/* Drawer Surface */}
      <div
        className={cn(
          'relative w-full h-full bg-[#FAF8F5] dark:bg-[#1C1B18] text-[#1A1A17] dark:text-[#EAE7E1] border-l border-[#E6E1D8] dark:border-[#2E2C28] shadow-2xl flex flex-col z-10 transition-transform duration-150 ease-out',
          maxWidth
        )}
      >
        {/* Header */}
        <div className="px-5 py-4 border-b border-[#E6E1D8] dark:border-[#2E2C28] flex items-center justify-between shrink-0 bg-white dark:bg-[#201F1C]">
          <div className="min-w-0 pr-3">
            {typeof title === 'string' ? (
              <h3 className="font-sans text-section-title font-semibold tracking-tight text-ink dark:text-ink-dark truncate">
                {title}
              </h3>
            ) : (
              title
            )}
            {subtitle && (
              <p className="text-secondary text-ink-muted dark:text-ink-dark-muted truncate mt-0.5">
                {subtitle}
              </p>
            )}
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-[6px] text-ink-muted hover:text-ink dark:text-ink-dark-muted dark:hover:text-ink-dark hover:bg-[#F4F1EA] dark:hover:bg-[#262420] transition-colors"
            aria-label="Close drawer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Content Body */}
        <div className="flex-1 overflow-y-auto p-5 space-y-5">{children}</div>

        {/* Footer */}
        {footer && (
          <div className="px-5 py-3 border-t border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] shrink-0">
            {footer}
          </div>
        )}
      </div>
    </div>
  );
};
