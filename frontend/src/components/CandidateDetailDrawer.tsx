import React, { useState, useEffect, useRef } from 'react';
import {
  X,
  ChevronDown,
  ChevronUp,
  RefreshCw,
  Trash2,
  Loader2,
  AlertCircle,
  BookOpen,
  Briefcase,
  Star,
  UserCheck,
  Sparkles,
} from 'lucide-react';
import { CandidateDetail, reviewCandidate } from '../api/candidates';
import { RecommendationBadge } from './ui/Badge';
import { Button } from './ui/Button';
import { cn } from '../lib/utils';
import { useCandidateActions } from '../hooks/useCandidateActions';

export interface CandidateDetailDrawerProps {
  isOpen: boolean;
  onClose: () => void;
  candidateDetail?: CandidateDetail;
  isLoading: boolean;
  candidateIds?: number[];
  onSelectCandidate?: (id: number) => void;
  actions?: ReturnType<typeof useCandidateActions>;
  onReanalyze?: (id: number) => void;
  isReanalyzing?: boolean;
  onDelete?: (id: number) => void;
  onCandidateUpdated?: () => void;
}

export const CandidateDetailDrawer: React.FC<CandidateDetailDrawerProps> = ({
  isOpen,
  onClose,
  candidateDetail,
  isLoading,
  onReanalyze,
  isReanalyzing = false,
  onDelete,
  candidateIds,
  onSelectCandidate,
  onCandidateUpdated,
  actions,
}) => {
  // Collapsible section states
  const [collapsed, setCollapsed] = useState<Record<string, boolean>>({});
  const [summaryExpanded, setSummaryExpanded] = useState(false);

  // Candidate name for actions & display
  const candidateName =
    candidateDetail?.result_json?.candidate_name || candidateDetail?.filename || 'Candidate';
  const effectiveIsReanalyzing = actions ? actions.isRescreening : isReanalyzing;

  const handleReanalyzeClick = () => {
    if (!candidateDetail) return;
    if (actions) {
      actions.requestRescreen({ id: candidateDetail.id, name: candidateName });
    } else if (onReanalyze) {
      onReanalyze(candidateDetail.id);
    }
  };

  const handleDeleteClick = () => {
    if (!candidateDetail) return;
    if (actions) {
      actions.requestDelete({ id: candidateDetail.id, name: candidateName });
    } else if (onDelete) {
      onDelete(candidateDetail.id);
    }
  };

  // HR Review local form state
  const [hrStatus, setHrStatus] = useState<'Shortlist' | 'Maybe' | 'Reject' | ''>('');
  const [hrNotes, setHrNotes] = useState('');
  const [isSavingReview, setIsSavingReview] = useState(false);
  const [reviewMessage, setReviewMessage] = useState<string | null>(null);

  const drawerRef = useRef<HTMLDivElement>(null);

  // Sync state whenever candidateDetail changes
  useEffect(() => {
    if (candidateDetail) {
      setHrStatus((candidateDetail.hr_override_status as any) || '');
      setHrNotes(candidateDetail.hr_notes || '');
      setReviewMessage(null);
    }
  }, [candidateDetail?.id, candidateDetail?.hr_override_status, candidateDetail?.hr_notes]);

  // Keyboard navigation & Focus trapping
  useEffect(() => {
    if (!isOpen) return;

    const handleKeyDown = (e: KeyboardEvent) => {
      // Don't hijack arrow keys if user is typing in the textarea
      const target = e.target as HTMLElement;
      const isInput = target?.tagName === 'INPUT' || target?.tagName === 'TEXTAREA';

      if (e.key === 'Escape') {
        onClose();
      } else if (!isInput && e.key === 'ArrowUp' && candidateIds && onSelectCandidate && candidateDetail) {
        const idx = candidateIds.indexOf(candidateDetail.id);
        if (idx > 0) {
          e.preventDefault();
          onSelectCandidate(candidateIds[idx - 1]);
        }
      } else if (!isInput && e.key === 'ArrowDown' && candidateIds && onSelectCandidate && candidateDetail) {
        const idx = candidateIds.indexOf(candidateDetail.id);
        if (idx !== -1 && idx < candidateIds.length - 1) {
          e.preventDefault();
          onSelectCandidate(candidateIds[idx + 1]);
        }
      }
    };

    window.addEventListener('keydown', handleKeyDown);
    return () => window.removeEventListener('keydown', handleKeyDown);
  }, [isOpen, candidateIds, onSelectCandidate, candidateDetail, onClose]);

  const toggleSection = (section: string) => {
    setCollapsed((prev) => ({ ...prev, [section]: !prev[section] }));
  };

  const handleSaveReview = async () => {
    if (!candidateDetail) return;
    setIsSavingReview(true);
    try {
      if (actions) {
        await actions.saveReview({
          candidateId: candidateDetail.id,
          hr_override_status: hrStatus ? hrStatus : null,
          hr_notes: hrNotes.trim() ? hrNotes.trim() : null,
        });
      } else {
        await reviewCandidate(candidateDetail.id, {
          hr_override_status: hrStatus ? hrStatus : null,
          hr_notes: hrNotes.trim() ? hrNotes.trim() : null,
        });
      }
      setReviewMessage('Review saved');
      setTimeout(() => setReviewMessage(null), 2500);
      if (onCandidateUpdated) {
        onCandidateUpdated();
      }
    } catch (err) {
      console.error('Failed to save review:', err);
      setReviewMessage('Failed to save review');
    } finally {
      setIsSavingReview(false);
    }
  };

  if (!isOpen) return null;

  const result = candidateDetail?.result_json;
  const breakdown = result?.score_breakdown;
  const currentIndex = candidateIds && candidateDetail ? candidateIds.indexOf(candidateDetail.id) : -1;
  const totalCount = candidateIds?.length ?? 0;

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
        ref={drawerRef}
        className="relative w-full max-w-xl h-full bg-[#FAF8F5] dark:bg-[#1C1B18] text-ink dark:text-ink-dark border-l border-[#E6E1D8] dark:border-[#2E2C28] shadow-2xl flex flex-col z-10 animate-in slide-in-from-right duration-150"
      >
        {/* Header */}
        <div className="px-6 py-4 border-b border-[#E6E1D8] dark:border-[#2E2C28] flex items-center justify-between shrink-0 bg-white dark:bg-[#201F1C]">
          <div className="min-w-0 pr-3">
            <div className="flex items-center gap-2">
              <span className="text-caption text-ink-muted dark:text-ink-dark-muted font-medium">
                Candidate profile
              </span>
              {totalCount > 1 && currentIndex !== -1 && (
                <span className="text-caption px-1.5 py-0.2 rounded bg-[#F4F1EA] dark:bg-[#2A2824] text-ink-muted dark:text-ink-dark-muted tabular-nums">
                  {currentIndex + 1} of {totalCount} (↑/↓ to cycle)
                </span>
              )}
            </div>
            <h2 className="text-section-title font-semibold tracking-tight text-ink dark:text-ink-dark truncate mt-0.5">
              {result?.candidate_name || candidateDetail?.filename || 'Candidate'}
            </h2>
            <p className="text-secondary text-ink-muted dark:text-ink-dark-muted truncate mt-0.5">
              {result?.candidate_email || candidateDetail?.filename}
              {result?.candidate_phone && ` • ${result.candidate_phone}`}
            </p>
          </div>
          <button
            onClick={onClose}
            className="p-1.5 rounded-[6px] text-ink-muted hover:text-ink dark:text-ink-dark-muted dark:hover:text-ink-dark hover:bg-[#F4F1EA] dark:hover:bg-[#262420] transition-colors"
            aria-label="Close drawer"
          >
            <X className="w-4 h-4" />
          </button>
        </div>

        {/* Scrollable Body */}
        <div className="flex-1 overflow-y-auto p-6 space-y-5">
          {isLoading ? (
            <div className="py-20 text-center space-y-2">
              <Loader2 className="w-6 h-6 text-[#1F5D50] animate-spin mx-auto" />
              <p className="text-secondary text-ink-muted dark:text-ink-dark-muted">Loading screening analysis...</p>
            </div>
          ) : candidateDetail?.status === 'failed' ? (
            <div className="p-4 rounded-[6px] border border-[#FECACA] dark:border-[#4A2424] bg-[#FEF2F2] dark:bg-[#2E1818] text-[#B91C1C] dark:text-[#F87171] text-secondary space-y-2.5">
              <p className="font-semibold text-body">Screening failed</p>
              <p className="text-caption bg-white dark:bg-[#201F1C] p-2.5 rounded-[4px] border border-[#FECACA] dark:border-[#4A2424]">
                {candidateDetail.error_message || 'Gemini error: Disconnected without response'}
              </p>
              <p className="text-ink-muted dark:text-ink-dark-muted">
                You can retry screening with the fallback model:
              </p>
              <Button
                variant="primary"
                size="sm"
                onClick={handleReanalyzeClick}
                isLoading={effectiveIsReanalyzing}
              >
                <RefreshCw className={cn('w-3.5 h-3.5', effectiveIsReanalyzing && 'animate-spin')} />
                <span>Retry screening</span>
              </Button>
            </div>
          ) : result ? (
            <>
              {/* Score & Verdict Banner */}
              <div className="p-5 rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C]">
                <div className="flex items-baseline justify-between">
                  <div>
                    <span className="text-caption text-ink-muted dark:text-ink-dark-muted block">Overall score</span>
                    <div className="flex items-baseline gap-1 mt-1">
                      <span className="font-serif text-drawer-score font-light tabular-nums text-ink dark:text-ink-dark">
                        {Math.round(candidateDetail.score ?? 0)}
                      </span>
                      <span className="text-caption text-ink-muted dark:text-ink-dark-muted font-normal">/100</span>
                    </div>
                  </div>

                  <div className="text-right">
                    <span className="text-caption text-ink-muted dark:text-ink-dark-muted block mb-1">
                      Verdict
                    </span>
                    <div className="flex items-center gap-1.5 justify-end">
                      <RecommendationBadge recommendation={candidateDetail.hr_override_status || candidateDetail.recommendation} size="md" />
                      {candidateDetail.hr_override_status && (
                        <span className="text-caption px-1.5 py-0.5 rounded bg-[#F4F1EA] dark:bg-[#2A2824] text-ink-muted dark:text-ink-dark-muted font-medium">
                          edited
                        </span>
                      )}
                    </div>
                    {candidateDetail.hr_override_status && (
                      <span className="text-caption text-ink-muted dark:text-ink-dark-muted block mt-1">
                        AI verdict: {candidateDetail.recommendation}
                      </span>
                    )}
                  </div>
                </div>

                <div className="mt-4 pt-3 border-t border-[#E6E1D8] dark:border-[#2E2C28] flex items-center justify-between text-caption text-ink-muted dark:text-ink-dark-muted">
                  <span className="inline-flex items-center gap-1.5 px-2 py-0.5 rounded-[4px] bg-[#FAF8F5] dark:bg-[#262420] border border-[#E6E1D8] dark:border-[#2E2C28] font-mono text-[11px]">
                    <Sparkles className="w-3 h-3 text-[#1F5D50] dark:text-[#38A189]" />
                    Model: {result.model_used || candidateDetail.result_json?.model_used || 'gemini-3-flash-preview'}
                  </span>
                  {result.has_ml_work && (
                    <span className="inline-flex items-center gap-1 text-[#1F5D50] dark:text-[#38A189] font-medium">
                      ML project verified
                    </span>
                  )}
                </div>

                {/* Prompt Injection / Suspicious Alert */}
                {result.suspicious_content && (
                  <div className="mt-3 p-3 rounded-[4px] bg-[#FEF2F2] dark:bg-[#2E1818] border border-[#FECACA] dark:border-[#4A2424] text-[#B91C1C] dark:text-[#F87171] text-secondary">
                    <p className="font-semibold flex items-center gap-1.5">
                      <AlertCircle className="w-3.5 h-3.5 shrink-0" />
                      <span>Suspicious instruction detected:</span>
                    </p>
                    <p className="mt-1 text-caption">{result.suspicious_content}</p>
                  </div>
                )}
              </div>

              {/* HR Review & Override Section */}
              <div className="p-4 rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] space-y-3">
                <div className="flex items-center justify-between">
                  <span className="text-caption font-semibold text-ink dark:text-ink-dark flex items-center gap-1.5">
                    <UserCheck className="w-3.5 h-3.5 text-[#1F5D50] dark:text-[#38A189]" />
                    <span>Recruiter review & override</span>
                  </span>
                  {candidateDetail.reviewed_at && (
                    <span className="text-caption text-ink-muted dark:text-ink-dark-muted tabular-nums">
                      Reviewed {new Date(candidateDetail.reviewed_at).toLocaleDateString()}
                    </span>
                  )}
                </div>

                <div className="space-y-1.5">
                  <span className="text-caption text-ink-muted dark:text-ink-dark-muted block">
                    Override status (AI recommendation is preserved)
                  </span>
                  <div className="flex flex-wrap items-center gap-2">
                    {(['Shortlist', 'Maybe', 'Reject'] as const).map((status) => (
                      <button
                        key={status}
                        type="button"
                        onClick={() => setHrStatus(hrStatus === status ? '' : status)}
                        className={cn(
                          'px-2.5 py-1 text-secondary rounded-[4px] border font-medium transition-colors',
                          hrStatus === status
                            ? 'border-[#1F5D50] bg-[#1F5D50] text-white dark:bg-[#34A08B] dark:border-[#34A08B]'
                            : 'border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#1C1B18] text-ink dark:text-ink-dark hover:bg-[#FAF8F5] dark:hover:bg-[#262420]'
                        )}
                      >
                        {status}
                      </button>
                    ))}
                    {hrStatus && (
                      <button
                        type="button"
                        onClick={() => setHrStatus('')}
                        className="text-caption text-ink-muted hover:text-ink underline ml-1"
                      >
                        Reset to AI
                      </button>
                    )}
                  </div>
                </div>

                <div className="space-y-1.5">
                  <label className="text-caption text-ink-muted dark:text-ink-dark-muted block">
                    Review notes
                  </label>
                  <textarea
                    value={hrNotes}
                    onChange={(e) => setHrNotes(e.target.value)}
                    placeholder="Private evaluation notes, interview impressions, or reasons for override..."
                    rows={2}
                    className="w-full text-secondary p-2.5 rounded-[4px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-[#FAF8F5] dark:bg-[#1C1B18] text-ink dark:text-ink-dark placeholder:text-ink-muted/60 focus:outline-none focus:ring-1 focus:ring-[#1F5D50]"
                  />
                </div>

                <div className="flex items-center justify-between pt-1">
                  <span className="text-caption text-[#1F5D50] dark:text-[#38A189] font-medium">
                    {reviewMessage}
                  </span>
                  <Button
                    variant="primary"
                    size="sm"
                    onClick={handleSaveReview}
                    isLoading={isSavingReview}
                  >
                    Save review
                  </Button>
                </div>
              </div>

              {/* Sub-Score Breakdown (Code Computed) */}
              {breakdown && (
                <div className="rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] overflow-hidden">
                  <button
                    onClick={() => toggleSection('subscores')}
                    className="w-full px-4 py-3 flex items-center justify-between text-secondary font-semibold text-ink dark:text-ink-dark hover:bg-[#F4F1EA]/50 dark:hover:bg-[#262420]/50 transition-colors"
                  >
                    <span>Sub-score breakdown</span>
                    <div className="flex items-center gap-2">
                      {breakdown.ml_redistributed && (
                        <span className="text-caption text-ink-muted dark:text-ink-dark-muted font-normal italic">
                          (10% ML redistributed)
                        </span>
                      )}
                      {collapsed['subscores'] ? (
                        <ChevronDown className="w-3.5 h-3.5 text-ink-muted" />
                      ) : (
                        <ChevronUp className="w-3.5 h-3.5 text-ink-muted" />
                      )}
                    </div>
                  </button>

                  {!collapsed['subscores'] && (
                    <div className="p-4 pt-1 border-t border-[#E6E1D8] dark:border-[#2E2C28] space-y-3">
                      {/* Skills match (40%) */}
                      <div className="space-y-1">
                        <div className="flex justify-between text-secondary">
                          <span className="text-ink-muted dark:text-ink-dark-muted">Skills match (40%)</span>
                          <span className="tabular-nums font-medium text-ink dark:text-ink-dark">
                            {Math.round(breakdown.skills_match ?? breakdown.skill_score ?? 0)}%
                          </span>
                        </div>
                        <div className="h-[3px] w-full bg-[#E6E1D8] dark:bg-[#2E2C28] rounded-full overflow-hidden">
                          <div
                            className="h-full bg-[#1F5D50] dark:bg-[#34A08B] rounded-full transition-all duration-150"
                            style={{
                              width: `${Math.min(100, Math.max(0, breakdown.skills_match ?? breakdown.skill_score ?? 0))}%`,
                            }}
                          />
                        </div>
                      </div>

                      {/* Experience relevance (25%) */}
                      <div className="space-y-1">
                        <div className="flex justify-between text-secondary">
                          <span className="text-ink-muted dark:text-ink-dark-muted">Experience relevance (25%)</span>
                          <span className="tabular-nums font-medium text-ink dark:text-ink-dark">
                            {Math.round(breakdown.experience_relevance ?? breakdown.experience_score ?? 0)}%
                          </span>
                        </div>
                        <div className="h-[3px] w-full bg-[#E6E1D8] dark:bg-[#2E2C28] rounded-full overflow-hidden">
                          <div
                            className="h-full bg-[#1F5D50] dark:bg-[#34A08B] rounded-full transition-all duration-150"
                            style={{
                              width: `${Math.min(100, Math.max(0, breakdown.experience_relevance ?? breakdown.experience_score ?? 0))}%`,
                            }}
                          />
                        </div>
                      </div>

                      {/* Education fit (10%) */}
                      <div className="space-y-1">
                        <div className="flex justify-between text-secondary">
                          <span className="text-ink-muted dark:text-ink-dark-muted">Education fit (10%)</span>
                          <span className="tabular-nums font-medium text-ink dark:text-ink-dark">
                            {Math.round(breakdown.education_fit ?? 75)}%
                          </span>
                        </div>
                        <div className="h-[3px] w-full bg-[#E6E1D8] dark:bg-[#2E2C28] rounded-full overflow-hidden">
                          <div
                            className="h-full bg-[#1F5D50] dark:bg-[#34A08B] rounded-full transition-all duration-150"
                            style={{
                              width: `${Math.min(100, Math.max(0, breakdown.education_fit ?? 75))}%`,
                            }}
                          />
                        </div>
                      </div>

                      {/* Overall relevance (15%) */}
                      <div className="space-y-1">
                        <div className="flex justify-between text-secondary">
                          <span className="text-ink-muted dark:text-ink-dark-muted">Overall relevance (15%)</span>
                          <span className="tabular-nums font-medium text-ink dark:text-ink-dark">
                            {Math.round(breakdown.overall_relevance ?? breakdown.ai_score ?? 0)}%
                          </span>
                        </div>
                        <div className="h-[3px] w-full bg-[#E6E1D8] dark:bg-[#2E2C28] rounded-full overflow-hidden">
                          <div
                            className="h-full bg-[#1F5D50] dark:bg-[#34A08B] rounded-full transition-all duration-150"
                            style={{
                              width: `${Math.min(100, Math.max(0, breakdown.overall_relevance ?? breakdown.ai_score ?? 0))}%`,
                            }}
                          />
                        </div>
                      </div>

                      {/* ML Project Quality (10%) */}
                      <div className="space-y-1">
                        <div className="flex justify-between text-secondary">
                          <span className="text-ink-muted dark:text-ink-dark-muted">ML project quality (10%)</span>
                          <span className="tabular-nums font-medium text-ink dark:text-ink-dark">
                            {breakdown.ml_project_quality !== null && breakdown.ml_project_quality !== undefined
                              ? `${Math.round(breakdown.ml_project_quality)}%`
                              : 'Redistributed'}
                          </span>
                        </div>
                        <div className="h-[3px] w-full bg-[#E6E1D8] dark:bg-[#2E2C28] rounded-full overflow-hidden">
                          <div
                            className="h-full bg-[#1F5D50] dark:bg-[#34A08B] rounded-full transition-all duration-150"
                            style={{
                              width: `${
                                breakdown.ml_project_quality !== null && breakdown.ml_project_quality !== undefined
                                  ? Math.min(100, Math.max(0, breakdown.ml_project_quality))
                                  : 0
                              }%`,
                            }}
                          />
                        </div>
                      </div>
                    </div>
                  )}
                </div>
              )}

              {/* Summary clamped to 3 lines with 'Read more' */}
              <div className="p-4 rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] space-y-2">
                <span className="text-caption font-semibold text-ink-muted dark:text-ink-dark-muted block">
                  Evaluation summary
                </span>
                <p
                  className={cn(
                    'text-body text-ink dark:text-ink-dark leading-relaxed transition-all duration-150',
                    !summaryExpanded && 'line-clamp-3'
                  )}
                >
                  {result.summary}
                </p>
                {result.summary && result.summary.length > 180 && (
                  <button
                    onClick={() => setSummaryExpanded(!summaryExpanded)}
                    className="text-secondary font-medium text-[#1F5D50] dark:text-[#38A189] hover:underline pt-1"
                  >
                    {summaryExpanded ? 'Show less' : 'Read more'}
                  </button>
                )}

                {result.reasoning && (
                  <div className="pt-2 mt-2 border-t border-[#E6E1D8] dark:border-[#2E2C28] text-secondary text-ink-muted dark:text-ink-dark-muted">
                    <span className="font-semibold text-ink dark:text-ink-dark block mb-0.5">AI Reasoning:</span>
                    <p className="leading-relaxed">{result.reasoning}</p>
                  </div>
                )}
              </div>

              {/* ML Projects Section (Collapsible, shown only if has_ml_work) */}
              {(result.has_ml_work || (result.ml_projects && result.ml_projects.length > 0)) && (
                <div className="rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] overflow-hidden">
                  <button
                    onClick={() => toggleSection('mlProjects')}
                    className="w-full px-4 py-3 flex items-center justify-between text-secondary font-semibold text-ink dark:text-ink-dark hover:bg-[#F4F1EA]/50 dark:hover:bg-[#262420]/50 transition-colors"
                  >
                    <div className="flex items-center gap-2">
                      <span>ML & AI projects</span>
                      <span className="text-caption px-1.5 py-0.2 rounded border border-[#E6E1D8] dark:border-[#2E2C28] text-ink-muted dark:text-ink-dark-muted">
                        {result.ml_projects?.length || 0}
                      </span>
                    </div>
                    {collapsed['mlProjects'] ? (
                      <ChevronDown className="w-3.5 h-3.5 text-ink-muted" />
                    ) : (
                      <ChevronUp className="w-3.5 h-3.5 text-ink-muted" />
                    )}
                  </button>

                  {!collapsed['mlProjects'] && (
                    <div className="p-4 pt-2 border-t border-[#E6E1D8] dark:border-[#2E2C28] space-y-3">
                      {result.ml_projects?.map((proj, i) => (
                        <div
                          key={i}
                          className="p-3.5 rounded-[4px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-[#FAF8F5] dark:bg-[#1C1B18] space-y-2"
                        >
                          <div className="flex items-baseline justify-between gap-2">
                            <span className="font-medium text-body text-ink dark:text-ink-dark">
                              {proj.name}
                            </span>
                            <div className="flex items-center gap-0.5 text-amber-500 shrink-0">
                              {Array.from({ length: 5 }).map((_, starIdx) => (
                                <Star
                                  key={starIdx}
                                  className={cn(
                                    'w-3.5 h-3.5',
                                    starIdx < proj.quality_rating
                                      ? 'fill-amber-400 text-amber-400'
                                      : 'text-[#D6D1C7] dark:text-[#4A4740]'
                                  )}
                                />
                              ))}
                            </div>
                          </div>

                          <p className="text-secondary text-ink dark:text-ink-dark">{proj.what_it_did}</p>

                          {proj.tools && proj.tools.length > 0 && (
                            <div className="flex flex-wrap gap-1 pt-1">
                              {proj.tools.map((t, idx) => (
                                <span
                                  key={idx}
                                  className="text-caption px-2 py-0.5 rounded-[4px] bg-[#EAE6DF] dark:bg-[#2E2C28] text-ink dark:text-ink-dark"
                                >
                                  {t}
                                </span>
                              ))}
                            </div>
                          )}

                          {proj.real_world_impact && (
                            <p className="text-secondary text-ink-muted dark:text-ink-dark-muted italic">
                              Impact: {proj.real_world_impact}
                            </p>
                          )}
                        </div>
                      ))}
                    </div>
                  )}
                </div>
              )}

              {/* Skills Section (Collapsible) */}
              <div className="rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] overflow-hidden">
                <button
                  onClick={() => toggleSection('skills')}
                  className="w-full px-4 py-3 flex items-center justify-between text-secondary font-semibold text-ink dark:text-ink-dark hover:bg-[#F4F1EA]/50 dark:hover:bg-[#262420]/50 transition-colors"
                >
                  <div className="flex items-center gap-2">
                    <span>Skills analysis</span>
                    <span className="text-caption px-1.5 py-0.2 rounded border border-[#E6E1D8] dark:border-[#2E2C28] text-ink-muted dark:text-ink-dark-muted">
                      {result.skills_found?.length || 0} matched
                    </span>
                  </div>
                  {collapsed['skills'] ? (
                    <ChevronDown className="w-3.5 h-3.5 text-ink-muted" />
                  ) : (
                    <ChevronUp className="w-3.5 h-3.5 text-ink-muted" />
                  )}
                </button>

                {!collapsed['skills'] && (
                  <div className="p-4 pt-2 border-t border-[#E6E1D8] dark:border-[#2E2C28] space-y-3">
                    <div>
                      <span className="text-caption font-medium text-ink-muted dark:text-ink-dark-muted block mb-1.5">
                        Matched skills
                      </span>
                      <div className="flex flex-wrap gap-1.5">
                        {result.skills_found?.map((s, i) => (
                          <span
                            key={i}
                            className="px-2.5 py-1 text-secondary rounded-[4px] bg-[#1F5D50]/10 text-[#1F5D50] dark:text-[#38A189] font-medium"
                          >
                            {s}
                          </span>
                        ))}
                      </div>
                    </div>

                    {result.missing_skills && result.missing_skills.length > 0 && (
                      <div>
                        <span className="text-caption font-medium text-ink-muted dark:text-ink-dark-muted block mb-1.5">
                          Missing skills
                        </span>
                        <div className="flex flex-wrap gap-1.5">
                          {result.missing_skills.map((s, i) => (
                            <span
                              key={i}
                              className="px-2.5 py-1 text-secondary rounded-[4px] bg-[#F4F1EA] dark:bg-[#2A2824] text-ink-muted dark:text-ink-dark-muted"
                            >
                              {s}
                            </span>
                          ))}
                        </div>
                      </div>
                    )}
                  </div>
                )}
              </div>

              {/* Strengths & Concerns (Collapsible) */}
              <div className="rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] overflow-hidden">
                <button
                  onClick={() => toggleSection('strengths')}
                  className="w-full px-4 py-3 flex items-center justify-between text-secondary font-semibold text-ink dark:text-ink-dark hover:bg-[#F4F1EA]/50 dark:hover:bg-[#262420]/50 transition-colors"
                >
                  <span>Strengths & concerns</span>
                  {collapsed['strengths'] ? (
                    <ChevronDown className="w-3.5 h-3.5 text-ink-muted" />
                  ) : (
                    <ChevronUp className="w-3.5 h-3.5 text-ink-muted" />
                  )}
                </button>

                {!collapsed['strengths'] && (
                  <div className="p-4 pt-2 border-t border-[#E6E1D8] dark:border-[#2E2C28] space-y-3">
                    <div>
                      <span className="text-caption font-medium text-ink-muted dark:text-ink-dark-muted block mb-1">
                        Key strengths
                      </span>
                      <ul className="text-secondary text-ink dark:text-ink-dark space-y-1">
                        {result.key_strengths?.map((str, i) => (
                          <li key={i} className="flex items-start gap-1.5">
                            <span className="text-[#1F5D50] dark:text-[#38A189]">•</span>
                            <span>{str}</span>
                          </li>
                        ))}
                      </ul>
                    </div>

                    {result.concerns && result.concerns.length > 0 && (
                      <div className="pt-2 border-t border-[#E6E1D8] dark:border-[#2E2C28]">
                        <span className="text-caption font-medium text-ink-muted dark:text-ink-dark-muted block mb-1">
                          Areas to probe
                        </span>
                        <ul className="text-secondary text-ink-muted dark:text-ink-dark-muted space-y-1">
                          {result.concerns.map((con, i) => (
                            <li key={i} className="flex items-start gap-1.5">
                              <span className="text-amber-600 dark:text-amber-400">•</span>
                              <span>{con}</span>
                            </li>
                          ))}
                        </ul>
                      </div>
                    )}
                  </div>
                )}
              </div>

              {/* Experience (Collapsible) */}
              <div className="rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] overflow-hidden">
                <button
                  onClick={() => toggleSection('experience')}
                  className="w-full px-4 py-3 flex items-center justify-between text-secondary font-semibold text-ink dark:text-ink-dark hover:bg-[#F4F1EA]/50 dark:hover:bg-[#262420]/50 transition-colors"
                >
                  <div className="flex items-center gap-1.5">
                    <Briefcase className="w-3.5 h-3.5 text-ink-muted" />
                    <span>Work experience</span>
                  </div>
                  {collapsed['experience'] ? (
                    <ChevronDown className="w-3.5 h-3.5 text-ink-muted" />
                  ) : (
                    <ChevronUp className="w-3.5 h-3.5 text-ink-muted" />
                  )}
                </button>

                {!collapsed['experience'] && (
                  <div className="p-4 pt-2 border-t border-[#E6E1D8] dark:border-[#2E2C28] space-y-3">
                    {result.experience?.map((exp, i) => (
                      <div
                        key={i}
                        className="p-3.5 rounded-[4px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-[#FAF8F5] dark:bg-[#1C1B18] space-y-1"
                      >
                        <div className="flex items-baseline justify-between">
                          <span className="font-medium text-body text-ink dark:text-ink-dark">
                            {exp.title}
                          </span>
                          <span className="text-caption text-ink-muted dark:text-ink-dark-muted tabular-nums">
                            {exp.duration}
                          </span>
                        </div>
                        <p className="text-secondary text-[#1F5D50] dark:text-[#38A189]">{exp.company}</p>
                        {exp.highlights && exp.highlights.length > 0 && (
                          <ul className="text-secondary text-ink-muted dark:text-ink-dark-muted space-y-1 pt-1">
                            {exp.highlights.map((hl, j) => (
                              <li key={j} className="flex items-start gap-1.5">
                                <span>•</span>
                                <span>{hl}</span>
                              </li>
                            ))}
                          </ul>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>

              {/* Education (Collapsible) */}
              <div className="rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] overflow-hidden">
                <button
                  onClick={() => toggleSection('education')}
                  className="w-full px-4 py-3 flex items-center justify-between text-secondary font-semibold text-ink dark:text-ink-dark hover:bg-[#F4F1EA]/50 dark:hover:bg-[#262420]/50 transition-colors"
                >
                  <div className="flex items-center gap-1.5">
                    <BookOpen className="w-3.5 h-3.5 text-ink-muted" />
                    <span>Education</span>
                  </div>
                  {collapsed['education'] ? (
                    <ChevronDown className="w-3.5 h-3.5 text-ink-muted" />
                  ) : (
                    <ChevronUp className="w-3.5 h-3.5 text-ink-muted" />
                  )}
                </button>

                {!collapsed['education'] && (
                  <div className="p-4 pt-2 border-t border-[#E6E1D8] dark:border-[#2E2C28] space-y-2">
                    {result.education?.map((edu, i) => (
                      <div
                        key={i}
                        className="p-3 rounded-[4px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-[#FAF8F5] dark:bg-[#1C1B18] flex items-baseline justify-between"
                      >
                        <div>
                          <p className="font-medium text-body text-ink dark:text-ink-dark">{edu.degree}</p>
                          <p className="text-secondary text-ink-muted dark:text-ink-dark-muted">{edu.institution}</p>
                        </div>
                        {edu.year && (
                          <span className="text-caption text-ink-muted dark:text-ink-dark-muted tabular-nums">
                            {edu.year}
                          </span>
                        )}
                      </div>
                    ))}
                  </div>
                )}
              </div>
            </>
          ) : null}
        </div>

        {/* Footer */}
        {candidateDetail && (
          <div className="px-6 py-3.5 border-t border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] flex items-center justify-between shrink-0">
            <Button
              variant="secondary"
              size="sm"
              onClick={handleReanalyzeClick}
              isLoading={effectiveIsReanalyzing}
            >
              <RefreshCw className={cn('w-3.5 h-3.5', effectiveIsReanalyzing && 'animate-spin')} />
              <span>{effectiveIsReanalyzing ? 'Re-screening...' : 'Re-screen'}</span>
            </Button>
            <Button
              variant="danger"
              size="sm"
              onClick={handleDeleteClick}
            >
              <Trash2 className="w-3.5 h-3.5" />
              <span>Delete</span>
            </Button>
          </div>
        )}
      </div>
    </div>
  );
};
