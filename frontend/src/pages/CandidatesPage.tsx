import React, { useEffect, useState, useMemo } from 'react';
import { Link } from 'react-router-dom';
import { useQuery } from '@tanstack/react-query';
import {
  Search,
  ExternalLink,
  Trash2,
  Loader2,
  Users,
} from 'lucide-react';
import { getJobs, Job } from '../api/jobs';
import {
  getAllCandidates,
  getCandidateDetail,
  compareCandidates,
  CandidateListItem,
  CandidateDetail,
} from '../api/candidates';
import { useToast } from '../hooks/useToast';
import { cn } from '../lib/utils';
import { Button } from '../components/ui/Button';
import { Input, Select } from '../components/ui/Input';
import { Badge, RecommendationBadge } from '../components/ui/Badge';
import { EmptyState } from '../components/ui/EmptyState';
import { CandidateDetailDrawer } from '../components/CandidateDetailDrawer';
import { CandidateCompareModal } from '../components/CandidateCompareModal';
import { CandidateActionModals } from '../components/CandidateActionModals';
import { useCandidateActions } from '../hooks/useCandidateActions';

export const CandidatesPage: React.FC = () => {
  useEffect(() => {
    document.title = 'Techwave CV Screener | All Candidates';
  }, []);

  // Filters & Search
  const [searchTerm, setSearchTerm] = useState('');
  const [selectedJobId, setSelectedJobId] = useState<string>('all');
  const [selectedRecommendation, setSelectedRecommendation] = useState<string>('all');
  const [minScore, setMinScore] = useState<number>(0);
  const [sortBy, setSortBy] = useState<'score' | 'created_at' | 'name'>('score');
  const [sortOrder, setSortOrder] = useState<'desc' | 'asc'>('desc');

  const { toast } = useToast();

  // Drawer / Selection
  const [selectedCandidateId, setSelectedCandidateId] = useState<number | null>(null);

  // Compare multi-selection state (2-3 candidates)
  const [selectedCompareIds, setSelectedCompareIds] = useState<number[]>([]);
  const [isCompareOpen, setIsCompareOpen] = useState(false);
  const [compareCandidatesData, setCompareCandidatesData] = useState<CandidateDetail[]>([]);
  const [isFetchingCompare, setIsFetchingCompare] = useState(false);

  // Reset comparison selection whenever role filter changes
  useEffect(() => {
    setSelectedCompareIds([]);
  }, [selectedJobId]);

  // Shared Candidate Actions (Re-screen, Delete, HR Review)
  const candidateActions = useCandidateActions({
    onCandidateDeleted: (id) => {
      if (selectedCandidateId === id) {
        setSelectedCandidateId(null);
      }
      setSelectedCompareIds((prev) => prev.filter((candId) => candId !== id));
    },
  });

  // Fetch all jobs for filter dropdown
  const { data: jobs = [] } = useQuery<Job[]>({
    queryKey: ['jobs'],
    queryFn: getJobs,
  });

  // Fetch all candidates across all jobs
  const { data: candidates = [], isLoading } = useQuery<CandidateListItem[]>({
    queryKey: [
      'all-candidates',
      selectedJobId,
      selectedRecommendation,
      minScore,
      sortBy,
      sortOrder,
    ],
    queryFn: () =>
      getAllCandidates({
        job_id: selectedJobId !== 'all' ? Number(selectedJobId) : undefined,
        recommendation: selectedRecommendation !== 'all' ? selectedRecommendation : undefined,
        min_score: minScore > 0 ? minScore : undefined,
        sort_by: sortBy,
        order: sortOrder,
      }),
  });

  // Fetch candidate detail for slide-over drawer
  const { data: candidateDetail, isLoading: detailLoading } = useQuery<CandidateDetail>({
    queryKey: ['candidate-detail', selectedCandidateId],
    queryFn: () => getCandidateDetail(selectedCandidateId!),
    enabled: selectedCandidateId !== null,
  });

  // Local search filter
  const filteredCandidates = useMemo(() => {
    if (!searchTerm.trim()) return candidates;
    const term = searchTerm.toLowerCase();
    return candidates.filter((c: CandidateListItem) => {
      const nameMatch = c.candidate_name?.toLowerCase().includes(term);
      const emailMatch = c.candidate_email?.toLowerCase().includes(term);
      const fileMatch = c.filename.toLowerCase().includes(term);
      const skillsMatch = c.matched_skills.some((s: string) => s.toLowerCase().includes(term));
      const jobMatch = c.job_title?.toLowerCase().includes(term);
      return nameMatch || emailMatch || fileMatch || skillsMatch || jobMatch;
    });
  }, [candidates, searchTerm]);

  // Active job ID for current comparison selection
  const activeCompareJobId = useMemo(() => {
    if (selectedCompareIds.length === 0) return null;
    const firstCand = candidates.find((c) => selectedCompareIds.includes(c.id));
    return firstCand ? firstCand.job_id : null;
  }, [candidates, selectedCompareIds]);

  const activeCompareJobTitle = useMemo(() => {
    if (activeCompareJobId === null) return undefined;
    const matched = jobs.find((j) => j.id === activeCompareJobId);
    return matched?.title;
  }, [jobs, activeCompareJobId]);

  const toggleCandidateCompare = (candId: number, candJobId: number) => {
    setSelectedCompareIds((prev) => {
      if (prev.includes(candId)) {
        return prev.filter((id) => id !== candId);
      }
      if (prev.length > 0 && activeCompareJobId !== null && candJobId !== activeCompareJobId) {
        toast('Compare candidates from the same job only.', 'info');
        return prev;
      }
      if (prev.length >= 3) {
        toast('You can compare at most 3 candidates at once.', 'info');
        return prev;
      }
      return [...prev, candId];
    });
  };

  const handleOpenCompare = async () => {
    if (selectedCompareIds.length < 2) {
      toast('Select 2 or 3 candidates to compare.', 'info');
      return;
    }
    setIsFetchingCompare(true);
    try {
      const details = await compareCandidates(selectedCompareIds);
      setCompareCandidatesData(details);
      setIsCompareOpen(true);
    } catch (err: any) {
      toast(err?.message || 'Failed to load candidates for comparison.', 'error');
    } finally {
      setIsFetchingCompare(false);
    }
  };

  return (
    <div className="space-y-6">
      {/* Top Header */}
      <div className="flex flex-col sm:flex-row sm:items-baseline sm:justify-between gap-3 pb-4 border-b border-[#E6E1D8] dark:border-[#2E2C28]">
        <div>
          <h1 className="text-page-title font-semibold tracking-tight text-ink dark:text-ink-dark">
            All Candidates
          </h1>
          <p className="text-body text-ink-muted dark:text-ink-dark-muted mt-1 max-w-2xl">
            Compare candidate scores and screening verdicts across all roles.
          </p>
        </div>
      </div>

      {/* Filter and Search Bar with Candidate Count */}
      <div className="p-3.5 rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] flex flex-col md:flex-row items-stretch md:items-center justify-between gap-3">
        {/* Search */}
        <div className="relative flex-1">
          <Search className="w-3.5 h-3.5 absolute left-3 top-1/2 -translate-y-1/2 text-ink-faint" />
          <Input
            value={searchTerm}
            onChange={(e) => setSearchTerm(e.target.value)}
            placeholder="Search name, role, email, skill..."
            className="pl-8"
          />
        </div>

        {/* Filters & Actions */}
        <div className="flex flex-wrap items-center gap-2.5">
          {selectedCompareIds.length > 0 && (
            <Button
              variant="primary"
              size="sm"
              onClick={handleOpenCompare}
              isLoading={isFetchingCompare}
              disabled={selectedCompareIds.length < 2}
              title={selectedCompareIds.length < 2 ? 'Select 2 or 3 candidates' : undefined}
            >
              <Users className="w-3.5 h-3.5" />
              <span>Compare ({selectedCompareIds.length})</span>
            </Button>
          )}

          {/* Role Filter */}
          <Select
            value={selectedJobId}
            onChange={(e) => setSelectedJobId(e.target.value)}
          >
            <option value="all">All roles</option>
            {jobs.map((j) => (
              <option key={j.id} value={j.id}>
                {j.title}
              </option>
            ))}
          </Select>

          {/* Verdict Filter */}
          <Select
            value={selectedRecommendation}
            onChange={(e) => setSelectedRecommendation(e.target.value)}
          >
            <option value="all">All verdicts</option>
            <option value="Shortlist">Shortlist (≥ 75)</option>
            <option value="Maybe">Maybe (50–74)</option>
            <option value="Reject">Reject (&lt; 50)</option>
          </Select>

          {/* Min Score Slider */}
          <div className="flex items-center gap-2 px-2.5 py-1.5 rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] text-secondary">
            <span className="text-ink-muted dark:text-ink-dark-muted">Min:</span>
            <input
              type="range"
              min="0"
              max="100"
              value={minScore}
              onChange={(e) => setMinScore(Number(e.target.value))}
              className="w-16 accent-[#1F5D50]"
            />
            <span className="tabular-nums font-medium text-ink dark:text-ink-dark w-6 text-right">
              {minScore}
            </span>
          </div>

          {/* Sort Selector */}
          <Select
            value={`${sortBy}-${sortOrder}`}
            onChange={(e) => {
              const [sb, so] = e.target.value.split('-') as [
                'score' | 'created_at' | 'name',
                'desc' | 'asc'
              ];
              setSortBy(sb);
              setSortOrder(so);
            }}
          >
            <option value="score-desc">Score: high to low</option>
            <option value="score-asc">Score: low to high</option>
            <option value="created_at-desc">Uploaded: newest</option>
            <option value="name-asc">Name: A to Z</option>
          </Select>

          {/* Pluralized Count in Toolbar */}
          <div className="text-caption text-ink-muted dark:text-ink-dark-muted pl-2 border-l border-[#E6E1D8] dark:border-[#2E2C28] hidden lg:block">
            <span className="tabular-nums font-medium text-ink dark:text-ink-dark">
              {filteredCandidates.length}
            </span>{' '}
            {filteredCandidates.length === 1 ? 'candidate' : 'candidates'}
          </div>
        </div>
      </div>

      {/* Candidates List / Table */}
      <div className="rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] overflow-hidden">
        {isLoading ? (
          <div className="py-20 text-center space-y-2">
            <Loader2 className="w-6 h-6 text-[#1F5D50] animate-spin mx-auto" />
            <p className="text-secondary text-ink-muted dark:text-ink-dark-muted">Loading candidates...</p>
          </div>
        ) : filteredCandidates.length === 0 ? (
          <EmptyState
            title={candidates.length === 0 ? 'No candidates screened' : 'No matching candidates'}
            description={
              candidates.length === 0
                ? 'Select a job opening to upload resumes and run AI screening.'
                : 'Try adjusting your search terms or filter criteria.'
            }
          />
        ) : (
          <>
            {/* Desktop / Tablet Table */}
            <div className="hidden md:block overflow-x-auto">
              <table className="w-full text-left border-collapse text-table-body">
                <thead>
                  <tr className="border-b border-[#E6E1D8] dark:border-[#2E2C28] bg-[#F4F1EA]/60 dark:bg-[#262420]/60 text-ink-muted dark:text-ink-dark-muted text-caption font-medium normal-case">
                    <th className="py-2.5 pl-3.5 pr-2 w-10 text-center"></th>
                    <th className="py-2.5 px-3.5">Candidate</th>
                    <th className="py-2.5 px-3.5">Applied role</th>
                    <th className="py-2.5 px-3.5 w-32">Score</th>
                    <th className="py-2.5 px-3.5">Verdict</th>
                    <th className="py-2.5 px-3.5">Experience</th>
                    <th className="py-2.5 px-3.5">Key skills</th>
                    <th className="py-2.5 px-3.5 text-right">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-[#E6E1D8]/60 dark:divide-[#2E2C28]/60">
                  {filteredCandidates.map((cand) => {
                    const isSelected = selectedCompareIds.includes(cand.id);
                    const isOtherJob = activeCompareJobId !== null && cand.job_id !== activeCompareJobId;
                    const isLimitReached = !isSelected && selectedCompareIds.length >= 3;
                    const isDisabled = isOtherJob || isLimitReached;

                    let checkboxTooltip = 'Select to compare';
                    if (isSelected) {
                      checkboxTooltip = 'Deselect candidate';
                    } else if (isOtherJob) {
                      checkboxTooltip = 'Compare candidates from the same job only';
                    } else if (isLimitReached) {
                      checkboxTooltip = 'Select up to 3 candidates to compare';
                    }

                    return (
                      <tr
                        key={cand.id}
                        onClick={() => setSelectedCandidateId(cand.id)}
                        className={cn(
                          'hover:bg-[#F4F1EA]/50 dark:hover:bg-[#262420]/50 cursor-pointer transition-colors duration-150',
                          isSelected && 'bg-[#1F5D50]/5 dark:bg-[#1F5D50]/10'
                        )}
                      >
                        {/* Checkbox for comparison */}
                        <td
                          className="py-2.5 pl-3.5 pr-2 text-center"
                          onClick={(e) => {
                            e.stopPropagation();
                            if (!isDisabled || isSelected) {
                              toggleCandidateCompare(cand.id, cand.job_id);
                            }
                          }}
                        >
                          <input
                            type="checkbox"
                            checked={isSelected}
                            disabled={isDisabled}
                            title={checkboxTooltip}
                            onChange={() => {}}
                            className="rounded border-[#E6E1D8] dark:border-[#2E2C28] text-[#1F5D50] focus:ring-[#1F5D50] disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
                          />
                        </td>
                      {/* Candidate */}
                      <td className="py-2.5 px-3.5">
                        <div className="flex items-center gap-2">
                          <span className="font-medium text-table-body text-ink dark:text-ink-dark line-clamp-1">
                            {cand.candidate_name || cand.filename}
                          </span>
                          {cand.has_ml_work && <Badge variant="ml">ML</Badge>}
                        </div>
                        <p className="text-secondary text-ink-muted dark:text-ink-dark-muted truncate max-w-[240px]">
                          {cand.candidate_email || cand.filename}
                        </p>
                      </td>

                      {/* Applied Role: shows full title where possible with tooltip */}
                      <td className="py-2.5 px-3.5">
                        <Link
                          to={`/jobs/${cand.job_id}/candidates`}
                          onClick={(e) => e.stopPropagation()}
                          title={cand.job_title || `Role #${cand.job_id}`}
                          className="text-secondary font-medium text-ink dark:text-ink-dark hover:text-accent dark:hover:text-accent-dark inline-flex items-center gap-1.5 group max-w-[220px]"
                        >
                          <span className="line-clamp-2 leading-snug">
                            {cand.job_title || `Role #${cand.job_id}`}
                          </span>
                          <ExternalLink className="w-3 h-3 shrink-0 opacity-50 group-hover:opacity-100" />
                        </Link>
                      </td>

                      {/* Score: 15px / 600 tabular-nums with small muted /100 and thin 3px bar */}
                      <td className="py-2.5 px-3.5">
                        {cand.status === 'completed' && cand.score !== null ? (
                          <div className="w-24 space-y-1">
                            <div className="flex items-baseline gap-1">
                              <span className="text-score font-semibold tabular-nums text-ink dark:text-ink-dark">
                                {Math.round(cand.score)}
                              </span>
                              <span className="text-caption text-ink-muted dark:text-ink-dark-muted font-normal">
                                /100
                              </span>
                            </div>
                            <div className="h-[3px] w-full bg-[#E6E1D8] dark:bg-[#2E2C28] rounded-full overflow-hidden">
                              <div
                                className={cn(
                                  'h-full rounded-full transition-all duration-150',
                                  cand.score >= 75
                                    ? 'bg-[#1F5D50] dark:bg-[#4ADE80]'
                                    : cand.score >= 50
                                    ? 'bg-[#D97706] dark:bg-[#FBBF24]'
                                    : 'bg-[#DC2626] dark:bg-[#F87171]'
                                )}
                                style={{ width: `${Math.min(100, Math.max(0, cand.score))}%` }}
                              />
                            </div>
                          </div>
                        ) : (
                          <span className="text-caption text-ink-muted dark:text-ink-dark-muted">
                            {cand.status === 'failed' ? 'Failed' : 'Processing'}
                          </span>
                        )}
                      </td>

                      {/* Recommendation */}
                      <td className="py-2.5 px-3.5">
                        <div className="flex items-center gap-1.5 flex-wrap">
                          <RecommendationBadge recommendation={cand.hr_override_status || cand.recommendation} />
                          {cand.hr_override_status && (
                            <span
                              className="text-[11px] px-1 py-0.2 rounded bg-[#F4F1EA] dark:bg-[#2A2824] text-ink-muted dark:text-ink-dark-muted font-normal"
                              title={`AI recommendation: ${cand.recommendation}`}
                            >
                              edited
                            </span>
                          )}
                        </div>
                      </td>

                      {/* Experience */}
                      <td className="py-2.5 px-3.5 text-secondary text-ink-muted dark:text-ink-dark-muted tabular-nums">
                        {cand.years_of_experience !== null ? `${cand.years_of_experience} yrs` : '—'}
                      </td>

                      {/* Key Skills */}
                      <td className="py-2.5 px-3.5">
                        <div className="flex flex-wrap items-center gap-1 max-w-xs">
                          {cand.matched_skills.slice(0, 3).map((sk: string, i: number) => (
                            <span
                              key={i}
                              className="text-caption px-2 py-0.5 rounded-[3px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-[#F4F1EA]/50 dark:bg-[#262420]/50 text-ink dark:text-ink-dark"
                            >
                              {sk}
                            </span>
                          ))}
                          {cand.matched_skills.length > 3 && (
                            <span className="text-caption text-ink-muted dark:text-ink-dark-muted">
                              +{cand.matched_skills.length - 3}
                            </span>
                          )}
                        </div>
                      </td>

                      {/* Actions */}
                      <td className="py-2.5 px-3.5 text-right" onClick={(e) => e.stopPropagation()}>
                        <div className="flex items-center justify-end gap-1">
                          <Button
                            variant="ghost"
                            size="sm"
                            onClick={() => setSelectedCandidateId(cand.id)}
                          >
                            Details
                          </Button>
                          <button
                            onClick={() =>
                              candidateActions.requestDelete({
                                id: cand.id,
                                name: cand.candidate_name || cand.filename,
                              })
                            }
                            className="p-1.5 rounded-[4px] text-ink-muted hover:text-[#DC2626] dark:hover:text-[#F87171] transition-colors"
                            title="Delete candidate"
                          >
                            <Trash2 className="w-3.5 h-3.5" />
                          </button>
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Mobile Cards View */}
          <div className="md:hidden divide-y divide-[#E6E1D8] dark:divide-[#2E2C28]">
            {filteredCandidates.map((cand) => {
              const isSelected = selectedCompareIds.includes(cand.id);
              const isOtherJob = activeCompareJobId !== null && cand.job_id !== activeCompareJobId;
              const isLimitReached = !isSelected && selectedCompareIds.length >= 3;
              const isDisabled = isOtherJob || isLimitReached;

              let checkboxTooltip = 'Select to compare';
              if (isSelected) {
                checkboxTooltip = 'Deselect candidate';
              } else if (isOtherJob) {
                checkboxTooltip = 'Compare candidates from the same job only';
              } else if (isLimitReached) {
                checkboxTooltip = 'Select up to 3 candidates to compare';
              }

              return (
                <div
                  key={cand.id}
                  onClick={() => setSelectedCandidateId(cand.id)}
                  className={cn(
                    'p-4 space-y-2.5 cursor-pointer hover:bg-[#F4F1EA]/50 dark:hover:bg-[#262420]/50 transition-colors',
                    isSelected
                      ? 'border-[#1F5D50] ring-1 ring-[#1F5D50]/20 bg-[#1F5D50]/5'
                      : 'border-[#E6E1D8] dark:border-[#2E2C28]'
                  )}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-start gap-2.5 min-w-0">
                      <div
                        className="pt-0.5"
                        onClick={(e) => {
                          e.stopPropagation();
                          if (!isDisabled || isSelected) {
                            toggleCandidateCompare(cand.id, cand.job_id);
                          }
                        }}
                      >
                        <input
                          type="checkbox"
                          checked={isSelected}
                          disabled={isDisabled}
                          title={checkboxTooltip}
                          onChange={() => {}}
                          className="rounded border-[#E6E1D8] dark:border-[#2E2C28] text-[#1F5D50] focus:ring-[#1F5D50] disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
                        />
                      </div>
                      <div className="min-w-0">
                        <div className="flex items-center gap-1.5">
                          <h4 className="text-table-body font-medium text-ink dark:text-ink-dark truncate">
                            {cand.candidate_name || cand.filename}
                          </h4>
                          {cand.has_ml_work && <Badge variant="ml">ML</Badge>}
                        </div>
                        <p className="text-secondary font-medium text-ink-muted dark:text-ink-dark-muted truncate mt-0.5">
                          {cand.job_title}
                        </p>
                      </div>
                    </div>

                    <div className="text-right shrink-0">
                      <div className="flex items-center gap-1">
                        <RecommendationBadge recommendation={cand.hr_override_status || cand.recommendation} />
                        {cand.hr_override_status && (
                          <span className="text-[10px] text-ink-muted">(edited)</span>
                        )}
                      </div>
                    </div>
                  </div>

                  {/* Score bar */}
                  {cand.status === 'completed' && cand.score !== null && (
                    <div className="space-y-1">
                      <div className="flex justify-between text-secondary">
                        <span className="text-ink-muted dark:text-ink-dark-muted">Score</span>
                        <div className="flex items-baseline gap-1">
                          <span className="text-score font-semibold tabular-nums text-ink dark:text-ink-dark">
                            {Math.round(cand.score)}
                          </span>
                          <span className="text-caption text-ink-muted dark:text-ink-dark-muted">/100</span>
                        </div>
                      </div>
                      <div className="h-[3px] w-full bg-[#E6E1D8] dark:bg-[#2E2C28] rounded-full overflow-hidden">
                        <div
                          className={cn(
                            'h-full rounded-full',
                            cand.score >= 75
                              ? 'bg-[#1F5D50] dark:bg-[#4ADE80]'
                              : cand.score >= 50
                              ? 'bg-[#D97706] dark:bg-[#FBBF24]'
                              : 'bg-[#DC2626] dark:bg-[#F87171]'
                          )}
                          style={{ width: `${Math.min(100, Math.max(0, cand.score))}%` }}
                        />
                      </div>
                    </div>
                  )}

                  {/* Skills tags */}
                  <div className="flex flex-wrap gap-1">
                    {cand.matched_skills.slice(0, 3).map((sk: string, i: number) => (
                      <span
                        key={i}
                        className="text-caption px-2 py-0.5 rounded-[3px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-[#F4F1EA]/50 dark:bg-[#262420]/50 text-ink dark:text-ink-dark"
                      >
                        {sk}
                      </span>
                    ))}
                    {cand.matched_skills.length > 3 && (
                      <span className="text-caption text-ink-muted">
                        +{cand.matched_skills.length - 3}
                      </span>
                    )}
                  </div>
                </div>
              );
            })}
          </div>
        </>
      )}
    </div>

    {/* Candidate Detail Slide-Over Drawer */}
    <CandidateDetailDrawer
      isOpen={selectedCandidateId !== null}
      onClose={() => setSelectedCandidateId(null)}
      candidateDetail={candidateDetail}
      isLoading={detailLoading}
      actions={candidateActions}
    />

    {/* Shared Action Modals (Delete & Re-screen confirmations) */}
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

    {/* Candidate Side-by-Side Comparison Modal */}
    <CandidateCompareModal
      isOpen={isCompareOpen}
      onClose={() => setIsCompareOpen(false)}
      candidates={compareCandidatesData}
      jobTitle={activeCompareJobTitle}
      onOpenCandidate={(candId) => {
        setIsCompareOpen(false);
        setSelectedCandidateId(candId);
      }}
    />
  </div>
);
};
