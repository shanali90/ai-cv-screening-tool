import { api } from './client';

export interface Job {
  id: number;
  user_id: number;
  title: string;
  description: string;
  required_skills: string[];
  required_experience_years: number;
  version: number;
  created_at: string;
  candidate_count: number;
  shortlist_count?: number;
  maybe_count?: number;
  reject_count?: number;
}

export interface JobCreate {
  title: string;
  description: string;
  required_skills: string[];
  required_experience_years: number;
}

export interface JobUpdate {
  title?: string;
  description?: string;
  required_skills?: string[];
  required_experience_years?: number;
}

export async function getJobs(): Promise<Job[]> {
  return api.get<Job[]>('/jobs');
}

export async function getJob(id: number): Promise<Job> {
  return api.get<Job>(`/jobs/${id}`);
}

export async function createJob(data: JobCreate): Promise<Job> {
  return api.post<Job>('/jobs', data);
}

export async function updateJob(id: number, data: JobUpdate): Promise<Job> {
  return api.put<Job>(`/jobs/${id}`, data);
}

export async function deleteJob(id: number): Promise<void> {
  return api.delete<void>(`/jobs/${id}`);
}
