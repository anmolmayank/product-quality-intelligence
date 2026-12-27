import { Alert, Button, Empty, Space, Typography } from 'antd'
import { normalizeApiError } from '../../services/api/client'
import { CapaOverview } from './components/CapaOverview'
import { ParetoChart } from './components/ParetoChart'
import { RecentBatches } from './components/RecentBatches'
import { SeverityChart } from './components/SeverityChart'
import { SummaryMetrics } from './components/SummaryMetrics'
import { TrendsChart } from './components/TrendsChart'
import { useAnalyticsSummaryQuery } from './queries'

export function DashboardPage() {
  const { data, error, isError, isFetching, isPending, refetch } =
    useAnalyticsSummaryQuery()

  return (
    <main aria-labelledby="dashboard-title">
      <Space orientation="vertical" size="large" style={{ display: 'flex' }}>
        <header>
          <Typography.Title id="dashboard-title" level={1}>
            Dashboard
          </Typography.Title>
          <Typography.Paragraph type="secondary">
            Product quality overview and key performance indicators.
          </Typography.Paragraph>
        </header>

        <section aria-labelledby="dashboard-summary-title">
          <Typography.Title id="dashboard-summary-title" level={2}>
            Quality summary
          </Typography.Title>

          {isError && (
            <Alert
              action={
                <Button
                  loading={isFetching}
                  onClick={() => {
                    void refetch()
                  }}
                >
                  Retry
                </Button>
              }
              description={normalizeApiError(error).message}
              title="Unable to load dashboard metrics"
              showIcon
              type="error"
            />
          )}

          {isPending && <SummaryMetrics loading />}
          {data && <SummaryMetrics summary={data} />}

          {data?.total_records === 0 && (
            <Empty
              description="No records have been ingested yet."
              image={Empty.PRESENTED_IMAGE_SIMPLE}
            />
          )}
        </section>

        <TrendsChart />
        <SeverityChart />
        <ParetoChart />
        <CapaOverview />
        <RecentBatches />
      </Space>
    </main>
  )
}
