import React, { useEffect, useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Briefcase, Users, ArrowRight } from 'lucide-react';
import { useQuery } from '@tanstack/react-query';
import { getJobs, Job } from '../api/jobs';
import { getAllCandidates, getCandidateDetail, CandidateDetail } from '../api/candidates';
import { Button } from '../components/ui/Button';
import { Card, CardContent } from '../components/ui/Card';
import { RecommendationBadge } from '../components/ui/Badge';
import { CandidateDetailDrawer } from '../components/CandidateDetailDrawer';

export const DashboardPage: React.FC = () => {
  const navigate = useNavigate();
  const [selectedCandidateId, setSelectedCandidateId] = useState<number | null>(null);

  useEffect(() => {
    document.title = 'Techwave CV Screener | Dashboard';
  }, []);

  const { data: jobs = [] } = useQuery<Job[]>({
    queryKey: ['jobs'],
    queryFn: getJobs,
  });

  const { data: candidates = [] } = useQuery({
    queryKey: ['all-candidates'],
    queryFn: () => getAllCandidates(),
  });

  const { data: candidateDetail, isLoading: detailLoading } = useQuery<CandidateDetail>({
    queryKey: ['candidate-detail', selectedCandidateId],
    queryFn: () => getCandidateDetail(selectedCandidateId!),
    enabled: selectedCandidateId !== null,
  });

  const shortlistedCount = candidates.filter((c) => (c.hr_override_status || c.recommendation) === 'Shortlist').length;
  const maybeCount = candidates.filter((c) => (c.hr_override_status || c.recommendation) === 'Maybe').length;
  const rejectCount = candidates.filter((c) => (c.hr_override_status || c.recommendation) === 'Reject').length;

  const latestScreened = candidates.slice(0, 5);

  return (
    <div className="space-y-6">
      {/* Header */}
      <div className="flex flex-col sm:flex-row sm:items-baseline sm:justify-between gap-3 pb-4 border-b border-[#E6E1D8] dark:border-[#2E2C28]">
        <div>
          <h1 className="text-page-title font-semibold tracking-tight text-ink dark:text-ink-dark">
            Overview
          </h1>
          <p className="text-body text-ink-muted dark:text-ink-dark-muted mt-0.5">
            Summary of active roles and candidate screening outcomes.
          </p>
        </div>
        <div className="flex items-center gap-2">
          <Button variant="secondary" size="sm" onClick={() => navigate('/candidates')}>
            <Users className="w-3.5 h-3.5" />
            <span>All candidates</span>
          </Button>
          <Button variant="primary" size="sm" onClick={() => navigate('/jobs')}>
            <Briefcase className="w-3.5 h-3.5" />
            <span>Open roles</span>
          </Button>
        </div>
      </div>

      {/* Metrics Row */}
      <div className="grid grid-cols-2 lg:grid-cols-4 gap-3.5 sm:gap-4">
        <Card>
          <CardContent className="p-4 sm:p-5">
            <span className="text-secondary text-ink-muted dark:text-ink-dark-muted block">Active roles</span>
            <p className="text-[28px] sm:text-[32px] font-semibold tracking-tight mt-1 tabular-nums text-ink dark:text-ink-dark leading-none">
              {jobs.length}
            </p>
            <p className="text-caption text-ink-muted dark:text-ink-dark-muted mt-1.5">
              Configured criteria
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4 sm:p-5">
            <span className="text-secondary text-ink-muted dark:text-ink-dark-muted block">Screened CVs</span>
            <p className="text-[28px] sm:text-[32px] font-semibold tracking-tight mt-1 tabular-nums text-ink dark:text-ink-dark leading-none">
              {candidates.length}
            </p>
            <p className="text-caption text-ink-muted dark:text-ink-dark-muted mt-1.5">
              Processed through model
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4 sm:p-5">
            <span className="text-secondary text-[#1F5D50] dark:text-[#4ADE80] font-medium block">Shortlisted</span>
            <p className="text-[28px] sm:text-[32px] font-semibold tracking-tight mt-1 tabular-nums text-[#1F5D50] dark:text-[#4ADE80] leading-none">
              {shortlistedCount}
            </p>
            <p className="text-caption text-ink-muted dark:text-ink-dark-muted mt-1.5">
              Score &ge; 75
            </p>
          </CardContent>
        </Card>

        <Card>
          <CardContent className="p-4 sm:p-5">
            <span className="text-secondary text-[#B45309] dark:text-[#FBBF24] font-medium block">Review needed</span>
            <p className="text-[28px] sm:text-[32px] font-semibold tracking-tight mt-1 tabular-nums text-[#B45309] dark:text-[#FBBF24] leading-none">
              {maybeCount}
            </p>
            <p className="text-caption text-ink-muted dark:text-ink-dark-muted mt-1.5">
              Maybe ({maybeCount}) • Reject ({rejectCount})
            </p>
          </CardContent>
        </Card>
      </div>

      {/* Main Grid: Recent Jobs + Latest Screened Candidates */}
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        {/* Recent Jobs with Verdict Split (7 cols) */}
        <div className="lg:col-span-7 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-section-title font-semibold text-ink dark:text-ink-dark">
              Active Job Roles
            </h2>
            <button
              onClick={() => navigate('/jobs')}
              className="text-secondary text-[#1F5D50] dark:text-[#38A189] hover:underline flex items-center gap-1 font-medium"
            >
              <span>View all ({jobs.length})</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>

          {jobs.length === 0 ? (
            <Card>
              <CardContent className="p-8 text-center space-y-2">
                <p className="text-secondary text-ink-muted dark:text-ink-dark-muted">
                  No jobs configured yet. Create a job opening to begin screening CVs.
                </p>
                <Button variant="primary" size="sm" onClick={() => navigate('/jobs')}>
                  Create role
                </Button>
              </CardContent>
            </Card>
          ) : (
            <div className="space-y-3">
              {jobs.slice(0, 4).map((job) => {
                const totalCands = job.candidate_count || 0;
                const sl = job.shortlist_count ?? 0;
                const mb = job.maybe_count ?? 0;
                const rj = job.reject_count ?? 0;

                return (
                  <div
                    key={job.id}
                    onClick={() => navigate(`/jobs/${job.id}/candidates`)}
                    className="p-4 rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] hover:border-[#1F5D50]/40 dark:hover:border-[#38A189]/40 cursor-pointer transition-colors space-y-2"
                  >
                    <div className="flex items-baseline justify-between gap-3">
                      <div className="min-w-0">
                        <div className="flex items-center gap-2">
                          <h3 className="text-body font-semibold text-ink dark:text-ink-dark truncate">
                            {job.title}
                          </h3>
                          <span className="text-caption text-ink-muted dark:text-ink-dark-muted">
                            v{job.version}
                          </span>
                        </div>
                        <p className="text-secondary text-ink-muted dark:text-ink-dark-muted line-clamp-1 mt-0.5">
                          {job.description}
                        </p>
                      </div>

                      <div className="text-right shrink-0">
                        <span className="text-body font-semibold tabular-nums text-ink dark:text-ink-dark">
                          {totalCands}
                        </span>
                        <span className="text-caption text-ink-muted dark:text-ink-dark-muted block">
                          {totalCands === 1 ? 'candidate' : 'candidates'}
                        </span>
                      </div>
                    </div>

                    {/* Verdict Split Pills */}
                    <div className="flex items-center justify-between pt-2 border-t border-[#E6E1D8] dark:border-[#2E2C28] text-caption">
                      <div className="flex items-center gap-3">
                        <span className="flex items-center gap-1 text-emerald-700 dark:text-emerald-400 font-medium">
                          <span className="w-1.5 h-1.5 rounded-full bg-emerald-600 dark:bg-emerald-400" />
                          <span>{sl} Shortlist</span>
                        </span>
                        <span className="flex items-center gap-1 text-amber-700 dark:text-amber-400 font-medium">
                          <span className="w-1.5 h-1.5 rounded-full bg-amber-500" />
                          <span>{mb} Maybe</span>
                        </span>
                        <span className="flex items-center gap-1 text-red-700 dark:text-red-400 font-medium">
                          <span className="w-1.5 h-1.5 rounded-full bg-red-600 dark:bg-red-400" />
                          <span>{rj} Reject</span>
                        </span>
                      </div>

                      <span className="text-[#1F5D50] dark:text-[#38A189] font-medium hover:underline flex items-center gap-0.5">
                        <span>Review</span>
                        <ArrowRight className="w-3 h-3" />
                      </span>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>

        {/* Latest 5 Screened CVs (5 cols) */}
        <div className="lg:col-span-5 space-y-3">
          <div className="flex items-center justify-between">
            <h2 className="text-section-title font-semibold text-ink dark:text-ink-dark">
              Latest Screened CVs
            </h2>
            <button
              onClick={() => navigate('/candidates')}
              className="text-secondary text-[#1F5D50] dark:text-[#38A189] hover:underline flex items-center gap-1 font-medium"
            >
              <span>View all</span>
              <ArrowRight className="w-3.5 h-3.5" />
            </button>
          </div>

          {latestScreened.length === 0 ? (
            <Card>
              <CardContent className="p-8 text-center space-y-2">
                <p className="text-secondary text-ink-muted dark:text-ink-dark-muted">
                  No CVs screened yet. Upload resumes to an active role to see results.
                </p>
              </CardContent>
            </Card>
          ) : (
            <div className="rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] divide-y divide-[#E6E1D8] dark:divide-[#2E2C28] overflow-hidden">
              {latestScreened.map((cand) => {
                const effectiveVerdict = cand.hr_override_status || cand.recommendation;

                return (
                  <div
                    key={cand.id}
                    onClick={() => setSelectedCandidateId(cand.id)}
                    className="p-3.5 hover:bg-[#FAF8F5] dark:hover:bg-[#262420]/60 cursor-pointer transition-colors flex items-center justify-between gap-3"
                  >
                    <div className="min-w-0 space-y-0.5">
                      <div className="flex items-center gap-1.5">
                        <span className="font-medium text-body text-ink dark:text-ink-dark truncate">
                          {cand.candidate_name || cand.filename}
                        </span>
                        {cand.has_ml_work && (
                          <span className="text-[10px] px-1 py-0.2 rounded bg-[#1F5D50]/10 text-[#1F5D50] dark:text-[#38A189] font-medium shrink-0">
                            ML
                          </span>
                        )}
                      </div>
                      <p className="text-caption text-ink-muted dark:text-ink-dark-muted truncate">
                        {cand.job_title || 'Role'} • {new Date(cand.created_at).toLocaleDateString()}
                      </p>
                    </div>

                    <div className="text-right shrink-0 space-y-1">
                      <div className="flex items-baseline justify-end gap-1">
                        <span className="text-body font-semibold tabular-nums text-ink dark:text-ink-dark">
                          {Math.round(cand.score ?? 0)}
                        </span>
                        <span className="text-caption text-ink-muted">/100</span>
                      </div>
                      <div className="flex items-center justify-end gap-1">
                        <RecommendationBadge recommendation={effectiveVerdict} />
                        {cand.hr_override_status && (
                          <span className="text-[10px] text-ink-muted">(edited)</span>
                        )}
                      </div>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      </div>

      {/* Candidate Slide-over Drawer for quick viewing from Dashboard */}
      <CandidateDetailDrawer
        isOpen={selectedCandidateId !== null}
        onClose={() => setSelectedCandidateId(null)}
        candidateDetail={candidateDetail}
        isLoading={detailLoading}
        onReanalyze={() => {}}
        isReanalyzing={false}
        onDelete={() => {}}
        candidateIds={latestScreened.map((c) => c.id)}
        onSelectCandidate={(id) => setSelectedCandidateId(id)}
      />
    </div>
  );
};
