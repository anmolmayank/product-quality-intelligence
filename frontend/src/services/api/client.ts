import axios from 'axios'

export interface ApiError {
  message: string
  status: number | null
  code: string | null
}

const localApiBaseUrl = 'http://127.0.0.1:8000/api/v1'

export const apiClient = axios.create({
  baseURL:
    import.meta.env.VITE_API_BASE_URL ||
    (import.meta.env.DEV ? localApiBaseUrl : undefined),
  timeout: 15_000,
})

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null
}

function validationMessage(detail: unknown): string | undefined {
  if (typeof detail === 'string') {
    return detail
  }
  if (!Array.isArray(detail)) {
    return undefined
  }

  const messages: string[] = []
  for (const item of detail) {
    if (typeof item === 'string') {
      messages.push(item)
      continue
    }
    if (!isRecord(item) || typeof item.msg !== 'string') {
      continue
    }

    const location = Array.isArray(item.loc)
      ? item.loc
          .filter(
            (part): part is string | number =>
              typeof part === 'string' || typeof part === 'number',
          )
          .join('.')
      : ''
    messages.push(location ? `${location}: ${item.msg}` : item.msg)
  }

  return messages.length > 0
    ? messages.join('; ')
    : 'The API rejected the request input.'
}

export function normalizeApiError(error: unknown): ApiError {
  if (axios.isAxiosError<unknown>(error)) {
    const responseData = error.response?.data
    const responseDetail =
      isRecord(responseData) && 'detail' in responseData
        ? validationMessage(responseData.detail)
        : validationMessage(responseData)
    const fallbackMessage =
      !error.response && error.request
        ? 'Unable to reach the PQI API.'
        : error.message ||
          (error.response
            ? `The API request failed with status ${error.response.status}.`
            : 'The API request failed.')

    return {
      message: responseDetail ?? fallbackMessage,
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
