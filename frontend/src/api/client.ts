export interface ApiErrorDetail {
  code: string;
  message: string;
}

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string
  ) {
    super(message);
    this.name = 'ApiError';
  }
}

class ApiClient {
  private baseUrl = '/api';

  async request<T>(endpoint: string, options?: RequestInit): Promise<T> {
    const res = await fetch(`${this.baseUrl}${endpoint}`, {
      credentials: 'include',
      headers: {
        'Content-Type': 'application/json',
        ...options?.headers,
      },
      ...options,
    });

    if (!res.ok) {
      let code = 'UNKNOWN_ERROR';
      let message = res.statusText || 'An unexpected error occurred';

      try {
        const errorJson = await res.json();
        if (errorJson.error) {
          code = errorJson.error.code || code;
          message = errorJson.error.message || message;
        }
      } catch {
        // Response was not JSON
      }

      throw new ApiError(res.status, code, message);
    }

    if (res.status === 204) {
      return undefined as T;
    }

    return res.json();
  }

  get<T>(endpoint: string, options?: RequestInit): Promise<T> {
    return this.request<T>(endpoint, { method: 'GET', ...options });
  }

  post<T>(endpoint: string, body?: unknown, options?: RequestInit): Promise<T> {
    return this.request<T>(endpoint, {
      method: 'POST',
      body: body !== undefined ? JSON.stringify(body) : undefined,
      ...options,
    });
  }

  put<T>(endpoint: string, body?: unknown, options?: RequestInit): Promise<T> {
    return this.request<T>(endpoint, {
      method: 'PUT',
      body: body !== undefined ? JSON.stringify(body) : undefined,
      ...options,
    });
  }

  patch<T>(endpoint: string, body?: unknown, options?: RequestInit): Promise<T> {
    return this.request<T>(endpoint, {
      method: 'PATCH',
      body: body !== undefined ? JSON.stringify(body) : undefined,
      ...options,
    });
  }

  delete<T>(endpoint: string, options?: RequestInit): Promise<T> {
    return this.request<T>(endpoint, { method: 'DELETE', ...options });
  }

  async postForm<T>(endpoint: string, formData: FormData, options?: RequestInit): Promise<T> {
    const res = await fetch(`${this.baseUrl}${endpoint}`, {
      method: 'POST',
      credentials: 'include',
      body: formData,
      ...options,
      headers: {
        ...options?.headers,
        // Do NOT set Content-Type header so browser sets multipart boundary
      },
    });

    if (!res.ok) {
      let code = 'UNKNOWN_ERROR';
      let message = res.statusText || 'An unexpected error occurred';

      try {
        const errorJson = await res.json();
        if (errorJson.error) {
          code = errorJson.error.code || code;
          message = errorJson.error.message || message;
        }
      } catch {
        // Response was not JSON
      }

      throw new ApiError(res.status, code, message);
    }

    if (res.status === 204) {
      return undefined as T;
    }

    return res.json();
  }
}

export const api = new ApiClient();
