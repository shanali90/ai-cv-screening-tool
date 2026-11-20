import { api } from './client';

export interface User {
  id: number;
  email: string;
  created_at: string;
}

export interface MessageResponse {
  message: string;
}

export interface AppConfig {
  demo_mode: boolean;
  allow_registration: boolean;
}

export async function login(email: string, password: string): Promise<User> {
  return api.post<User>('/auth/login', { email, password });
}

export async function register(email: string, password: string): Promise<User> {
  return api.post<User>('/auth/register', { email, password });
}

export async function logout(): Promise<MessageResponse> {
  return api.post<MessageResponse>('/auth/logout');
}

export async function getMe(): Promise<User> {
  return api.get<User>('/auth/me');
}

export async function getConfig(): Promise<AppConfig> {
  return api.get<AppConfig>('/config');
}
