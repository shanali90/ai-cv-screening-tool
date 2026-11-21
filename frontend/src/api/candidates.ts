import { api } from './client';

export interface MLProject {
  name: string;
  tools: string[];
  what_it_did: string;
  real_world_impact: string;
  quality_rating: number; // 1-5
  relevance_to_job: string;
}

export interface SubScores {
  skills_match: number;
  experience_relevance: number;
  education_fit: number;
  overall_relevance: number;
  ml_project_quality?: number | null;
}

export interface ScoreBreakdown {
  skills_match: number;
  experience_relevance: number;
  education_fit: number;
  overall_relevance: number;
  ml_project_quality?: number | null;
  final_score: number;
  recommendation: 'Shortlist' | 'Maybe' | 'Reject' | string;
  matched_skills: string[];
  missing_skills: string[];
  ml_redistributed?: boolean;
  // Legacy aliases
  skill_score?: number;
  experience_score?: number;
  ai_score?: number;
}

export interface EducationItem {
  degree: string;
  institution: string;
  year?: string;
}

export interface ExperienceItem {
  title: string;
  company: string;
  duration?: string;
  highlights: string[];
}

export interface CandidateResultJson {
  candidate_name: string;
  candidate_email?: string;
  candidate_phone?: string;
  email_present?: boolean;
  years_of_experience?: number;
  skills_found: string[];
  missing_skills: string[];
  experience_summary?: string;
  education_summary?: string;
  education: EducationItem[];
  experience: ExperienceItem[];
  match_score: number;
  key_strengths: string[];
  concerns: string[];
  recommendation: 'Shortlist' | 'Maybe' | 'Reject' | string;
  summary: string;
  has_ml_work?: boolean;
  ml_projects?: MLProject[];
  suspicious_content?: string | null;
  reasoning?: string;
  sub_scores?: SubScores;
  job_version: number;
  model_used: string;
  text_truncated?: boolean;
  repaired?: boolean;
  score_breakdown?: ScoreBreakdown;
}

export interface CandidateListItem {
  id: number;
  job_id: number;
  job_title?: string | null;
  filename: string;
  status: 'processing' | 'completed' | 'failed';
  score: number | null;
  recommendation: 'Shortlist' | 'Maybe' | 'Reject' | string | null;
  hr_override_status?: 'Shortlist' | 'Maybe' | 'Reject' | string | null;
  hr_notes?: string | null;
  reviewed_at?: string | null;
  reviewed_by_id?: number | null;
  candidate_name: string | null;
  candidate_email: string | null;
  candidate_phone: string | null;
  years_of_experience: number | null;
  matched_skills: string[];
  missing_skills?: string[];
  has_ml_work?: boolean;
  model_used: string | null;
  created_at: string;
  error_message: string | null;
}

export interface CandidateDetail {
  id: number;
  job_id: number;
  job_title?: string | null;
  filename: string;
  file_hash: string;
  status: 'processing' | 'completed' | 'failed';
  score: number | null;
  recommendation: 'Shortlist' | 'Maybe' | 'Reject' | string | null;
  extracted_text: string | null;
  error_message: string | null;
  result_json: CandidateResultJson | null;
  hr_override_status: string | null;
  hr_notes: string | null;
  reviewed_at?: string | null;
  reviewed_by_id?: number | null;
  created_at: string;
}

export interface CandidateUploadResult {
  filename: string;
  status: 'completed' | 'failed' | 'cached';
  candidate_id?: number;
  score?: number;
  recommendation?: string;
  error?: string;
}

export interface BatchUploadResponse {
  total_files: number;
  processed: number;
  failed: number;
  cached: number;
  candidates: CandidateUploadResult[];
}

export interface AiHealthResponse {
  status: 'connected' | 'connected_fallback' | 'quota_fallback' | 'ready' | 'error';
  model: string;
  fallback_model: string;
  active_model?: string;
  latency_ms?: number;
  response?: string;
  warning?: string;
  error?: string;
  cached?: boolean;
  message?: string;
  rate_limited?: boolean;
}

export interface CandidateFilterParams {
  q?: string;
  recommendation?: string;
  min_score?: number;
  has_ml_work?: boolean;
  sort_by?: 'score' | 'created_at' | 'name';
  order?: 'asc' | 'desc';
  paginate?: boolean;
  page?: number;
  page_size?: number;
}

export interface CandidateStats {
  total: number;
  shortlist_count: number;
  maybe_count: number;
  reject_count: number;
  avg_score: number;
  score_histogram: number[];
}

export interface PaginatedCandidatesResponse {
  items: CandidateListItem[];
  total: number;
  page: number;
  page_size: number;
  total_pages: number;
  stats: CandidateStats;
}

export interface ReviewCandidatePayload {
  hr_override_status?: 'Shortlist' | 'Maybe' | 'Reject' | null;
  hr_notes?: string | null;
}

export const uploadCandidates = async (
  jobId: number,
  files: File[]
): Promise<BatchUploadResponse> => {
  const formData = new FormData();
  files.forEach((file) => {
    formData.append('files', file);
  });
  return api.postForm<BatchUploadResponse>(`/jobs/${jobId}/candidates/upload`, formData);
};

export const getCandidates = async (
  jobId: number,
  params?: CandidateFilterParams
): Promise<CandidateListItem[]> => {
  const searchParams = new URLSearchParams();
  if (params?.q) searchParams.set('q', params.q);
  if (params?.recommendation) searchParams.set('recommendation', params.recommendation);
  if (params?.min_score !== undefined) searchParams.set('min_score', params.min_score.toString());
  if (params?.has_ml_work !== undefined) searchParams.set('has_ml_work', params.has_ml_work.toString());
  if (params?.sort_by) searchParams.set('sort_by', params.sort_by);
  if (params?.order) searchParams.set('order', params.order);

  const queryStr = searchParams.toString();
  const endpoint = `/jobs/${jobId}/candidates${queryStr ? `?${queryStr}` : ''}`;
  return api.get<CandidateListItem[]>(endpoint);
};

export const getPaginatedCandidates = async (
  jobId: number,
  params?: CandidateFilterParams
): Promise<PaginatedCandidatesResponse> => {
  const searchParams = new URLSearchParams();
  searchParams.set('paginate', 'true');
  if (params?.page) searchParams.set('page', params.page.toString());
  if (params?.page_size) searchParams.set('page_size', params.page_size.toString());
  if (params?.q) searchParams.set('q', params.q);
  if (params?.recommendation) searchParams.set('recommendation', params.recommendation);
  if (params?.min_score !== undefined) searchParams.set('min_score', params.min_score.toString());
  if (params?.has_ml_work !== undefined) searchParams.set('has_ml_work', params.has_ml_work.toString());
  if (params?.sort_by) searchParams.set('sort_by', params.sort_by);
  if (params?.order) searchParams.set('order', params.order);

  const queryStr = searchParams.toString();
  const endpoint = `/jobs/${jobId}/candidates${queryStr ? `?${queryStr}` : ''}`;
  return api.get<PaginatedCandidatesResponse>(endpoint);
};

export const getAllCandidates = async (
  params?: CandidateFilterParams & { job_id?: number }
): Promise<CandidateListItem[]> => {
  const searchParams = new URLSearchParams();
  if (params?.job_id !== undefined) searchParams.set('job_id', params.job_id.toString());
  if (params?.q) searchParams.set('q', params.q);
  if (params?.recommendation) searchParams.set('recommendation', params.recommendation);
  if (params?.min_score !== undefined) searchParams.set('min_score', params.min_score.toString());
  if (params?.has_ml_work !== undefined) searchParams.set('has_ml_work', params.has_ml_work.toString());
  if (params?.sort_by) searchParams.set('sort_by', params.sort_by);
  if (params?.order) searchParams.set('order', params.order);

  const queryStr = searchParams.toString();
  const endpoint = `/candidates${queryStr ? `?${queryStr}` : ''}`;
  return api.get<CandidateListItem[]>(endpoint);
};

export const getCandidateDetail = async (candidateId: number): Promise<CandidateDetail> => {
  return api.get<CandidateDetail>(`/candidates/${candidateId}`);
};

export const compareCandidates = async (candidateIds: number[]): Promise<CandidateDetail[]> => {
  const params = new URLSearchParams();
  candidateIds.forEach((id) => params.append('ids', id.toString()));
  return api.get<CandidateDetail[]>(`/candidates/compare?${params.toString()}`);
};

export const reviewCandidate = async (
  candidateId: number,
  payload: ReviewCandidatePayload
): Promise<CandidateDetail> => {
  return api.patch<CandidateDetail>(`/candidates/${candidateId}/review`, payload);
};

export const exportJobCandidatesCsv = async (
  jobId: number,
  params?: CandidateFilterParams
): Promise<Blob> => {
  const searchParams = new URLSearchParams();
  if (params?.q) searchParams.set('q', params.q);
  if (params?.recommendation) searchParams.set('recommendation', params.recommendation);
  if (params?.min_score !== undefined) searchParams.set('min_score', params.min_score.toString());
  if (params?.has_ml_work !== undefined) searchParams.set('has_ml_work', params.has_ml_work.toString());
  if (params?.sort_by) searchParams.set('sort_by', params.sort_by);
  if (params?.order) searchParams.set('order', params.order);

  const queryStr = searchParams.toString();
  const res = await fetch(`/api/jobs/${jobId}/export.csv${queryStr ? `?${queryStr}` : ''}`, {
    credentials: 'include',
  });
  if (!res.ok) throw new Error('Failed to export CSV');
  return res.blob();
};

export const exportJobCandidatesPdf = async (
  jobId: number,
  params?: CandidateFilterParams
): Promise<Blob> => {
  const searchParams = new URLSearchParams();
  if (params?.q) searchParams.set('q', params.q);
  if (params?.recommendation) searchParams.set('recommendation', params.recommendation);
  if (params?.min_score !== undefined) searchParams.set('min_score', params.min_score.toString());
  if (params?.has_ml_work !== undefined) searchParams.set('has_ml_work', params.has_ml_work.toString());
  if (params?.sort_by) searchParams.set('sort_by', params.sort_by);
  if (params?.order) searchParams.set('order', params.order);

  const queryStr = searchParams.toString();
  const res = await fetch(`/api/jobs/${jobId}/export.pdf${queryStr ? `?${queryStr}` : ''}`, {
    credentials: 'include',
  });
  if (!res.ok) throw new Error('Failed to export PDF');
  return res.blob();
};

export const reanalyzeCandidate = async (candidateId: number): Promise<CandidateDetail> => {
  return api.post<CandidateDetail>(`/candidates/${candidateId}/reanalyze`);
};

export const deleteCandidate = async (candidateId: number): Promise<{ message: string }> => {
  return api.delete<{ message: string }>(`/candidates/${candidateId}`);
};

export const getAiHealth = async (probe = false): Promise<AiHealthResponse> => {
  return api.get<AiHealthResponse>(`/health/ai${probe ? '?probe=true' : ''}`);
};
