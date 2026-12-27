import axios from 'axios'

export interface ApiError {
  message: string
  status: number | null
  code: string | null
}

const expectedApiBaseUrl = 'http://127.0.0.1:8000/api/v1'

export const apiClient = axios.create({
  baseURL: import.meta.env.VITE_API_BASE_URL || expectedApiBaseUrl,
  timeout: 15_000,
})

export function normalizeApiError(error: unknown): ApiError {
  if (axios.isAxiosError<unknown>(error)) {
    const responseData = error.response?.data
    const detail =
      typeof responseData === 'object' &&
      responseData !== null &&
      'detail' in responseData
        ? responseData.detail
        : undefined
    const message =
      typeof detail === 'string'
        ? detail
        : typeof responseData === 'string'
          ? responseData
          : error.message || 'The API request failed.'

    return {
      message,
      status: error.response?.status ?? null,
      code: error.code ?? null,
    }
  }

  return {
    message:
      error instanceof Error ? error.message : 'An unexpected error occurred.',
    status: null,
    code: null,
  }
}
