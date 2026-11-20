import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  Briefcase,
  Upload,
  Plus,
  RefreshCw,
  Loader2,
  CheckCircle2,
  HelpCircle,
  X,
  ArrowRight,
  UserCheck,
  AlertCircle,
  Clock,
  Sparkles,
} from 'lucide-react';

import { getDashboardSummary, DashboardSummaryResponse } from '../api/dashboard';
import { getCandidateDetail, CandidateDetail } from '../api/candidates';
import { useCandidateActions } from '../hooks/useCandidateActions';
import { useAuth } from '../hooks/useAuth';
import { formatRelativeTime } from '../lib/utils';

import { Button } from '../components/ui/Button';
import { RecommendationBadge } from '../components/ui/Badge';
import { CandidateDetailDrawer } from '../components/CandidateDetailDrawer';
import { CandidateActionModals } from '../components/CandidateActionModals';
import { CreateJobModal } from '../components/CreateJobModal';
import { JobPickerModal } from '../components/JobPickerModal';
import { ScoringExplanationModal } from '../components/ScoringExplanationModal';

export const DashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const { user } = useAuth();
  const userId = user?.id || 'guest';

  useEffect(() => {
    document.title = 'Techwave CV Screener | Dashboard';
  }, []);

  // Modals state
  const [selectedCandidateId, setSelectedCandidateId] = useState<number | null>(null);
  const [isCreateJobOpen, setIsCreateJobOpen] = useState(false);
  const [isJobPickerOpen, setIsJobPickerOpen] = useState(false);
  const [isScoringHelpOpen, setIsScoringHelpOpen] = useState(false);

  // Onboarding checklist dismissal stored per user.id
  const dismissKey = `cv_screener_onboarding_dismissed_${userId}`;
  const exportKey = `cv_screener_has_exported_${userId}`;

  const [isOnboardingDismissed, setIsOnboardingDismissed] = useState<boolean>(() => {
    try {
      return localStorage.getItem(dismissKey) === 'true';
    } catch {
      return false;
    }
  });

  const [hasExported] = useState<boolean>(() => {
    try {
      return localStorage.getItem(exportKey) === 'true';
    } catch {
      return false;
    }
  });

  const handleDismissOnboarding = () => {
    setIsOnboardingDismissed(true);
    try {
      localStorage.setItem(dismissKey, 'true');
    } catch {}
  };

  // Shared Candidate Actions (Re-screen, Delete, HR Review)
  const candidateActions = useCandidateActions({
    onCandidateDeleted: (id) => {
      if (selectedCandidateId === id) setSelectedCandidateId(null);
    },
  });

  // Query Dashboard Summary (single fast query, no server-side cache)
  const {
    data: summary,
    isLoading: summaryLoading,
  } = useQuery<DashboardSummaryResponse>({
    queryKey: ['dashboard-summary'],
    queryFn: getDashboardSummary,
  });

  // Query Candidate Detail when drawer is opened
  const { data: candidateDetail, isLoading: detailLoading } = useQuery<CandidateDetail>({
    queryKey: ['candidate-detail', selectedCandidateId],
    queryFn: () => getCandidateDetail(selectedCandidateId!),
    enabled: selectedCandidateId !== null,
  });

  // Handle "Upload CVs" click: 0 jobs -> create; 1 job -> navigate to it; 2+ jobs -> picker
  const handleUploadCvsClick = () => {
    if (!summary || summary.jobs.length === 0) {
      setIsCreateJobOpen(true);
      return;
    }
    if (summary.jobs.length === 1) {
      navigate(`/jobs/${summary.jobs[0].id}`);
      return;
    }
    setIsJobPickerOpen(true);
  };

  // Check onboarding step states
  const step1Done = Boolean(summary?.onboarding.has_jobs);
  const step2Done = Boolean(summary?.onboarding.has_candidates);
  const step3Done = Boolean(summary?.onboarding.has_reviews);
  const step4Done = Boolean(hasExported || summary?.onboarding.has_exports);
  const isAllOnboardingDone = step1Done && step2Done && step3Done && step4Done;

  return (
    <div className="space-y-6 max-w-6xl mx-auto pb-12">
      {/* ── Section A: Header ────────────────────────────────────────────── */}
      <div className="flex flex-col sm:flex-row sm:items-center sm:justify-between gap-4 pb-4 border-b border-[#E6E1D8] dark:border-[#2E2C28]">
        <div>
          <div className="flex items-center gap-2">
            <h1 className="text-xl sm:text-2xl font-semibold tracking-tight text-[#1A1A17] dark:text-[#EAE7E1]">
              Dashboard
            </h1>
            <button
              onClick={() => setIsScoringHelpOpen(true)}
              className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-xs text-[#736E65] dark:text-[#A8A29E] bg-[#FAF8F5] dark:bg-[#252420] border border-[#E6E1D8] dark:border-[#2E2C28] hover:text-[#1A1A17] dark:hover:text-[#EAE7E1] transition-colors"
              title="How scoring works"
            >
              <HelpCircle className="w-3.5 h-3.5 text-[#1F5D50] dark:text-[#38A189]" />
              <span className="hidden sm:inline">How scoring works</span>
            </button>
          </div>
          <p className="text-sm text-[#736E65] dark:text-[#A8A29E] mt-0.5">
            Recruiter overview of candidate screenings, review queue, and active roles.
          </p>
        </div>

        {/* Action Buttons */}
        <div className="flex items-center gap-2.5">
          <Button
            variant="secondary"
            size="sm"
            onClick={() => setIsCreateJobOpen(true)}
          >
            <Plus className="w-3.5 h-3.5" />
            <span>Create job</span>
          </Button>

          <Button
            variant="primary"
            size="sm"
            onClick={handleUploadCvsClick}
          >
            <Upload className="w-3.5 h-3.5" />
            <span>Upload CVs</span>
          </Button>
        </div>
      </div>

      {/* Loading Skeletons */}
      {summaryLoading && (
        <div className="space-y-6">
          <div className="p-6 rounded-[8px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#1E1D1A] animate-pulse space-y-3">
            <div className="h-4 bg-[#F0ECE1] dark:bg-[#2E2C28] rounded w-1/4"></div>
            <div className="h-3 bg-[#F0ECE1] dark:bg-[#2E2C28] rounded w-1/2"></div>
          </div>
          <div className="p-6 rounded-[8px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#1E1D1A] animate-pulse space-y-4">
            <div className="h-5 bg-[#F0ECE1] dark:bg-[#2E2C28] rounded w-1/3"></div>
            <div className="h-16 bg-[#F0ECE1] dark:bg-[#2E2C28] rounded w-full"></div>
            <div className="h-16 bg-[#F0ECE1] dark:bg-[#2E2C28] rounded w-full"></div>
          </div>
        </div>
      )}

      {/* ── Section E: First-run Onboarding Checklist ───────────────────────── */}
      {!summaryLoading && !isOnboardingDismissed && !isAllOnboardingDone && (
        <div className="p-5 rounded-[8px] border border-[#D1E6DC] dark:border-[#204A3B] bg-[#F2F7F4] dark:bg-[#152720] relative">
          <div className="flex items-start justify-between gap-3 mb-3">
            <div>
              <h2 className="text-sm font-semibold text-[#1F5D50] dark:text-[#4ADE80] flex items-center gap-2">
                <Sparkles className="w-4 h-4" />
                <span>Getting started with AI CV screening</span>
              </h2>
              <p className="text-xs text-[#52796F] dark:text-[#84A98C] mt-0.5">
                Complete these 4 simple steps to screen, evaluate, and export your candidate pool.
              </p>
            </div>
            <button
              onClick={handleDismissOnboarding}
              className="p-1 rounded text-[#52796F] hover:text-[#1F5D50] dark:text-[#84A98C] dark:hover:text-[#4ADE80]"
              title="Dismiss checklist"
              aria-label="Dismiss checklist"
            >
              <X className="w-4 h-4" />
            </button>
          </div>

          <div className="grid grid-cols-1 sm:grid-cols-2 md:grid-cols-4 gap-3 pt-1">
            {/* Step 1 */}
            <div className="p-3 rounded-[6px] bg-white dark:bg-[#1C2C24] border border-[#D1E6DC] dark:border-[#204A3B] flex flex-col justify-between space-y-2">
              <div className="flex items-center gap-2">
                <div
                  className={`w-5 h-5 rounded-full flex items-center justify-center text-[11px] font-bold ${
                    step1Done
                      ? 'bg-[#1F5D50] text-white'
                      : 'border border-[#52796F] text-[#52796F]'
                  }`}
                >
                  {step1Done ? '✓' : '1'}
                </div>
                <span className="text-xs font-semibold text-[#1A1A17] dark:text-[#EAE7E1]">
                  Create a job
                </span>
              </div>
              <p className="text-[11px] text-[#736E65] dark:text-[#A8A29E]">
                Define required skills and experience years.
              </p>
              {!step1Done ? (
                <Button variant="secondary" size="sm" onClick={() => setIsCreateJobOpen(true)}>
                  Create job
                </Button>
              ) : (
                <span className="text-[11px] text-[#1F5D50] dark:text-[#4ADE80] font-medium">
                  Completed
                </span>
              )}
            </div>

            {/* Step 2 */}
            <div className="p-3 rounded-[6px] bg-white dark:bg-[#1C2C24] border border-[#D1E6DC] dark:border-[#204A3B] flex flex-col justify-between space-y-2">
              <div className="flex items-center gap-2">
                <div
                  className={`w-5 h-5 rounded-full flex items-center justify-center text-[11px] font-bold ${
                    step2Done
                      ? 'bg-[#1F5D50] text-white'
                      : 'border border-[#52796F] text-[#52796F]'
                  }`}
                >
                  {step2Done ? '✓' : '2'}
                </div>
                <span className="text-xs font-semibold text-[#1A1A17] dark:text-[#EAE7E1]">
                  Upload CVs
                </span>
              </div>
              <p className="text-[11px] text-[#736E65] dark:text-[#A8A29E]">
                Upload PDF or DOCX resumes to score.
              </p>
              {!step2Done ? (
                <Button variant="secondary" size="sm" onClick={handleUploadCvsClick}>
                  Upload CVs
                </Button>
              ) : (
                <span className="text-[11px] text-[#1F5D50] dark:text-[#4ADE80] font-medium">
                  Completed
                </span>
              )}
            </div>

            {/* Step 3 */}
            <div className="p-3 rounded-[6px] bg-white dark:bg-[#1C2C24] border border-[#D1E6DC] dark:border-[#204A3B] flex flex-col justify-between space-y-2">
              <div className="flex items-center gap-2">
                <div
                  className={`w-5 h-5 rounded-full flex items-center justify-center text-[11px] font-bold ${
                    step3Done
                      ? 'bg-[#1F5D50] text-white'
                      : 'border border-[#52796F] text-[#52796F]'
                  }`}
                >
                  {step3Done ? '✓' : '3'}
                </div>
                <span className="text-xs font-semibold text-[#1A1A17] dark:text-[#EAE7E1]">
                  Review a result
                </span>
              </div>
              <p className="text-[11px] text-[#736E65] dark:text-[#A8A29E]">
                Add HR notes or override recommendation.
              </p>
              {!step3Done ? (
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => {
                    if (summary?.jobs && summary.jobs.length > 0) {
                      navigate(`/jobs/${summary.jobs[0].id}`);
                    } else {
                      navigate('/candidates');
                    }
                  }}
                >
                  Review
                </Button>
              ) : (
                <span className="text-[11px] text-[#1F5D50] dark:text-[#4ADE80] font-medium">
                  Completed
                </span>
              )}
            </div>

            {/* Step 4 */}
            <div className="p-3 rounded-[6px] bg-white dark:bg-[#1C2C24] border border-[#D1E6DC] dark:border-[#204A3B] flex flex-col justify-between space-y-2">
              <div className="flex items-center gap-2">
                <div
                  className={`w-5 h-5 rounded-full flex items-center justify-center text-[11px] font-bold ${
                    step4Done
                      ? 'bg-[#1F5D50] text-white'
                      : 'border border-[#52796F] text-[#52796F]'
                  }`}
                >
                  {step4Done ? '✓' : '4'}
                </div>
                <span className="text-xs font-semibold text-[#1A1A17] dark:text-[#EAE7E1]">
                  Export results
                </span>
              </div>
              <p className="text-[11px] text-[#736E65] dark:text-[#A8A29E]">
                Download CSV spreadsheet or PDF briefing.
              </p>
              {!step4Done ? (
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => {
                    if (summary?.jobs && summary.jobs.length > 0) {
                      navigate(`/jobs/${summary.jobs[0].id}`);
                    } else {
                      navigate('/jobs');
                    }
                  }}
                >
                  Export
                </Button>
              ) : (
                <span className="text-[11px] text-[#1F5D50] dark:text-[#4ADE80] font-medium">
                  Completed
                </span>
              )}
            </div>
          </div>
        </div>
      )}

      {/* ── Section B: Needs your attention ──────────────────────────────── */}
      {!summaryLoading && summary && (
        <div className="rounded-[8px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#1E1D1A] overflow-hidden">
          <div className="px-5 py-3.5 border-b border-[#F0ECE1] dark:border-[#2E2C28] flex items-center justify-between">
            <div className="flex items-center gap-2">
              <h2 className="text-sm font-semibold text-[#1A1A17] dark:text-[#EAE7E1]">
                Needs your attention
              </h2>
              {summary.attention_items.length > 0 && (
                <span className="text-xs px-2 py-0.5 rounded-full bg-amber-100 text-amber-800 dark:bg-amber-950/60 dark:text-amber-300 font-semibold">
                  {summary.attention_items.length}
                </span>
              )}
            </div>
          </div>

          <div className="p-5">
            {summary.attention_items.length === 0 ? (
              <div className="py-6 text-center space-y-2">
                <div className="w-10 h-10 rounded-full bg-emerald-50 dark:bg-emerald-950/40 text-[#1F5D50] dark:text-[#4ADE80] flex items-center justify-center mx-auto">
                  <CheckCircle2 className="w-5 h-5" />
                </div>
                <p className="text-sm font-semibold text-[#1A1A17] dark:text-[#EAE7E1]">
                  You&apos;re all caught up
                </p>
                <p className="text-xs text-[#736E65] dark:text-[#A8A29E] max-w-sm mx-auto">
                  No failed screenings, processing CVs, or pending Maybe reviews.
                </p>
              </div>
            ) : (
              <div className="divide-y divide-[#F0ECE1] dark:divide-[#2E2C28]">
                {summary.attention_items.map((item) => (
                  <div
                    key={`${item.type}_${item.id}`}
                    className="py-3.5 first:pt-0 last:pb-0 flex flex-col sm:flex-row sm:items-center sm:justify-between gap-3"
                  >
                    <div className="flex items-start gap-3">
                      {item.type === 'failed' ? (
                        <div className="p-2 rounded-full bg-red-50 dark:bg-red-950/40 text-red-600 dark:text-red-400 shrink-0">
                          <AlertCircle className="w-4 h-4" />
                        </div>
                      ) : item.type === 'processing' ? (
                        <div className="p-2 rounded-full bg-blue-50 dark:bg-blue-950/40 text-blue-600 dark:text-blue-400 shrink-0">
                          <Loader2 className="w-4 h-4 animate-spin" />
                        </div>
                      ) : (
                        <div className="p-2 rounded-full bg-amber-50 dark:bg-amber-950/40 text-amber-600 dark:text-amber-400 shrink-0">
                          <UserCheck className="w-4 h-4" />
                        </div>
                      )}

                      <div>
                        <div className="flex items-center gap-2 flex-wrap">
                          <button
                            onClick={() => setSelectedCandidateId(item.candidate_id)}
                            className="text-sm font-medium text-[#1A1A17] dark:text-[#EAE7E1] hover:text-[#1F5D50] dark:hover:text-[#38A189] text-left underline-offset-2 hover:underline"
                          >
                            {item.candidate_name}
                          </button>
                          <span className="text-xs text-[#736E65] dark:text-[#A8A29E]">
                            for <span className="font-medium">{item.job_title}</span>
                          </span>
                          {item.type === 'maybe_unreviewed' && (
                            <RecommendationBadge recommendation="Maybe" size="sm" />
                          )}
                        </div>

                        {item.type === 'failed' && (
                          <p className="text-xs text-red-600 dark:text-red-400 mt-0.5">
                            {item.error_message || 'Screening error'}
                          </p>
                        )}
                        {item.type === 'processing' && (
                          <p className="text-xs text-[#736E65] dark:text-[#A8A29E] mt-0.5">
                            AI screening in progress...
                          </p>
                        )}
                        {item.type === 'maybe_unreviewed' && (
                          <p className="text-xs text-[#736E65] dark:text-[#A8A29E] mt-0.5">
                            Review these next (scored {item.score?.toFixed(0) || '—'}/100)
                          </p>
                        )}
                      </div>
                    </div>

                    {/* Action button */}
                    <div className="shrink-0 pl-11 sm:pl-0">
                      {item.type === 'failed' ? (
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() =>
                            candidateActions.requestRescreen({
                              id: item.candidate_id,
                              name: item.candidate_name,
                            })
                          }
                          isLoading={
                            candidateActions.isRescreening &&
                            candidateActions.rescreenTarget?.id === item.candidate_id
                          }
                        >
                          <RefreshCw className="w-3.5 h-3.5" />
                          <span>Retry</span>
                        </Button>
                      ) : (
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => setSelectedCandidateId(item.candidate_id)}
                        >
                          Review profile
                        </Button>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* ── Section C: Your jobs ─────────────────────────────────────────── */}
      {!summaryLoading && summary && (
        <div className="rounded-[8px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#1E1D1A] overflow-hidden">
          <div className="px-5 py-3.5 border-b border-[#F0ECE1] dark:border-[#2E2C28] flex items-center justify-between">
            <h2 className="text-sm font-semibold text-[#1A1A17] dark:text-[#EAE7E1]">
              Your jobs ({summary.total_jobs})
            </h2>
            <Button variant="ghost" size="sm" onClick={() => navigate('/jobs')}>
              <span>Manage all</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </Button>
          </div>

          <div className="p-5">
            {summary.jobs.length === 0 ? (
              <div className="py-8 text-center space-y-3">
                <Briefcase className="w-8 h-8 text-[#736E65] dark:text-[#A8A29E] mx-auto opacity-50" />
                <p className="text-sm font-medium text-[#1A1A17] dark:text-[#EAE7E1]">
                  No job openings yet
                </p>
                <p className="text-xs text-[#736E65] dark:text-[#A8A29E] max-w-sm mx-auto">
                  Create your first job opening to start uploading resumes and screening candidates.
                </p>
                <Button variant="primary" size="sm" onClick={() => setIsCreateJobOpen(true)}>
                  Create first job
                </Button>
              </div>
            ) : (
              <div className="divide-y divide-[#F0ECE1] dark:divide-[#2E2C28]">
                {summary.jobs.map((job) => {
                  const total = job.candidate_count;
                  const sPct = total > 0 ? (job.verdict_counts.shortlist / total) * 100 : 0;
                  const mPct = total > 0 ? (job.verdict_counts.maybe / total) * 100 : 0;
                  const rPct = total > 0 ? (job.verdict_counts.reject / total) * 100 : 0;

                  return (
                    <div
                      key={job.id}
                      className="py-4 first:pt-0 last:pb-0 flex flex-col md:flex-row md:items-center md:justify-between gap-4"
                    >
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2">
                          <button
                            onClick={() => navigate(`/jobs/${job.id}`)}
                            className="text-base font-semibold text-[#1A1A17] dark:text-[#EAE7E1] hover:text-[#1F5D50] dark:hover:text-[#38A189] truncate text-left"
                          >
                            {job.title}
                          </button>
                        </div>
                        <div className="flex items-center gap-3 text-xs text-[#736E65] dark:text-[#A8A29E] mt-1">
                          <span>
                            {total} candidate{total === 1 ? '' : 's'}
                          </span>
                          <span>•</span>
                          <span className="flex items-center gap-1">
                            <Clock className="w-3 h-3" />
                            <span>Active {formatRelativeTime(job.last_activity_at)}</span>
                          </span>
                        </div>

                        {/* Stacked verdict bar */}
                        <div className="mt-3 max-w-md">
                          <div
                            className="h-2.5 w-full bg-[#EAE6DF] dark:bg-[#2A2925] rounded-full overflow-hidden flex"
                            title="Verdict breakdown (click segment to filter)"
                          >
                            {total === 0 ? (
                              <div className="w-full h-full bg-[#EAE6DF] dark:bg-[#2A2925]" />
                            ) : (
                              <>
                                {sPct > 0 && (
                                  <div
                                    style={{ width: `${sPct}%` }}
                                    onClick={() => navigate(`/jobs/${job.id}?recommendation=Shortlist`)}
                                    className="h-full bg-[#1F5D50] hover:opacity-85 transition-opacity cursor-pointer"
                                    title={`Shortlist: ${job.verdict_counts.shortlist} (${Math.round(
                                      sPct
                                    )}%) — click to filter`}
                                  />
                                )}
                                {mPct > 0 && (
                                  <div
                                    style={{ width: `${mPct}%` }}
                                    onClick={() => navigate(`/jobs/${job.id}?recommendation=Maybe`)}
                                    className="h-full bg-[#D97706] hover:opacity-85 transition-opacity cursor-pointer"
                                    title={`Maybe: ${job.verdict_counts.maybe} (${Math.round(
                                      mPct
                                    )}%) — click to filter`}
                                  />
                                )}
                                {rPct > 0 && (
                                  <div
                                    style={{ width: `${rPct}%` }}
                                    onClick={() => navigate(`/jobs/${job.id}?recommendation=Reject`)}
                                    className="h-full bg-[#DC2626] hover:opacity-85 transition-opacity cursor-pointer"
                                    title={`Reject: ${job.verdict_counts.reject} (${Math.round(
                                      rPct
                                    )}%) — click to filter`}
                                  />
                                )}
                              </>
                            )}
                          </div>

                          {/* Legend / Counts */}
                          <div className="flex items-center gap-3 text-[11px] text-[#736E65] dark:text-[#A8A29E] mt-1.5 font-medium">
                            <button
                              onClick={() => navigate(`/jobs/${job.id}?recommendation=Shortlist`)}
                              className="hover:underline flex items-center gap-1"
                            >
                              <span className="w-2 h-2 rounded-full bg-[#1F5D50]" />
                              <span>{job.verdict_counts.shortlist} Shortlist</span>
                            </button>
                            <button
                              onClick={() => navigate(`/jobs/${job.id}?recommendation=Maybe`)}
                              className="hover:underline flex items-center gap-1"
                            >
                              <span className="w-2 h-2 rounded-full bg-[#D97706]" />
                              <span>{job.verdict_counts.maybe} Maybe</span>
                            </button>
                            <button
                              onClick={() => navigate(`/jobs/${job.id}?recommendation=Reject`)}
                              className="hover:underline flex items-center gap-1"
                            >
                              <span className="w-2 h-2 rounded-full bg-[#DC2626]" />
                              <span>{job.verdict_counts.reject} Reject</span>
                            </button>
                          </div>
                        </div>
                      </div>

                      {/* Screen CVs CTA */}
                      <div className="shrink-0 flex items-center gap-2">
                        <Button
                          variant="secondary"
                          size="sm"
                          onClick={() => navigate(`/jobs/${job.id}`)}
                        >
                          <span>Screen CVs</span>
                          <ArrowRight className="w-3.5 h-3.5" />
                        </Button>
                      </div>
                    </div>
                  );
                })}
              </div>
            )}
          </div>
        </div>
      )}

      {/* ── Section D: Recent activity ───────────────────────────────────── */}
      {!summaryLoading && summary && (
        <div className="rounded-[8px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#1E1D1A] overflow-hidden">
          <div className="px-5 py-3.5 border-b border-[#F0ECE1] dark:border-[#2E2C28] flex items-center justify-between">
            <h2 className="text-sm font-semibold text-[#1A1A17] dark:text-[#EAE7E1]">
              Recent activity
            </h2>
            <span className="text-xs text-[#736E65] dark:text-[#A8A29E]">Last 8 events</span>
          </div>

          <div className="p-5">
            {summary.recent_activity.length === 0 ? (
              <p className="text-xs text-[#736E65] dark:text-[#A8A29E] text-center py-4">
                No screening or review activity recorded yet.
              </p>
            ) : (
              <div className="divide-y divide-[#F0ECE1] dark:divide-[#2E2C28]">
                {summary.recent_activity.map((activity) => (
                  <div
                    key={activity.id}
                    onClick={() => setSelectedCandidateId(activity.candidate_id)}
                    className="py-3 first:pt-0 last:pb-0 flex items-center justify-between gap-3 hover:bg-[#FAF8F5]/60 dark:hover:bg-[#252420]/40 -mx-2 px-2 rounded cursor-pointer transition-colors"
                  >
                    <div className="flex items-center gap-3 min-w-0">
                      {activity.type === 'reviewed' ? (
                        <div className="p-1.5 rounded-full bg-teal-50 dark:bg-teal-950/40 text-[#1F5D50] dark:text-[#38A189] shrink-0">
                          <UserCheck className="w-3.5 h-3.5" />
                        </div>
                      ) : activity.type === 'screened' ? (
                        <div className="p-1.5 rounded-full bg-emerald-50 dark:bg-emerald-950/40 text-emerald-600 dark:text-emerald-400 shrink-0">
                          <CheckCircle2 className="w-3.5 h-3.5" />
                        </div>
                      ) : (
                        <div className="p-1.5 rounded-full bg-red-50 dark:bg-red-950/40 text-red-600 dark:text-red-400 shrink-0">
                          <AlertCircle className="w-3.5 h-3.5" />
                        </div>
                      )}

                      <div className="truncate">
                        <p className="text-xs font-medium text-[#1A1A17] dark:text-[#EAE7E1] truncate">
                          <span className="font-semibold">{activity.candidate_name}</span>
                          <span className="text-[#736E65] dark:text-[#A8A29E]"> in </span>
                          <span>{activity.job_title}</span>
                        </p>
                        <p className="text-[11px] text-[#736E65] dark:text-[#A8A29E] truncate">
                          {activity.details}
                        </p>
                      </div>
                    </div>

                    <div className="shrink-0 flex items-center gap-2">
                      {activity.verdict && activity.verdict !== 'Failed' && (
                        <RecommendationBadge recommendation={activity.verdict} size="sm" />
                      )}
                      <span className="text-[11px] text-[#736E65] dark:text-[#A8A29E] tabular-nums whitespace-nowrap">
                        {formatRelativeTime(activity.timestamp)}
                      </span>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </div>
        </div>
      )}

      {/* ── Candidate Slide-over Drawer (Shared) ─────────────────────────── */}
      <CandidateDetailDrawer
        isOpen={selectedCandidateId !== null}
        onClose={() => setSelectedCandidateId(null)}
        candidateDetail={candidateDetail}
        isLoading={detailLoading}
        actions={candidateActions}
      />

      {/* ── Shared Action Modals (Delete & Re-screen confirmations) ──────── */}
      <CandidateActionModals
        deleteTarget={candidateActions.deleteTarget}
        rescreenTarget={candidateActions.rescreenTarget}
        isDeleting={candidateActions.isDeleting}
        isRescreening={candidateActions.isRescreening}
        onConfirmDelete={candidateActions.confirmDelete}
        onCancelDelete={candidateActions.cancelDelete}
        onConfirmRescreen={candidateActions.confirmRescreen}
        onCancelRescreen={candidateActions.cancelRescreen}
      />

      {/* ── Create Job Modal ────────────────────────────────────────────── */}
      <CreateJobModal
        isOpen={isCreateJobOpen}
        onClose={() => setIsCreateJobOpen(false)}
        onCreated={(newJob) => navigate(`/jobs/${newJob.id}`)}
      />

      {/* ── Job Picker Modal ────────────────────────────────────────────── */}
      <JobPickerModal
        isOpen={isJobPickerOpen}
        onClose={() => setIsJobPickerOpen(false)}
        jobs={summary?.jobs || []}
      />

      {/* ── Scoring Explanation Help Modal ──────────────────────────────── */}
      <ScoringExplanationModal
        isOpen={isScoringHelpOpen}
        onClose={() => setIsScoringHelpOpen(false)}
      />
    </div>
  );
};
