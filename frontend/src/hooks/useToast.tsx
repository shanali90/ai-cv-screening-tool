import React, { createContext, useContext, useState, useCallback } from 'react';
import { X } from 'lucide-react';
import { cn } from '../lib/utils';

export type ToastType = 'success' | 'error' | 'info';

export interface ToastItem {
  id: string;
  message: string;
  type: ToastType;
}

interface ToastContextValue {
  toast: (message: string, type?: ToastType, duration?: number) => void;
  dismiss: (id: string) => void;
}

const ToastContext = createContext<ToastContextValue | null>(null);

export const ToastProvider: React.FC<{ children: React.ReactNode }> = ({ children }) => {
  const [toasts, setToasts] = useState<ToastItem[]>([]);

  const dismiss = useCallback((id: string) => {
    setToasts((prev) => prev.filter((t) => t.id !== id));
  }, []);

  const toast = useCallback(
    (message: string, type: ToastType = 'info', duration: number = 3500) => {
      const id = Math.random().toString(36).substring(2, 9);
      setToasts((prev) => [...prev, { id, message, type }]);

      if (duration > 0) {
        setTimeout(() => {
          dismiss(id);
        }, duration);
      }
    },
    [dismiss]
  );

  return (
    <ToastContext.Provider value={{ toast, dismiss }}>
      {children}
      <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2 max-w-sm w-full pointer-events-none p-3">
        {toasts.map((t) => (
          <div
            key={t.id}
            role="status"
            className={cn(
              'pointer-events-auto flex items-center justify-between p-3 rounded-[6px] border shadow-sm transition-opacity duration-150',
              t.type === 'success' &&
                'bg-white dark:bg-[#201F1C] border-[#D1E6DC] dark:border-[#204A3B] text-[#1A1A17] dark:text-[#EAE7E1]',
              t.type === 'error' &&
                'bg-white dark:bg-[#201F1C] border-[#FECACA] dark:border-[#4A2424] text-[#1A1A17] dark:text-[#EAE7E1]',
              t.type === 'info' &&
                'bg-white dark:bg-[#201F1C] border-[#E6E1D8] dark:border-[#2E2C28] text-[#1A1A17] dark:text-[#EAE7E1]'
            )}
          >
            <div className="flex items-center gap-2.5 min-w-0 pr-2">
              {t.type === 'success' && (
                <span className="w-2 h-2 rounded-full bg-[#1F5D50] shrink-0" />
              )}
              {t.type === 'error' && (
                <span className="w-2 h-2 rounded-full bg-[#DC2626] shrink-0" />
              )}
              {t.type === 'info' && (
                <span className="w-2 h-2 rounded-full bg-[#6E6B63] dark:bg-[#A4A198] shrink-0" />
              )}
              <span className="text-xs font-medium truncate">{t.message}</span>
            </div>
            <button
              onClick={() => dismiss(t.id)}
              className="text-[#9E9B93] hover:text-[#1A1A17] dark:hover:text-[#EAE7E1] p-1 rounded transition-colors"
              aria-label="Dismiss message"
            >
              <X className="w-3.5 h-3.5" />
            </button>
          </div>
        ))}
      </div>
    </ToastContext.Provider>
  );
};

export function useToast(): ToastContextValue {
  const context = useContext(ToastContext);
  if (!context) {
    throw new Error('useToast must be used within a ToastProvider');
  }
  return context;
}

