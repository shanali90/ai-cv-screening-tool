import React from 'react';
import { X, ArrowUpRight } from 'lucide-react';
import { CandidateDetail } from '../api/candidates';
import { RecommendationBadge } from './ui/Badge';
import { Button } from './ui/Button';
import { cn } from '../lib/utils';

export interface CandidateCompareModalProps {
  isOpen: boolean;
  onClose: () => void;
  candidates: CandidateDetail[];
  jobTitle?: string;
  onOpenCandidate?: (id: number) => void;
}

export const CandidateCompareModal: React.FC<CandidateCompareModalProps> = ({
  isOpen,
  onClose,
  candidates,
  jobTitle,
  onOpenCandidate,
}) => {
  React.useEffect(() => {
    if (!isOpen) return;
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose();
      }
    };
    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen || candidates.length === 0) return null;

  const effectiveJobTitle = jobTitle || candidates[0]?.job_title;
  const isTwoCols = candidates.length === 2;

  // Compute best values for highlights
  const maxScore = Math.max(...candidates.map((c) => c.score ?? 0));
  const maxExpYears = Math.max(
    ...candidates.map((c) => c.result_json?.years_of_experience ?? 0)
  );

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center p-4 sm:p-6"
      role="dialog"
      aria-modal="true"
      aria-labelledby="compare-modal-title"
    >
      {/* Backdrop */}
      <div
        className="fixed inset-0 bg-[#171614]/50 backdrop-blur-[2px] transition-opacity duration-150"
        onClick={onClose}
        aria-hidden="true"
      />

      {/* Modal Surface */}
      <div className="relative w-full max-w-5xl max-h-[90vh] bg-[#FAF8F5] dark:bg-[#1C1B18] text-ink dark:text-ink-dark border border-[#E6E1D8] dark:border-[#2E2C28] rounded-[6px] shadow-2xl flex flex-col z-10 animate-in fade-in zoom-in-95 duration-150 overflow-hidden">
        {/* Header */}
        <div className="px-6 py-4 border-b border-[#E6E1D8] dark:border-[#2E2C28] flex items-center justify-between shrink-0 bg-white dark:bg-[#201F1C]">
          <div>
            <h2 id="compare-modal-title" className="text-section-title font-semibold text-ink dark:text-ink-dark">
              Candidate Comparison
            </h2>
            <p className="text-secondary text-ink-muted dark:text-ink-dark-muted mt-0.5">
              {effectiveJobTitle ? (
                <>Comparing {candidates.length} candidates for <span className="font-medium text-ink dark:text-ink-dark">{effectiveJobTitle}</span></>
              ) : (
                `Side-by-side evaluation of ${candidates.length} candidates`
              )}
            </p>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-[6px] text-ink-muted hover:text-ink dark:text-ink-dark-muted dark:hover:text-ink-dark hover:bg-[#F4F1EA] dark:hover:bg-[#262420] transition-colors"
            aria-label="Close comparison"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Scrollable Comparison Content */}
        <div className="flex-1 overflow-auto p-6 space-y-6">
          {/* Main Candidates Header Cards */}
          <div className={cn('grid grid-cols-1 gap-4', isTwoCols ? 'md:grid-cols-2' : 'md:grid-cols-3')}>
            {candidates.map((cand) => {
              const res = cand.result_json;
              const isTop = (cand.score ?? 0) === maxScore && maxScore > 0;
              return (
                <div
                  key={cand.id}
                  className={cn(
                    'p-4 rounded-[6px] border bg-white dark:bg-[#201F1C] flex flex-col justify-between space-y-3 transition-colors',
                    isTop
                      ? 'border-[#1F5D50] dark:border-[#34A08B] ring-1 ring-[#1F5D50]/20 dark:ring-[#34A08B]/20'
                      : 'border-[#E6E1D8] dark:border-[#2E2C28]'
                  )}
                >
                  <div className="space-y-1">
                    <div className="flex items-start justify-between gap-2">
                      <span className="text-body font-semibold text-ink dark:text-ink-dark truncate">
                        {res?.candidate_name || cand.filename}
                      </span>
                      {isTop && (
                        <span className="text-caption px-1.5 py-0.5 rounded-[4px] bg-[#1F5D50]/10 text-[#1F5D50] dark:text-[#34A08B] font-medium shrink-0">
                          Highest score
                        </span>
                      )}
                    </div>
                    <p className="text-caption text-ink-muted dark:text-ink-dark-muted truncate">
                      {res?.candidate_email || cand.filename}
                    </p>
                  </div>

                  <div className="pt-2 border-t border-[#E6E1D8] dark:border-[#2E2C28] flex items-baseline justify-between">
                    <div>
                      <span className="text-caption text-ink-muted dark:text-ink-dark-muted block">Score</span>
                      <div className="flex items-baseline gap-1">
                        <span
                          className={cn(
                            'text-score font-semibold tabular-nums',
                            isTop ? 'text-[#1F5D50] dark:text-[#38A189]' : 'text-ink dark:text-ink-dark'
                          )}
                        >
                          {Math.round(cand.score ?? 0)}
                        </span>
                        <span className="text-caption text-ink-muted dark:text-ink-dark-muted font-normal">/100</span>
                      </div>
                    </div>
                    <div className="text-right">
                      <span className="text-caption text-ink-muted dark:text-ink-dark-muted block mb-0.5">Verdict</span>
                      <div className="flex items-center gap-1.5 justify-end">
                        <RecommendationBadge recommendation={cand.recommendation} />
                        {cand.hr_override_status && (
                          <span className="text-[11px] px-1 py-0.2 rounded bg-[#F4F1EA] dark:bg-[#2A2824] text-ink-muted dark:text-ink-dark-muted">
                            edited
                          </span>
                        )}
                      </div>
                    </div>
                  </div>

                  {onOpenCandidate && (
                    <Button
                      variant="secondary"
                      size="sm"
                      className="w-full text-caption"
                      onClick={() => onOpenCandidate(cand.id)}
                    >
                      <span>View full profile</span>
                      <ArrowUpRight className="w-3 h-3 ml-1" />
                    </Button>
                  )}
                </div>
              );
            })}
          </div>

          {/* Sub-Scores Matrix */}
          <div className="rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] overflow-hidden">
            <div className="px-4 py-2.5 bg-[#FAF8F5] dark:bg-[#262420] border-b border-[#E6E1D8] dark:border-[#2E2C28]">
              <h3 className="text-caption font-semibold text-ink-muted dark:text-ink-dark-muted">
                Sub-score breakdown
              </h3>
            </div>
            <div className="divide-y divide-[#E6E1D8] dark:divide-[#2E2C28]">
              {/* Skills Match */}
              <div className={cn('grid grid-cols-1 p-3.5 text-secondary items-center gap-2', isTwoCols ? 'md:grid-cols-3' : 'md:grid-cols-4')}>
                <span className="font-medium text-ink dark:text-ink-dark">Skills match (40%)</span>
                {candidates.map((cand) => {
                  const val = cand.result_json?.score_breakdown?.skills_match ?? 0;
                  return (
                    <div key={cand.id} className="tabular-nums font-medium text-ink dark:text-ink-dark">
                      {Math.round(val)}%
                    </div>
                  );
                })}
              </div>

              {/* Experience Relevance */}
              <div className={cn('grid grid-cols-1 p-3.5 text-secondary items-center gap-2', isTwoCols ? 'md:grid-cols-3' : 'md:grid-cols-4')}>
                <span className="font-medium text-ink dark:text-ink-dark">Experience relevance (25%)</span>
                {candidates.map((cand) => {
                  const val = cand.result_json?.score_breakdown?.experience_relevance ?? 0;
                  return (
                    <div key={cand.id} className="tabular-nums font-medium text-ink dark:text-ink-dark">
                      {Math.round(val)}%
                    </div>
                  );
                })}
              </div>

              {/* Education Fit */}
              <div className={cn('grid grid-cols-1 p-3.5 text-secondary items-center gap-2', isTwoCols ? 'md:grid-cols-3' : 'md:grid-cols-4')}>
                <span className="font-medium text-ink dark:text-ink-dark">Education fit (10%)</span>
                {candidates.map((cand) => {
                  const val = cand.result_json?.score_breakdown?.education_fit ?? 75;
                  return (
                    <div key={cand.id} className="tabular-nums font-medium text-ink dark:text-ink-dark">
                      {Math.round(val)}%
                    </div>
                  );
                })}
              </div>

              {/* Overall Relevance */}
              <div className={cn('grid grid-cols-1 p-3.5 text-secondary items-center gap-2', isTwoCols ? 'md:grid-cols-3' : 'md:grid-cols-4')}>
                <span className="font-medium text-ink dark:text-ink-dark">Overall relevance (15%)</span>
                {candidates.map((cand) => {
                  const val = cand.result_json?.score_breakdown?.overall_relevance ?? 0;
                  return (
                    <div key={cand.id} className="tabular-nums font-medium text-ink dark:text-ink-dark">
                      {Math.round(val)}%
                    </div>
                  );
                })}
              </div>

              {/* ML Project Quality */}
              <div className={cn('grid grid-cols-1 p-3.5 text-secondary items-center gap-2', isTwoCols ? 'md:grid-cols-3' : 'md:grid-cols-4')}>
                <span className="font-medium text-ink dark:text-ink-dark">ML project quality (10%)</span>
                {candidates.map((cand) => {
                  const val = cand.result_json?.score_breakdown?.ml_project_quality;
                  return (
                    <div key={cand.id} className="text-secondary text-ink-muted dark:text-ink-dark-muted">
                      {val !== null && val !== undefined ? `${Math.round(val)}%` : 'Redistributed'}
                    </div>
                  );
                })}
              </div>
            </div>
          </div>

          {/* Experience & Skills Matrix */}
          <div className="rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] overflow-hidden">
            <div className="px-4 py-2.5 bg-[#FAF8F5] dark:bg-[#262420] border-b border-[#E6E1D8] dark:border-[#2E2C28]">
              <h3 className="text-caption font-semibold text-ink-muted dark:text-ink-dark-muted">
                Experience & skills matrix
              </h3>
            </div>
            <div className="divide-y divide-[#E6E1D8] dark:divide-[#2E2C28]">
              {/* Years of Experience */}
              <div className={cn('grid grid-cols-1 p-3.5 text-secondary items-center gap-2', isTwoCols ? 'md:grid-cols-3' : 'md:grid-cols-4')}>
                <span className="font-medium text-ink dark:text-ink-dark">Experience years</span>
                {candidates.map((cand) => {
                  const yrs = cand.result_json?.years_of_experience;
                  const isMax = yrs !== undefined && yrs === maxExpYears && maxExpYears > 0;
                  return (
                    <div
                      key={cand.id}
                      className={cn(
                        'tabular-nums font-medium',
                        isMax ? 'text-[#1F5D50] dark:text-[#38A189]' : 'text-ink dark:text-ink-dark'
                      )}
                    >
                      {yrs !== undefined ? `${yrs} yrs` : 'N/A'}
                      {isMax && <span className="ml-1 text-caption text-ink-muted">(highest)</span>}
                    </div>
                  );
                })}
              </div>

              {/* Matched Skills */}
              <div className={cn('grid grid-cols-1 p-3.5 text-secondary items-start gap-2', isTwoCols ? 'md:grid-cols-3' : 'md:grid-cols-4')}>
                <span className="font-medium text-ink dark:text-ink-dark pt-1">Matched skills</span>
                {candidates.map((cand) => {
                  const skills = cand.result_json?.skills_found || [];
                  return (
                    <div key={cand.id} className="flex flex-wrap gap-1">
                      {skills.length > 0 ? (
                        skills.map((s, idx) => (
                          <span
                            key={idx}
                            className="px-2 py-0.5 text-caption rounded-[4px] bg-[#1F5D50]/10 text-[#1F5D50] dark:text-[#38A189]"
                          >
                            {s}
                          </span>
                        ))
                      ) : (
                        <span className="text-caption text-ink-muted dark:text-ink-dark-muted">None detected</span>
                      )}
                    </div>
                  );
                })}
              </div>

              {/* Missing Skills */}
              <div className={cn('grid grid-cols-1 p-3.5 text-secondary items-start gap-2', isTwoCols ? 'md:grid-cols-3' : 'md:grid-cols-4')}>
                <span className="font-medium text-ink dark:text-ink-dark pt-1">Missing skills</span>
                {candidates.map((cand) => {
                  const missing = cand.result_json?.missing_skills || [];
                  return (
                    <div key={cand.id} className="flex flex-wrap gap-1">
                      {missing.length > 0 ? (
                        missing.map((s, idx) => (
                          <span
                            key={idx}
                            className="px-2 py-0.5 text-caption rounded-[4px] bg-[#F4F1EA] dark:bg-[#2A2824] text-ink-muted dark:text-ink-dark-muted"
                          >
                            {s}
                          </span>
                        ))
                      ) : (
                        <span className="text-caption text-emerald-600 dark:text-emerald-400 font-medium">
                          All matched
                        </span>
                      )}
                    </div>
                  );
                })}
              </div>

              {/* ML Projects */}
              <div className={cn('grid grid-cols-1 p-3.5 text-secondary items-start gap-2', isTwoCols ? 'md:grid-cols-3' : 'md:grid-cols-4')}>
                <span className="font-medium text-ink dark:text-ink-dark pt-1">ML projects</span>
                {candidates.map((cand) => {
                  const projects = cand.result_json?.ml_projects || [];
                  const hasMl = cand.result_json?.has_ml_work || projects.length > 0;
                  return (
                    <div key={cand.id} className="space-y-1 text-secondary">
                      {hasMl ? (
                        projects.length > 0 ? (
                          projects.map((p, idx) => (
                            <div key={idx} className="p-2 rounded-[4px] bg-[#FAF8F5] dark:bg-[#1C1B18] border border-[#E6E1D8] dark:border-[#2E2C28]">
                              <p className="font-medium text-caption text-ink dark:text-ink-dark">{p.name}</p>
                              <p className="text-caption text-ink-muted dark:text-ink-dark-muted line-clamp-1">{p.what_it_did}</p>
                            </div>
                          ))
                        ) : (
                          <span className="text-caption text-[#1F5D50] dark:text-[#38A189] font-medium">
                            Verified ML experience
                          </span>
                        )
                      ) : (
                        <span className="text-caption text-ink-muted dark:text-ink-dark-muted">No ML work</span>
                      )}
                    </div>
                  );
                })}
              </div>
            </div>
          </div>

          {/* Strengths & Weaknesses Comparison */}
          <div className="rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] overflow-hidden">
            <div className="px-4 py-2.5 bg-[#FAF8F5] dark:bg-[#262420] border-b border-[#E6E1D8] dark:border-[#2E2C28]">
              <h3 className="text-caption font-semibold text-ink-muted dark:text-ink-dark-muted">
                Strengths & key concerns
              </h3>
            </div>
            <div className={cn('grid grid-cols-1 divide-y md:divide-y-0 md:divide-x divide-[#E6E1D8] dark:divide-[#2E2C28] p-4 gap-4', isTwoCols ? 'md:grid-cols-2' : 'md:grid-cols-3')}>
              {candidates.map((cand) => {
                const strengths = cand.result_json?.key_strengths || [];
                const concerns = cand.result_json?.concerns || [];
                return (
                  <div key={cand.id} className="space-y-3">
                    <div>
                      <span className="text-caption font-semibold text-ink-muted dark:text-ink-dark-muted block mb-1">
                        Strengths
                      </span>
                      <ul className="text-secondary text-ink dark:text-ink-dark space-y-1">
                        {strengths.length > 0 ? (
                          strengths.map((str, idx) => (
                            <li key={idx} className="flex items-start gap-1.5">
                              <span className="text-[#1F5D50] dark:text-[#38A189]">•</span>
                              <span>{str}</span>
                            </li>
                          ))
                        ) : (
                          <li className="text-ink-muted dark:text-ink-dark-muted text-caption">No specific strengths recorded.</li>
                        )}
                      </ul>
                    </div>

                    <div>
                      <span className="text-caption font-semibold text-ink-muted dark:text-ink-dark-muted block mb-1">
                        Concerns / Gaps
                      </span>
                      <ul className="text-secondary text-ink-muted dark:text-ink-dark-muted space-y-1">
                        {concerns.length > 0 ? (
                          concerns.map((con, idx) => (
                            <li key={idx} className="flex items-start gap-1.5">
                              <span className="text-amber-600 dark:text-amber-400">•</span>
                              <span>{con}</span>
                            </li>
                          ))
                        ) : (
                          <li className="text-caption">No critical concerns identified.</li>
                        )}
                      </ul>
                    </div>
                  </div>
                );
              })}
            </div>
          </div>
        </div>

        {/* Footer */}
        <div className="px-6 py-3 border-t border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] flex justify-end shrink-0">
          <Button variant="secondary" size="sm" onClick={onClose}>
            Close comparison
          </Button>
        </div>
      </div>
    </div>
  );
};
