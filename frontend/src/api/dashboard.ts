import { api } from './client';

export interface AttentionItem {
  id: number;
  candidate_id: number;
  job_id: number;
  job_title: string;
  candidate_name: string;
  filename: string;
  status: string;
  type: 'failed' | 'processing' | 'maybe_unreviewed';
  error_message?: string | null;
  created_at: string;
  score?: number | null;
  recommendation?: string | null;
}

export interface JobVerdictCounts {
  shortlist: number;
  maybe: number;
  reject: number;
  total: number;
}

export interface DashboardJobItem {
  id: number;
  title: string;
  candidate_count: number;
  verdict_counts: JobVerdictCounts;
  last_activity_at?: string | null;
  created_at: string;
}

export interface RecentActivityItem {
  id: string;
  type: 'screened' | 'reviewed' | 'failed';
  candidate_id: number;
  candidate_name: string;
  job_id: number;
  job_title: string;
  timestamp: string;
  verdict?: string | null;
  score?: number | null;
  details?: string | null;
}

export interface OnboardingStats {
  has_jobs: boolean;
  has_candidates: boolean;
  has_reviews: boolean;
  has_exports?: boolean;
}

export interface DashboardKpiStats {
  active_jobs: number;
  screened_cvs: number;
  shortlisted: number;
  pending_review: number;
}

export interface DashboardSummaryResponse {
  total_jobs: number;
  total_candidates: number;
  kpi_stats: DashboardKpiStats;
  attention_items: AttentionItem[];
  jobs: DashboardJobItem[];
  recent_activity: RecentActivityItem[];
  onboarding: OnboardingStats;
}

export async function getDashboardSummary(): Promise<DashboardSummaryResponse> {
  return api.get<DashboardSummaryResponse>('/dashboard/summary');
}
