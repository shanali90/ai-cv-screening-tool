import React, { useEffect } from 'react';
import { Link } from 'react-router-dom';
import { FileQuestion, ArrowLeft } from 'lucide-react';
import { Button } from '../components/ui/Button';

export const NotFoundPage: React.FC = () => {
  useEffect(() => {
    document.title = 'Techwave CV Screener | 404 Not Found';
  }, []);

  return (
    <div className="min-h-screen bg-sand dark:bg-sand-dark flex items-center justify-center p-6">
      <div className="max-w-md w-full bg-surface dark:bg-surface-dark border border-[#E6E1D8] dark:border-[#2E2C28] rounded-[6px] p-8 text-center shadow-subtle">
        <div className="w-12 h-12 rounded-[6px] bg-[#FAF8F5] dark:bg-[#1A1A17] border border-[#E6E1D8] dark:border-[#2E2C28] flex items-center justify-center mx-auto mb-5 text-accent">
          <FileQuestion className="w-6 h-6" />
        </div>

        <span className="inline-block text-caption font-semibold uppercase tracking-wider text-accent mb-2">
          Error 404
        </span>
        <h1 className="text-title text-ink dark:text-ink-dark font-semibold mb-2">
          Page not found
        </h1>
        <p className="text-body text-ink-muted dark:text-ink-dark-muted mb-6 leading-relaxed">
          The requested page does not exist or has been moved to another location.
        </p>

        <div className="flex justify-center">
          <Link to="/dashboard">
            <Button variant="primary" size="md">
              <ArrowLeft className="w-4 h-4 mr-1.5" />
              Return to dashboard
            </Button>
          </Link>
        </div>
      </div>
    </div>
  );
};
