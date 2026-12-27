import { Alert, Button, Card, Empty, Skeleton, Typography } from 'antd'
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  LabelList,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { normalizeApiError } from '../../../services/api/client'
import { pqiTokens } from '../../../theme/tokens'
import type { Severity } from '../types'
import { useAnalyticsSeverityQuery } from '../queries'

const severityCategories: {
  key: Severity
  label: string
  color: string
}[] = [
  { key: 'unknown', label: 'Unknown', color: pqiTokens.colors.textSecondary },
  { key: 'low', label: 'Low', color: pqiTokens.colors.success },
  { key: 'medium', label: 'Medium', color: pqiTokens.colors.primary },
  { key: 'high', label: 'High', color: pqiTokens.colors.warning },
  { key: 'critical', label: 'Critical', color: pqiTokens.colors.error },
  {
    key: 'safety_critical',
    label: 'Safety Critical',
    color: pqiTokens.colors.error,
  },
]

export function SeverityChart() {
  const { data, error, isError, isFetching, isPending, refetch } =
    useAnalyticsSeverityQuery()
  const chartData = data
    ? severityCategories.map((severity) => ({
        label: severity.label,
        count: data.counts[severity.key] ?? 0,
        color: severity.color,
      }))
    : []

  return (
    <Card
      title={
        <Typography.Title
          id="severity-distribution-title"
          level={3}
          style={{ margin: 0 }}
        >
          Severity distribution
        </Typography.Title>
      }
    >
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
          message="Unable to load severity distribution"
          showIcon
          type="error"
        />
      )}

      {isPending && <Skeleton active paragraph={{ rows: 6 }} />}

      {data && data.total_independent_records === 0 && (
        <Empty
          description="No independent records are available for severity distribution."
          image={Empty.PRESENTED_IMAGE_SIMPLE}
        />
      )}

      {chartData.length > 0 && (
        <div
          aria-label="Independent record counts for all six severity categories"
          role="img"
          style={{ height: 300, minWidth: 0, width: '100%' }}
        >
          <ResponsiveContainer height="100%" width="100%">
            <BarChart
              data={chartData}
              layout="vertical"
              margin={{ top: 8, right: 40, bottom: 8, left: 0 }}
            >
              <CartesianGrid
                stroke={pqiTokens.colors.border}
                strokeDasharray="3 3"
                horizontal={false}
              />
              <XAxis
                allowDecimals={false}
                tick={{ fontSize: 11 }}
                type="number"
              />
              <YAxis
                axisLine={false}
                dataKey="label"
                tick={{ fontSize: 12 }}
                tickLine={false}
                type="category"
                width={112}
              />
              <Tooltip />
              <Bar dataKey="count" name="Independent records">
                {chartData.map((entry) => (
                  <Cell key={entry.label} fill={entry.color} />
                ))}
                <LabelList
                  dataKey="count"
                  fill={pqiTokens.colors.text}
                  fontSize={12}
                  position="right"
                />
              </Bar>
            </BarChart>
          </ResponsiveContainer>
        </div>
      )}
    </Card>
  )
}
