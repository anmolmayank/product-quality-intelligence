import { BrowserRouter, Navigate, Route, Routes } from 'react-router-dom'
import { NotFoundPage } from '../components/common/NotFoundPage'
import { PagePlaceholder } from '../components/common/PagePlaceholder'
import { AppShell } from '../components/layout/AppShell'
import { DashboardPlaceholder } from '../features/dashboard/DashboardPlaceholder'

const temporarySections = [
  {
    path: 'ingestion',
    title: 'Ingestion',
    description: 'CSV ingestion workflows will be available here.',
  },
  {
    path: 'records',
    title: 'Records',
    description: 'Product quality records will be available here.',
  },
  {
    path: 'semantic',
    title: 'Semantic Analysis',
    description: 'Semantic analysis tools will be available here.',
  },
  {
    path: 'risks',
    title: 'Risk Assessment',
    description: 'Quality risk assessments will be available here.',
  },
  {
    path: 'root-cause',
    title: 'Root Cause Analysis',
    description: 'Evidence-based root-cause analyses will be available here.',
  },
  {
    path: 'capa',
    title: 'CAPA',
    description: 'Corrective and preventive actions will be available here.',
  },
] as const

export function AppRouter() {
  return (
    <BrowserRouter>
      <Routes>
        <Route path="/" element={<AppShell />}>
          <Route index element={<Navigate to="/dashboard" replace />} />
          <Route path="dashboard" element={<DashboardPlaceholder />} />
          {temporarySections.map(({ path, title, description }) => (
            <Route
              key={path}
              path={path}
              element={
                <PagePlaceholder title={title} description={description} />
              }
            />
          ))}
          <Route path="*" element={<NotFoundPage />} />
        </Route>
      </Routes>
    </BrowserRouter>
  )
}
