import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Eye, EyeOff, Loader2 } from 'lucide-react';
import { useAuth } from '../hooks/useAuth';
import { useToast } from '../hooks/useToast';
import { ApiError } from '../api/client';
import { ThemeToggle } from '../components/ThemeToggle';
import { Button } from '../components/ui/Button';
import { Input } from '../components/ui/Input';

export const LoginPage: React.FC = () => {
  const [email, setEmail] = useState('');
  const [password, setPassword] = useState('');
  const [showPassword, setShowPassword] = useState(false);
  const [isLoading, setIsLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    document.title = 'Techwave CV Screener | Sign in';
  }, []);

  const { login } = useAuth();
  const { toast } = useToast();
  const navigate = useNavigate();

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);

    if (!email.trim() || !password) {
      setErrorMsg('Please enter both email and password.');
      return;
    }

    if (password.length < 8) {
      setErrorMsg('Password must be at least 8 characters long.');
      return;
    }

    setIsLoading(true);
    try {
      await login(email.trim(), password);
      toast('Signed in successfully.', 'success');
      navigate('/dashboard');
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        setErrorMsg(err.message);
      } else {
        setErrorMsg('Failed to sign in. Please verify your credentials.');
      }
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="min-h-screen w-screen flex flex-col justify-center items-center p-4 bg-[#FAF8F5] dark:bg-[#171614] text-[#1A1A17] dark:text-[#EAE7E1] relative">
      {/* Theme toggle in top right */}
      <div className="absolute top-5 right-5 z-10">
        <ThemeToggle />
      </div>

      <div className="w-full max-w-sm">
        {/* Card */}
        <div className="bg-white dark:bg-[#201F1C] border border-[#E6E1D8] dark:border-[#2E2C28] rounded-[6px] p-7 transition-colors duration-150">
          {/* Logo & Headline */}
          <div className="mb-6 space-y-1">
            <div className="flex items-center gap-2 mb-3">
              <span className="w-2.5 h-2.5 bg-[#1F5D50] dark:bg-[#34A08B] rounded-[2px]" />
              <span className="text-secondary font-medium text-ink-muted dark:text-ink-dark-muted">
                CV Screener
              </span>
            </div>
            <h1 className="text-page-title font-semibold tracking-tight text-ink dark:text-ink-dark">
              Sign in
            </h1>
            <p className="text-body text-ink-muted dark:text-ink-dark-muted mt-1">
              Enter your credentials to access the screening portal.
            </p>
          </div>

          {/* Error Alert */}
          {errorMsg && (
            <div className="mb-4 p-3 rounded-[6px] bg-[#FEF2F2] dark:bg-[#2E1818] border border-[#FECACA] dark:border-[#4A2424] text-[#B91C1C] dark:text-[#F87171] text-secondary">
              {errorMsg}
            </div>
          )}

          {/* Form */}
          <form onSubmit={handleSubmit} className="space-y-4">
            <div>
              <label
                htmlFor="email"
                className="block text-secondary font-medium text-ink-muted dark:text-ink-dark-muted mb-1.5"
              >
                Work email
              </label>
              <div className="relative">
                <Input
                  id="email"
                  type="email"
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="recruiter@company.com"
                  required
                />
              </div>
            </div>

            <div>
              <label
                htmlFor="password"
                className="block text-secondary font-medium text-ink-muted dark:text-ink-dark-muted mb-1.5"
              >
                Password
              </label>
              <div className="relative">
                <Input
                  id="password"
                  type={showPassword ? 'text' : 'password'}
                  autoComplete="current-password"
                  value={password}
                  onChange={(e) => setPassword(e.target.value)}
                  placeholder="••••••••"
                  required
                />
                <button
                  type="button"
                  onClick={() => setShowPassword(!showPassword)}
                  className="absolute inset-y-0 right-0 pr-2.5 flex items-center text-ink-muted hover:text-ink dark:text-ink-dark-muted dark:hover:text-ink-dark"
                  aria-label={showPassword ? 'Hide password' : 'Show password'}
                >
                  {showPassword ? <EyeOff className="w-3.5 h-3.5" /> : <Eye className="w-3.5 h-3.5" />}
                </button>
              </div>
            </div>

            <Button
              type="submit"
              variant="primary"
              size="md"
              className="w-full mt-2"
              isLoading={isLoading}
            >
              {isLoading ? (
                <>
                  <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  <span>Signing in...</span>
                </>
              ) : (
                <span>Continue</span>
              )}
            </Button>
          </form>

          {/* Secure login notice */}
          <div className="mt-5 pt-4 border-t border-[#E6E1D8] dark:border-[#2E2C28] text-center">
            <p className="text-caption text-ink-muted dark:text-ink-dark-muted">
              Authorised access only. Sign in with your recruiter credentials.
            </p>
          </div>
        </div>
      </div>
    </div>
  );
};
