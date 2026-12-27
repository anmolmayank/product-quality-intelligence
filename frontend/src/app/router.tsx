import { lazy, Suspense } from 'react'
import { Spin } from 'antd'
import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { NotFoundPage } from '../components/common/NotFoundPage'
import { AppShell } from '../components/layout/AppShell'

const DashboardPlaceholder = lazy(() =>
  import('../features/dashboard/DashboardPlaceholder').then(
    ({ DashboardPlaceholder: page }) => ({ default: page }),
  ),
)
const IngestionPage = lazy(() =>
  import('../features/ingestion/IngestionPage').then(
    ({ IngestionPage: page }) => ({ default: page }),
  ),
)
const RecordsPage = lazy(() =>
  import('../features/records/RecordsPage').then(
    ({ RecordsPage: page }) => ({ default: page }),
  ),
)
const SemanticPage = lazy(() =>
  import('../features/semantic/SemanticPage').then(
    ({ SemanticPage: page }) => ({ default: page }),
  ),
)
const RisksPage = lazy(() =>
  import('../features/risks/RisksPage').then(
    ({ RisksPage: page }) => ({ default: page }),
  ),
)
const RootCausePage = lazy(() =>
  import('../features/root-cause/RootCausePage').then(
    ({ RootCausePage: page }) => ({ default: page }),
  ),
)
const RootCauseDetailPage = lazy(() =>
  import('../features/root-cause/RootCauseDetailPage').then(
    ({ RootCauseDetailPage: page }) => ({ default: page }),
  ),
)
const CapaPage = lazy(() =>
  import('../features/capa/CapaPage').then(
    ({ CapaPage: page }) => ({ default: page }),
  ),
)
function PageLoading() {
  return (
    <div className="pqi-page-loading" role="status" aria-label="Loading page">
      <Spin />
    </div>
  )
}

export function AppRouter() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<AppShell />}>
          <Route index element={<Navigate to="/ingestion" replace />} />
          <Route
            path="ingestion"
            element={
              <Suspense fallback={<PageLoading />}>
                <IngestionPage />
              </Suspense>
            }
          />
          <Route
            path="records"
            element={
              <Suspense fallback={<PageLoading />}>
                <RecordsPage />
              </Suspense>
            }
          />
          <Route
            path="semantic"
            element={
              <Suspense fallback={<PageLoading />}>
                <SemanticPage />
              </Suspense>
            }
          />
          <Route
            path="risks"
            element={
              <Suspense fallback={<PageLoading />}>
                <RisksPage />
              </Suspense>
            }
          />
          <Route
            path="root-cause"
            element={
              <Suspense fallback={<PageLoading />}>
                <RootCausePage />
              </Suspense>
            }
          />
          <Route
            path="root-cause/analyses/:analysisId"
            element={
              <Suspense fallback={<PageLoading />}>
                <RootCauseDetailPage />
              </Suspense>
            }
          />
          <Route
            path="capa"
            element={
              <Suspense fallback={<PageLoading />}>
                <CapaPage />
              </Suspense>
            }
          />
          <Route
            path="dashboard"
            element={
              <Suspense fallback={<PageLoading />}>
                <DashboardPlaceholder />
              </Suspense>
            }
          />
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
