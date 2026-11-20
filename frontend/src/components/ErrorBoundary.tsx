import { Component, ErrorInfo, ReactNode } from 'react';
import { AlertCircle, RefreshCw, Home } from 'lucide-react';
import { Button } from './ui/Button';

interface Props {
  children: ReactNode;
}

interface State {
  hasError: boolean;
  error: Error | null;
}

export class ErrorBoundary extends Component<Props, State> {
  public state: State = {
    hasError: false,
    error: null,
  };

  public static getDerivedStateFromError(error: Error): State {
    return { hasError: true, error };
  }

  public componentDidCatch(error: Error, errorInfo: ErrorInfo) {
    console.error('Uncaught error caught by ErrorBoundary:', error, errorInfo);
  }

  private handleReload = () => {
    window.location.reload();
  };

  private handleGoHome = () => {
    window.location.href = '/dashboard';
  };

  public render() {
    if (this.state.hasError) {
      return (
        <div className="min-h-screen bg-sand dark:bg-sand-dark flex items-center justify-center p-6">
          <div className="max-w-md w-full bg-surface dark:bg-surface-dark border border-[#E6E1D8] dark:border-[#2E2C28] rounded-[6px] p-8 text-center shadow-subtle">
            <div className="w-12 h-12 rounded-[6px] bg-[#FAF8F5] dark:bg-[#1A1A17] border border-[#E6E1D8] dark:border-[#2E2C28] flex items-center justify-center mx-auto mb-5 text-[#9E3A2F]">
              <AlertCircle className="w-6 h-6" />
            </div>

            <h1 className="text-section text-ink dark:text-ink-dark font-semibold mb-2">
              Something went wrong
            </h1>
            <p className="text-body text-ink-muted dark:text-ink-dark-muted mb-6 leading-relaxed">
              An unexpected error occurred while loading this view. You can try reloading the application or return to your dashboard.
            </p>

            {this.state.error && (
              <div className="mb-6 p-3 bg-[#FAF8F5] dark:bg-[#1A1A17] border border-[#E6E1D8] dark:border-[#2E2C28] rounded-[6px] text-left">
                <p className="text-caption font-mono text-ink-muted dark:text-ink-dark-muted break-words">
                  {this.state.error.message || 'Unknown application error'}
                </p>
              </div>
            )}

            <div className="flex flex-col sm:flex-row items-center justify-center gap-3">
              <Button
                variant="primary"
                size="md"
                onClick={this.handleReload}
                className="w-full sm:w-auto"
              >
                <RefreshCw className="w-4 h-4 mr-1.5" />
                Reload page
              </Button>
              <Button
                variant="secondary"
                size="md"
                onClick={this.handleGoHome}
                className="w-full sm:w-auto"
              >
                <Home className="w-4 h-4 mr-1.5" />
                Dashboard
              </Button>
            </div>
          </div>
        </div>
      );
    }

    return this.props.children;
  }
}
