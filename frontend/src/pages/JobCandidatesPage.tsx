import React, { useState, useRef, useMemo, useEffect } from 'react';
import { useParams, Link, useSearchParams } from 'react-router-dom';
import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import {
  ArrowLeft,
  UploadCloud,
  Search,
  Clock,
  Trash2,
  Loader2,
  FileSpreadsheet,
  FileText,
  ChevronLeft,
  ChevronRight,
  Sparkles,
  Users,
  RefreshCw,
} from 'lucide-react';
import { ResponsiveContainer, BarChart, Bar, Tooltip as RechartsTooltip } from 'recharts';
import { getJobs, Job } from '../api/jobs';
import {
  getPaginatedCandidates,
  getCandidateDetail,
  compareCandidates,
  uploadCandidates,
  exportJobCandidatesCsv,
  exportJobCandidatesPdf,
  CandidateDetail,
} from '../api/candidates';
import { useToast } from '../hooks/useToast';
import { cn } from '../lib/utils';
import { ApiError } from '../api/client';
import { Button } from '../components/ui/Button';
import { RecommendationBadge } from '../components/ui/Badge';
import { EmptyState } from '../components/ui/EmptyState';
import { CandidateDetailDrawer } from '../components/CandidateDetailDrawer';
import { CandidateCompareModal } from '../components/CandidateCompareModal';
import { CandidateActionModals } from '../components/CandidateActionModals';
import { useCandidateActions } from '../hooks/useCandidateActions';
import { useAuth } from '../hooks/useAuth';

export const JobCandidatesPage: React.FC = () => {
  const { id } = useParams<{ id: string }>();
  const jobId = Number(id);
  const queryClient = useQueryClient();
  const { user } = useAuth();
  const { toast } = useToast();
  const fileInputRef = useRef<HTMLInputElement>(null);
  const [searchParams, setSearchParams] = useSearchParams();

  // Filters synced to URL (reads both recommendation and legacy verdict)
  const searchFromUrl = searchParams.get('q') || '';
  const verdictFromUrl = searchParams.get('recommendation') || searchParams.get('verdict') || 'all';
  const mlFromUrl = searchParams.get('ml') === 'true';
  const minScoreFromUrl = Number(searchParams.get('min_score')) || 0;
  const sortFromUrl = (searchParams.get('sort') as 'score' | 'created_at' | 'name') || 'score';
  const orderFromUrl = (searchParams.get('order') as 'desc' | 'asc') || 'desc';
  const pageFromUrl = Number(searchParams.get('page')) || 1;

  // Local state for immediate typing feedback
  const [searchInput, setSearchInput] = useState(searchFromUrl);
  const [debouncedSearch, setDebouncedSearch] = useState(searchFromUrl);

  // Debounce search input by 300ms
  useEffect(() => {
    const handler = setTimeout(() => {
      setDebouncedSearch(searchInput);
      setSearchParams(
        (prev) => {
          const next = new URLSearchParams(prev);
          if (searchInput.trim()) {
            next.set('q', searchInput.trim());
          } else {
            next.delete('q');
          }
          next.set('page', '1');
          return next;
        },
        { replace: true }
      );
    }, 300);
    return () => clearTimeout(handler);
  }, [searchInput, setSearchParams]);

  // Drawer / Selection
  const [selectedCandidateId, setSelectedCandidateId] = useState<number | null>(null);

  // Shared Candidate Actions (Re-screen, Delete, HR Review)
  const candidateActions = useCandidateActions({
    onCandidateDeleted: (deletedId) => {
      if (selectedCandidateId === deletedId) {
        setSelectedCandidateId(null);
      }
      setSelectedCompareIds((prev) => prev.filter((id) => id !== deletedId));
    },
  });

  // Comparison multi-selection (2-3 candidates)
  const [selectedCompareIds, setSelectedCompareIds] = useState<number[]>([]);
  const [isCompareOpen, setIsCompareOpen] = useState(false);
  const [compareCandidatesData, setCompareCandidatesData] = useState<CandidateDetail[]>([]);
  const [isFetchingCompare, setIsFetchingCompare] = useState(false);

  // Export loading state
  const [isExportingCsv, setIsExportingCsv] = useState(false);
  const [isExportingPdf, setIsExportingPdf] = useState(false);

  // Upload state
  const [isDragging, setIsDragging] = useState(false);
  const [uploadFiles, setUploadFiles] = useState<File[]>([]);
  const [uploadResults, setUploadResults] = useState<
    Array<{ name: string; status: string; error?: string; score?: number }>
  >([]);

  // Fetch job opening details
  const { data: jobs = [] } = useQuery<Job[]>({
    queryKey: ['jobs'],
    queryFn: getJobs,
  });
  const currentJob = jobs.find((j) => j.id === jobId);

  useEffect(() => {
    document.title = currentJob ? `Techwave CV Screener | ${currentJob.title}` : 'Techwave CV Screener | Candidates';
  }, [currentJob]);

  // Fetch candidates list with pagination & stats
  const {
    data: pagedData,
    isLoading: candidatesLoading,
    isError: candidatesError,
    refetch: refetchCandidates,
  } = useQuery({
    queryKey: [
      'candidates',
      jobId,
      debouncedSearch,
      verdictFromUrl,
      mlFromUrl,
      minScoreFromUrl,
      sortFromUrl,
      orderFromUrl,
      pageFromUrl,
    ],
    queryFn: () =>
      getPaginatedCandidates(jobId, {
        q: debouncedSearch || undefined,
        recommendation: verdictFromUrl !== 'all' ? verdictFromUrl : undefined,
        has_ml_work: mlFromUrl ? true : undefined,
        min_score: minScoreFromUrl > 0 ? minScoreFromUrl : undefined,
        sort_by: sortFromUrl,
        order: orderFromUrl,
        page: pageFromUrl,
        page_size: 25,
      }),
    enabled: !isNaN(jobId),
  });

  const candidates = pagedData?.items || [];
  const stats = pagedData?.stats;
  const totalCount = pagedData?.total || 0;
  const totalPages = pagedData?.total_pages || 1;

  // Fetch candidate detail for slide-over drawer
  const { data: candidateDetail, isLoading: detailLoading } = useQuery<CandidateDetail>({
    queryKey: ['candidate-detail', selectedCandidateId],
    queryFn: () => getCandidateDetail(selectedCandidateId!),
    enabled: selectedCandidateId !== null,
  });

  // Upload mutation
  const uploadMutation = useMutation({
    mutationFn: (files: File[]) => uploadCandidates(jobId, files),
    onSuccess: (data) => {
      queryClient.invalidateQueries({ queryKey: ['candidates', jobId] });
      queryClient.invalidateQueries({ queryKey: ['jobs'] });
      setUploadResults(
        data.candidates.map((c) => ({
          name: c.filename,
          status: c.status,
          error: c.error,
          score: c.score,
        }))
      );
      toast(`Screened ${data.processed} resume(s).`, 'success');
      setUploadFiles([]);
    },
    onError: (err: unknown) => {
      const msg = err instanceof ApiError ? err.message : 'Upload and screening failed';
      toast(msg, 'error');
    },
  });

  // Filter setters that sync to URL query params
  const updateFilterParam = (key: string, value: string | null) => {
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        if (key === 'verdict' || key === 'recommendation') {
          if (!value || value === 'all') {
            next.delete('verdict');
            next.delete('recommendation');
          } else {
            next.set('recommendation', value);
            next.delete('verdict');
          }
        } else {
          if (value === null || value === '' || value === 'all' || value === '0') {
            next.delete(key);
          } else {
            next.set(key, value);
          }
        }
        next.set('page', '1');
        return next;
      },
      { replace: true }
    );
  };

  const handlePageChange = (newPage: number) => {
    if (newPage < 1 || newPage > totalPages) return;
    setSearchParams(
      (prev) => {
        const next = new URLSearchParams(prev);
        next.set('page', newPage.toString());
        return next;
      },
      { replace: true }
    );
  };

  // Compare selection toggle
  const toggleCandidateCompare = (candId: number) => {
    setSelectedCompareIds((prev) => {
      if (prev.includes(candId)) {
        return prev.filter((id) => id !== candId);
      }
      if (prev.length >= 3) {
        toast('You can compare at most 3 candidates at once.', 'info');
        return prev;
      }
      return [...prev, candId];
    });
  };

  // Open Compare Modal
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
      toast(err?.message || 'Failed to load candidate details for comparison.', 'error');
    } finally {
      setIsFetchingCompare(false);
    }
  };

  // Export CSV
  const handleExportCsv = async () => {
    setIsExportingCsv(true);
    try {
      const blob = await exportJobCandidatesCsv(jobId, {
        q: debouncedSearch || undefined,
        recommendation: verdictFromUrl !== 'all' ? verdictFromUrl : undefined,
        has_ml_work: mlFromUrl ? true : undefined,
        min_score: minScoreFromUrl > 0 ? minScoreFromUrl : undefined,
        sort_by: sortFromUrl,
        order: orderFromUrl,
      });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      const dateStr = new Date().toISOString().split('T')[0];
      const slug = (currentJob?.title || 'job').toLowerCase().replace(/[^a-z0-9]+/g, '_');
      a.download = `cv-screening_${slug}_${dateStr}.csv`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
      try {
        localStorage.setItem(`cv_screener_has_exported_${user?.id || 'guest'}`, 'true');
        queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      } catch {}
      toast('CSV exported successfully.', 'success');
    } catch (err) {
      toast('Failed to export CSV.', 'error');
    } finally {
      setIsExportingCsv(false);
    }
  };

  // Export PDF
  const handleExportPdf = async () => {
    setIsExportingPdf(true);
    try {
      const blob = await exportJobCandidatesPdf(jobId, {
        q: debouncedSearch || undefined,
        recommendation: verdictFromUrl !== 'all' ? verdictFromUrl : undefined,
        has_ml_work: mlFromUrl ? true : undefined,
        min_score: minScoreFromUrl > 0 ? minScoreFromUrl : undefined,
        sort_by: sortFromUrl,
        order: orderFromUrl,
      });
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      const dateStr = new Date().toISOString().split('T')[0];
      const slug = (currentJob?.title || 'job').toLowerCase().replace(/[^a-z0-9]+/g, '_');
      a.download = `cv-screening_${slug}_${dateStr}.pdf`;
      document.body.appendChild(a);
      a.click();
      a.remove();
      window.URL.revokeObjectURL(url);
      try {
        localStorage.setItem(`cv_screener_has_exported_${user?.id || 'guest'}`, 'true');
        queryClient.invalidateQueries({ queryKey: ['dashboard-summary'] });
      } catch {}
      toast('PDF summary downloaded.', 'success');
    } catch (err) {
      toast('Failed to export PDF summary.', 'error');
    } finally {
      setIsExportingPdf(false);
    }
  };

  // File drop handler
  const handleDrop = (e: React.DragEvent) => {
    e.preventDefault();
    setIsDragging(false);
    if (e.dataTransfer.files && e.dataTransfer.files.length > 0) {
      handleFilesSelected(Array.from(e.dataTransfer.files));
    }
  };

  const handleFilesSelected = (files: File[]) => {
    const validFiles = files.filter((f) => {
      const ext = f.name.toLowerCase().split('.').pop();
      return ext === 'pdf' || ext === 'docx';
    });

    if (validFiles.length === 0) {
      toast('Please upload PDF or DOCX files.', 'error');
      return;
    }

    if (validFiles.length > 20) {
      toast('Maximum 20 files per batch.', 'error');
      return;
    }

    setUploadFiles(validFiles);
    setUploadResults([]);
    uploadMutation.mutate(validFiles);
  };

  // Recharts score distribution histogram data
  const scoreHistogramData = useMemo(() => {
    if (!stats?.score_histogram) return [];
    return stats.score_histogram.map((count, idx) => ({
      range: `${idx * 10}`,
      count,
    }));
  }, [stats?.score_histogram]);

  return (
    <div className="space-y-6">
      {/* Top Breadcrumb & Job Header */}
      <div className="space-y-3">
        <Link
          to="/jobs"
          className="inline-flex items-center gap-1.5 text-secondary text-ink-muted hover:text-ink dark:text-ink-dark-muted dark:hover:text-ink-dark transition-colors"
        >
          <ArrowLeft className="w-3.5 h-3.5" />
          <span>Back to jobs</span>
        </Link>

        {currentJob ? (
          <div className="p-5 rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="space-y-2">
              <div className="flex items-center gap-2.5">
                <h1 className="text-page-title font-semibold tracking-tight text-ink dark:text-ink-dark">
                  {currentJob.title}
                </h1>
                <span className="text-caption px-2 py-0.5 rounded-[4px] border border-[#E6E1D8] dark:border-[#2E2C28] text-ink-muted dark:text-ink-dark-muted">
                  v{currentJob.version}
                </span>
              </div>
              <p className="text-body text-ink-muted dark:text-ink-dark-muted line-clamp-2 max-w-2xl">
                {currentJob.description}
              </p>
              <div className="flex flex-wrap items-center gap-2 pt-1">
                <span className="inline-flex items-center gap-1.5 text-caption px-2.5 py-1 rounded-[4px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-[#F4F1EA] dark:bg-[#262420] text-ink dark:text-ink-dark">
                  <Clock className="w-3.5 h-3.5 text-ink-muted dark:text-ink-dark-muted" />
                  <span>{currentJob.required_experience_years}+ years experience</span>
                </span>
                {currentJob.required_skills.map((s, idx) => (
                  <span
                    key={idx}
                    className="text-caption px-2.5 py-1 rounded-[4px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-[#FAF8F5] dark:bg-[#1E1D1A] text-ink-muted dark:text-ink-dark-muted"
                  >
                    {s}
                  </span>
                ))}
              </div>
            </div>

            <div className="text-left sm:text-right shrink-0">
              <span className="text-caption text-ink-muted dark:text-ink-dark-muted block">Total screened</span>
              <p className="text-section-title font-semibold tabular-nums text-ink dark:text-ink-dark mt-0.5">
                {stats?.total ?? 0} {(stats?.total ?? 0) === 1 ? 'candidate' : 'candidates'}
              </p>
            </div>
          </div>
        ) : (
          <div className="h-28 rounded-[6px] bg-[#FAF8F5] dark:bg-[#201F1C] border border-[#E6E1D8] dark:border-[#2E2C28] animate-pulse" />
        )}
      </div>

      {/* Summary Strip & Score Distribution Bar Chart */}
      {stats && (
        <div className="p-4 rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] grid grid-cols-1 lg:grid-cols-12 gap-4 items-center">
          {/* Key Metrics */}
          <div className="lg:col-span-8 grid grid-cols-2 sm:grid-cols-5 gap-3">
            <div>
              <span className="text-caption text-ink-muted dark:text-ink-dark-muted block">Total CVs</span>
              <p className="text-score font-semibold tabular-nums text-ink dark:text-ink-dark mt-0.5">
                {stats.total}
              </p>
            </div>
            <div>
              <span className="text-caption text-ink-muted dark:text-ink-dark-muted flex items-center gap-1.5">
                <span className="w-2 h-2 rounded-full bg-emerald-600 dark:bg-emerald-400" />
                <span>Shortlist</span>
              </span>
              <p className="text-score font-semibold tabular-nums text-emerald-700 dark:text-emerald-400 mt-0.5">
                {stats.shortlist_count}
              </p>
            </div>
            <div>
              <span className="text-caption text-ink-muted dark:text-ink-dark-muted flex items-center gap-1.5">
                <span className="w-2 h-2 rounded-full bg-amber-500" />
                <span>Maybe</span>
              </span>
              <p className="text-score font-semibold tabular-nums text-amber-700 dark:text-amber-400 mt-0.5">
                {stats.maybe_count}
              </p>
            </div>
            <div>
              <span className="text-caption text-ink-muted dark:text-ink-dark-muted flex items-center gap-1.5">
                <span className="w-2 h-2 rounded-full bg-red-600 dark:bg-red-400" />
                <span>Reject</span>
              </span>
              <p className="text-score font-semibold tabular-nums text-red-700 dark:text-red-400 mt-0.5">
                {stats.reject_count}
              </p>
            </div>
            <div>
              <span className="text-caption text-ink-muted dark:text-ink-dark-muted block">Avg Score</span>
              <p className="text-score font-semibold tabular-nums text-ink dark:text-ink-dark mt-0.5">
                {stats.avg_score}
                <span className="text-caption text-ink-muted font-normal">/100</span>
              </p>
            </div>
          </div>

          {/* Compact Score Distribution Chart */}
          <div className="lg:col-span-4 pl-0 lg:pl-4 border-t lg:border-t-0 lg:border-l border-[#E6E1D8] dark:border-[#2E2C28] pt-3 lg:pt-0">
            <div className="flex items-center justify-between mb-1">
              <span className="text-caption font-medium text-ink-muted dark:text-ink-dark-muted">
                Score distribution (0-100)
              </span>
              <span className="sr-only">Score histogram in 10-point bins</span>
            </div>
            <div className="h-10 w-full">
              <ResponsiveContainer width="100%" height="100%">
                <BarChart data={scoreHistogramData} margin={{ top: 2, right: 2, left: 2, bottom: 0 }}>
                  <RechartsTooltip
                    cursor={{ fill: 'rgba(31,93,80,0.06)' }}
                    content={({ active, payload }) => {
                      if (active && payload && payload.length) {
                        const data = payload[0].payload;
                        return (
                          <div className="px-2 py-1 bg-[#1A1A17] text-white text-[11px] rounded shadow-md">
                            Score {data.range}s: {data.count} candidates
                          </div>
                        );
                      }
                      return null;
                    }}
                  />
                  <Bar dataKey="count" fill="#1F5D50" radius={[2, 2, 0, 0]} />
                </BarChart>
              </ResponsiveContainer>
            </div>
          </div>
        </div>
      )}

      {/* Upload Zone */}
      <div
        onDragOver={(e) => {
          e.preventDefault();
          setIsDragging(true);
        }}
        onDragLeave={() => setIsDragging(false)}
        onDrop={handleDrop}
        onClick={() => fileInputRef.current?.click()}
        className={cn(
          'border border-dashed rounded-[6px] p-6 sm:p-8 text-center cursor-pointer transition-colors duration-150 flex flex-col items-center justify-center gap-2 select-none',
          isDragging
            ? 'border-[#1F5D50] bg-[#1F5D50]/5 dark:border-[#38A189] dark:bg-[#38A189]/5'
            : 'border-[#E6E1D8] dark:border-[#2E2C28] hover:border-[#1F5D50]/40 dark:hover:border-[#38A189]/40 bg-white dark:bg-[#201F1C]'
        )}
      >
        <input
          ref={fileInputRef}
          type="file"
          multiple
          accept=".pdf,.docx"
          className="hidden"
          onChange={(e) => {
            if (e.target.files) {
              handleFilesSelected(Array.from(e.target.files));
            }
          }}
        />

        <div className="p-2.5 rounded-full bg-[#FAF8F5] dark:bg-[#1E1D1A] border border-[#E6E1D8] dark:border-[#2E2C28]">
          <UploadCloud className="w-5 h-5 text-[#1F5D50] dark:text-[#38A189]" />
        </div>

        <div>
          <p className="text-body font-medium text-ink dark:text-ink-dark">
            Drop CVs here, or <span className="text-[#1F5D50] dark:text-[#38A189]">browse</span>
          </p>
          <p className="text-secondary text-ink-muted dark:text-ink-dark-muted mt-0.5">
            PDF or DOCX, up to 20 files at once (max 5 MB each)
          </p>
        </div>

        {uploadMutation.isPending && (
          <div className="flex items-center gap-2 mt-2 text-secondary text-[#1F5D50] dark:text-[#38A189]">
            <Loader2 className="w-4 h-4 animate-spin" />
            <span>Screening {uploadFiles.length} file(s)...</span>
          </div>
        )}
      </div>

      {/* Upload Results List */}
      {uploadResults.length > 0 && (
        <div className="p-4 rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] space-y-2">
          <p className="text-secondary font-medium text-ink dark:text-ink-dark">Latest upload results</p>
          <div className="divide-y divide-[#E6E1D8] dark:divide-[#2E2C28] text-secondary">
            {uploadResults.map((r, i) => (
              <div key={i} className="py-2 flex items-center justify-between text-secondary">
                <span className="truncate max-w-xs sm:max-w-md text-ink dark:text-ink-dark">{r.name}</span>
                <div className="flex items-center gap-2">
                  {r.score !== undefined && (
                    <span className="text-caption font-semibold tabular-nums text-ink dark:text-ink-dark">
                      {Math.round(r.score)}/100
                    </span>
                  )}
                  <span
                    className={cn(
                      'text-caption px-2 py-0.5 rounded-[4px] font-medium',
                      r.status === 'completed'
                        ? 'bg-emerald-50 text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-400'
                        : r.status === 'cached'
                        ? 'bg-sky-50 text-sky-700 dark:bg-sky-950/40 dark:text-sky-400'
                        : 'bg-red-50 text-red-700 dark:bg-red-950/40 dark:text-red-400'
                    )}
                  >
                    {r.status}
                  </span>
                </div>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Toolbar: Search, Filters, Multi-Compare, Export */}
      <div className="p-4 rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] space-y-3">
        <div className="flex flex-col md:flex-row items-stretch md:items-center justify-between gap-3">
          {/* Search Input */}
          <div className="relative flex-1 max-w-md">
            <Search className="w-4 h-4 absolute left-3 top-1/2 -translate-y-1/2 text-ink-muted dark:text-ink-dark-muted pointer-events-none" />
            <input
              type="text"
              placeholder="Search name, email, or skill..."
              value={searchInput}
              onChange={(e) => setSearchInput(e.target.value)}
              className="w-full pl-9 pr-3 py-1.5 text-secondary rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-[#FAF8F5] dark:bg-[#1C1B18] text-ink dark:text-ink-dark placeholder:text-ink-muted focus:outline-none focus:ring-1 focus:ring-[#1F5D50]"
            />
          </div>

          {/* Action buttons: Compare, Export CSV, Export PDF */}
          <div className="flex flex-wrap items-center gap-2">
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

            <Button
              variant="secondary"
              size="sm"
              onClick={handleExportCsv}
              isLoading={isExportingCsv}
              title="Download UTF-8 CSV with formula protection"
            >
              <FileSpreadsheet className="w-3.5 h-3.5" />
              <span>CSV</span>
            </Button>

            <Button
              variant="secondary"
              size="sm"
              onClick={handleExportPdf}
              isLoading={isExportingPdf}
              title="Download executive PDF summary"
            >
              <FileText className="w-3.5 h-3.5" />
              <span>PDF</span>
            </Button>
          </div>
        </div>

        {/* Filter controls row */}
        <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-[#E6E1D8] dark:border-[#2E2C28] text-secondary">
          {/* Recommendation filter */}
          <div className="flex items-center gap-1.5">
            <span className="text-caption text-ink-muted dark:text-ink-dark-muted">Verdict:</span>
            <select
              value={verdictFromUrl}
              onChange={(e) => updateFilterParam('verdict', e.target.value)}
              className="text-secondary py-1 px-2 rounded-[4px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-[#FAF8F5] dark:bg-[#1C1B18] text-ink dark:text-ink-dark focus:outline-none focus:ring-1 focus:ring-[#1F5D50]"
            >
              <option value="all">All verdicts</option>
              <option value="Shortlist">Shortlist (&ge;75)</option>
              <option value="Maybe">Maybe (50-74)</option>
              <option value="Reject">Reject (&lt;50)</option>
            </select>
          </div>

          {/* ML-only toggle */}
          <button
            type="button"
            onClick={() => updateFilterParam('ml', mlFromUrl ? null : 'true')}
            className={cn(
              'px-2.5 py-1 text-secondary rounded-[4px] border transition-colors flex items-center gap-1.5 font-medium',
              mlFromUrl
                ? 'border-[#1F5D50] bg-[#1F5D50]/10 text-[#1F5D50] dark:text-[#38A189]'
                : 'border-[#E6E1D8] dark:border-[#2E2C28] text-ink-muted hover:text-ink dark:text-ink-dark-muted'
            )}
          >
            <Sparkles className="w-3 h-3" />
            <span>ML projects only</span>
          </button>

          {/* Min score slider */}
          <div className="flex items-center gap-2">
            <span className="text-caption text-ink-muted dark:text-ink-dark-muted">Min score:</span>
            <input
              type="range"
              min="0"
              max="90"
              step="5"
              value={minScoreFromUrl}
              onChange={(e) => updateFilterParam('min_score', e.target.value)}
              className="w-20 accent-[#1F5D50]"
            />
            <span className="text-caption tabular-nums font-medium text-ink dark:text-ink-dark w-6">
              {minScoreFromUrl > 0 ? minScoreFromUrl : '0'}
            </span>
          </div>

          {/* Sort selector */}
          <div className="flex items-center gap-1.5 ml-auto">
            <span className="text-caption text-ink-muted dark:text-ink-dark-muted">Sort:</span>
            <select
              value={`${sortFromUrl}_${orderFromUrl}`}
              onChange={(e) => {
                const [s, o] = e.target.value.split('_');
                setSearchParams(
                  (prev) => {
                    const next = new URLSearchParams(prev);
                    next.set('sort', s);
                    next.set('order', o);
                    next.set('page', '1');
                    return next;
                  },
                  { replace: true }
                );
              }}
              className="text-secondary py-1 px-2 rounded-[4px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-[#FAF8F5] dark:bg-[#1C1B18] text-ink dark:text-ink-dark focus:outline-none focus:ring-1 focus:ring-[#1F5D50]"
            >
              <option value="score_desc">Score: high to low</option>
              <option value="score_asc">Score: low to high</option>
              <option value="name_asc">Name: A to Z</option>
              <option value="created_at_desc">Screened date: newest</option>
            </select>
          </div>
        </div>
      </div>

      {/* Candidates List: Table on Desktop, Cards on Mobile */}
      {candidatesLoading ? (
        <div className="p-8 rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] space-y-3">
          {Array.from({ length: 4 }).map((_, i) => (
            <div key={i} className="h-12 rounded bg-[#F4F1EA] dark:bg-[#262420] animate-pulse" />
          ))}
        </div>
      ) : candidatesError ? (
        <div className="p-8 text-center rounded-[6px] border border-[#FECACA] dark:border-[#4A2424] bg-[#FEF2F2] dark:bg-[#2E1818] space-y-3">
          <p className="font-semibold text-body text-[#B91C1C] dark:text-[#F87171]">
            Failed to load candidates
          </p>
          <p className="text-secondary text-ink-muted">Please check your connection and try again.</p>
          <Button variant="secondary" size="sm" onClick={() => refetchCandidates()}>
            <RefreshCw className="w-3.5 h-3.5 mr-1" />
            <span>Retry</span>
          </Button>
        </div>
      ) : candidates.length === 0 ? (
        <EmptyState
          title="No candidates found"
          description={
            debouncedSearch || verdictFromUrl !== 'all' || minScoreFromUrl > 0 || mlFromUrl
              ? 'Try adjusting your search query or filters.'
              : 'Drop some resume files above to start screening.'
          }
          action={
            <Button
              variant="secondary"
              size="sm"
              onClick={() => {
                setSearchInput('');
                setSearchParams(new URLSearchParams());
              }}
            >
              Clear all filters
            </Button>
          }
        />
      ) : (
        <div className="space-y-4">
          {/* Desktop Table View */}
          <div className="hidden md:block rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] overflow-hidden">
            <table className="w-full text-left border-collapse">
              <thead>
                <tr className="border-b border-[#E6E1D8] dark:border-[#2E2C28] bg-[#FAF8F5] dark:bg-[#1E1D1A]">
                  <th className="py-2.5 pl-4 pr-2 w-8">
                    <span className="sr-only">Select</span>
                  </th>
                  <th className="py-2.5 px-3 text-table-header font-medium text-ink-muted dark:text-ink-dark-muted w-10">
                    #
                  </th>
                  <th className="py-2.5 px-3 text-table-header font-medium text-ink-muted dark:text-ink-dark-muted">
                    Candidate
                  </th>
                  <th className="py-2.5 px-3 text-table-header font-medium text-ink-muted dark:text-ink-dark-muted w-32">
                    Score
                  </th>
                  <th className="py-2.5 px-3 text-table-header font-medium text-ink-muted dark:text-ink-dark-muted w-36">
                    Verdict
                  </th>
                  <th className="py-2.5 px-3 text-table-header font-medium text-ink-muted dark:text-ink-dark-muted">
                    Top skills
                  </th>
                  <th className="py-2.5 px-3 text-table-header font-medium text-ink-muted dark:text-ink-dark-muted w-24">
                    Experience
                  </th>
                  <th className="py-2.5 pr-4 pl-2 text-right text-table-header font-medium text-ink-muted dark:text-ink-dark-muted w-20">
                    Actions
                  </th>
                </tr>
              </thead>
              <tbody className="divide-y divide-[#E6E1D8] dark:divide-[#2E2C28]">
                {candidates.map((c, idx) => {
                  const rank = (pageFromUrl - 1) * 25 + idx + 1;
                  const isCompareSelected = selectedCompareIds.includes(c.id);
                  const isCompareDisabled = !isCompareSelected && selectedCompareIds.length >= 3;
                  const compareTooltip = isCompareSelected
                    ? 'Deselect candidate'
                    : isCompareDisabled
                    ? 'Select up to 3 candidates to compare'
                    : 'Select to compare';
                  const effectiveVerdict = c.hr_override_status || c.recommendation;

                  return (
                    <tr
                      key={c.id}
                      className={cn(
                        'hover:bg-[#FAF8F5] dark:hover:bg-[#262420]/60 cursor-pointer transition-colors text-table-body',
                        isCompareSelected && 'bg-[#1F5D50]/5 dark:bg-[#1F5D50]/10'
                      )}
                      onClick={() => setSelectedCandidateId(c.id)}
                    >
                      {/* Checkbox for comparison */}
                      <td
                        className="py-3 pl-4 pr-2"
                        onClick={(e) => {
                          e.stopPropagation();
                          if (!isCompareDisabled || isCompareSelected) {
                            toggleCandidateCompare(c.id);
                          }
                        }}
                      >
                        <input
                          type="checkbox"
                          checked={isCompareSelected}
                          disabled={isCompareDisabled}
                          onChange={() => {}}
                          className="rounded border-[#E6E1D8] dark:border-[#2E2C28] text-[#1F5D50] focus:ring-[#1F5D50] disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
                          title={compareTooltip}
                        />
                      </td>

                      {/* Rank */}
                      <td className="py-3 px-3 text-secondary text-ink-muted dark:text-ink-dark-muted tabular-nums">
                        {rank}
                      </td>

                      {/* Candidate Name & Email */}
                      <td className="py-3 px-3">
                        <div className="space-y-0.5 max-w-xs">
                          <div className="flex items-center gap-1.5">
                            <span className="font-medium text-ink dark:text-ink-dark truncate">
                              {c.candidate_name || c.filename}
                            </span>
                            {c.has_ml_work && (
                              <span className="text-[10px] px-1 py-0.2 rounded bg-[#1F5D50]/10 text-[#1F5D50] dark:text-[#38A189] font-medium shrink-0">
                                ML
                              </span>
                            )}
                          </div>
                          {c.candidate_email && (
                            <p className="text-secondary text-ink-muted dark:text-ink-dark-muted truncate">
                              {c.candidate_email}
                            </p>
                          )}
                        </div>
                      </td>

                      {/* Score */}
                      <td className="py-3 px-3">
                        <div className="space-y-1">
                          <div className="flex items-baseline gap-1">
                            <span className="text-score font-semibold tabular-nums text-ink dark:text-ink-dark">
                              {Math.round(c.score ?? 0)}
                            </span>
                            <span className="text-caption text-ink-muted dark:text-ink-dark-muted">/100</span>
                          </div>
                          <div className="h-1 w-20 bg-[#E6E1D8] dark:bg-[#2E2C28] rounded-full overflow-hidden">
                            <div
                              className="h-full bg-[#1F5D50] dark:bg-[#34A08B] rounded-full transition-all duration-150"
                              style={{ width: `${Math.min(100, Math.max(0, c.score ?? 0))}%` }}
                            />
                          </div>
                        </div>
                      </td>

                      {/* Verdict */}
                      <td className="py-3 px-3">
                        <div className="flex items-center gap-1.5 flex-wrap">
                          <RecommendationBadge recommendation={effectiveVerdict} />
                          {c.hr_override_status && (
                            <span
                              className="text-[11px] px-1 py-0.2 rounded bg-[#F4F1EA] dark:bg-[#2A2824] text-ink-muted dark:text-ink-dark-muted font-normal"
                              title={`AI recommendation: ${c.recommendation}`}
                            >
                              edited
                            </span>
                          )}
                        </div>
                      </td>

                      {/* Top Skills */}
                      <td className="py-3 px-3">
                        <div className="flex flex-wrap items-center gap-1 max-w-sm">
                          {c.matched_skills.slice(0, 3).map((s, idx) => (
                            <span
                              key={idx}
                              className="text-caption px-1.5 py-0.5 rounded-[4px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-[#FAF8F5] dark:bg-[#1E1D1A] text-ink-muted dark:text-ink-dark-muted truncate max-w-[100px]"
                            >
                              {s}
                            </span>
                          ))}
                          {c.matched_skills.length > 3 && (
                            <span className="text-caption text-ink-muted dark:text-ink-dark-muted">
                              +{c.matched_skills.length - 3}
                            </span>
                          )}
                        </div>
                      </td>

                      {/* Experience */}
                      <td className="py-3 px-3 text-secondary text-ink-muted dark:text-ink-dark-muted tabular-nums">
                        {c.years_of_experience !== null && c.years_of_experience !== undefined
                          ? `${c.years_of_experience} yrs`
                          : 'N/A'}
                      </td>

                      {/* Actions */}
                      <td className="py-3 pr-4 pl-2 text-right">
                        <button
                          type="button"
                          onClick={(e) => {
                            e.stopPropagation();
                            candidateActions.requestDelete({
                              id: c.id,
                              name: c.candidate_name || c.filename,
                            });
                          }}
                          className="p-1 rounded text-ink-muted hover:text-red-600 dark:hover:text-red-400 transition-colors"
                          title="Delete candidate"
                        >
                          <Trash2 className="w-3.5 h-3.5" />
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>

          {/* Mobile Card List View (<768px) */}
          <div className="md:hidden space-y-3">
            {candidates.map((c, idx) => {
              const rank = (pageFromUrl - 1) * 25 + idx + 1;
              const isCompareSelected = selectedCompareIds.includes(c.id);
              const isCompareDisabled = !isCompareSelected && selectedCompareIds.length >= 3;
              const compareTooltip = isCompareSelected
                ? 'Deselect candidate'
                : isCompareDisabled
                ? 'Select up to 3 candidates to compare'
                : 'Select to compare';
              const effectiveVerdict = c.hr_override_status || c.recommendation;

              return (
                <div
                  key={c.id}
                  onClick={() => setSelectedCandidateId(c.id)}
                  className={cn(
                    'p-4 rounded-[6px] border bg-white dark:bg-[#201F1C] space-y-3 transition-colors cursor-pointer',
                    isCompareSelected
                      ? 'border-[#1F5D50] ring-1 ring-[#1F5D50]/20'
                      : 'border-[#E6E1D8] dark:border-[#2E2C28]'
                  )}
                >
                  <div className="flex items-start justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <input
                        type="checkbox"
                        checked={isCompareSelected}
                        disabled={isCompareDisabled}
                        title={compareTooltip}
                        onChange={(e) => {
                          e.stopPropagation();
                          if (!isCompareDisabled || isCompareSelected) {
                            toggleCandidateCompare(c.id);
                          }
                        }}
                        onClick={(e) => e.stopPropagation()}
                        className="rounded border-[#E6E1D8] dark:border-[#2E2C28] text-[#1F5D50] focus:ring-[#1F5D50] disabled:opacity-40 disabled:cursor-not-allowed cursor-pointer"
                      />
                      <span className="text-caption text-ink-muted tabular-nums">#{rank}</span>
                      <span className="font-medium text-body text-ink dark:text-ink-dark truncate">
                        {c.candidate_name || c.filename}
                      </span>
                    </div>

                    <div className="flex items-baseline gap-1">
                      <span className="text-score font-semibold tabular-nums text-ink dark:text-ink-dark">
                        {Math.round(c.score ?? 0)}
                      </span>
                      <span className="text-caption text-ink-muted">/100</span>
                    </div>
                  </div>

                  <div className="flex items-center justify-between text-secondary">
                    <div className="flex items-center gap-1.5">
                      <RecommendationBadge recommendation={effectiveVerdict} />
                      {c.hr_override_status && (
                        <span className="text-[11px] px-1 py-0.2 rounded bg-[#F4F1EA] dark:bg-[#2A2824] text-ink-muted">
                          edited
                        </span>
                      )}
                      {c.has_ml_work && (
                        <span className="text-[10px] px-1.5 py-0.5 rounded bg-[#1F5D50]/10 text-[#1F5D50] font-medium">
                          ML
                        </span>
                      )}
                    </div>
                    <span className="text-caption text-ink-muted tabular-nums">
                      {c.years_of_experience !== null ? `${c.years_of_experience} yrs exp` : ''}
                    </span>
                  </div>

                  {c.matched_skills.length > 0 && (
                    <div className="flex flex-wrap gap-1 pt-1 border-t border-[#E6E1D8] dark:border-[#2E2C28]">
                      {c.matched_skills.slice(0, 3).map((s, sIdx) => (
                        <span
                          key={sIdx}
                          className="text-caption px-1.5 py-0.5 rounded-[4px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-[#FAF8F5] dark:bg-[#1E1D1A] text-ink-muted"
                        >
                          {s}
                        </span>
                      ))}
                      {c.matched_skills.length > 3 && (
                        <span className="text-caption text-ink-muted">+{c.matched_skills.length - 3}</span>
                      )}
                    </div>
                  )}
                </div>
              );
            })}
          </div>

          {/* Server-side Pagination Strip */}
          <div className="p-3 rounded-[6px] border border-[#E6E1D8] dark:border-[#2E2C28] bg-white dark:bg-[#201F1C] flex flex-col sm:flex-row items-center justify-between gap-3 text-secondary text-ink-muted dark:text-ink-dark-muted">
            <span className="text-caption">
              Showing {(pageFromUrl - 1) * 25 + 1}–{Math.min(pageFromUrl * 25, totalCount)} of {totalCount} candidates
            </span>

            {totalPages > 1 && (
              <div className="flex items-center gap-1.5">
                <Button
                  variant="secondary"
                  size="sm"
                  disabled={pageFromUrl <= 1}
                  onClick={() => handlePageChange(pageFromUrl - 1)}
                  className="px-2"
                  aria-label="Previous page"
                >
                  <ChevronLeft className="w-3.5 h-3.5" />
                  <span>Prev</span>
                </Button>

                <span className="text-caption px-2 tabular-nums font-medium text-ink dark:text-ink-dark">
                  Page {pageFromUrl} of {totalPages}
                </span>

                <Button
                  variant="secondary"
                  size="sm"
                  disabled={pageFromUrl >= totalPages}
                  onClick={() => handlePageChange(pageFromUrl + 1)}
                  className="px-2"
                  aria-label="Next page"
                >
                  <span>Next</span>
                  <ChevronRight className="w-3.5 h-3.5" />
                </Button>
              </div>
            )}
          </div>
        </div>
      )}

      {/* Candidate Slide-over Drawer with Up/Down arrow cycling & HR Review */}
      <CandidateDetailDrawer
        isOpen={selectedCandidateId !== null}
        onClose={() => setSelectedCandidateId(null)}
        candidateDetail={candidateDetail}
        isLoading={detailLoading}
        actions={candidateActions}
        candidateIds={candidates.map((c) => c.id)}
        onSelectCandidate={(id) => setSelectedCandidateId(id)}
      />

      {/* Candidate Side-by-Side Comparison Modal */}
      <CandidateCompareModal
        isOpen={isCompareOpen}
        onClose={() => setIsCompareOpen(false)}
        candidates={compareCandidatesData}
        jobTitle={currentJob?.title}
        onOpenCandidate={(candId) => {
          setIsCompareOpen(false);
          setSelectedCandidateId(candId);
        }}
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
    </div>
  );
};
