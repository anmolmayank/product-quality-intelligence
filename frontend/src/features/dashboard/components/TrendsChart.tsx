import { Alert, Button, Card, Empty, Select, Skeleton, Typography } from 'antd'
import { useState } from 'react'
import {
  CartesianGrid,
  Legend,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { normalizeApiError } from '../../../services/api/client'
import { pqiTokens } from '../../../theme/tokens'
import type { SourceType, TrendResponse } from '../types'
import { useAnalyticsTrendsQuery } from '../queries'

interface TrendChartPoint {
  date: string
  defect_report: number
  warranty_claim: number
  support_ticket: number
}

const sourceSeries = [
  {
    key: 'defect_report',
    name: 'Defect reports',
    color: pqiTokens.colors.primary,
    strokeDasharray: undefined,
  },
  {
    key: 'warranty_claim',
    name: 'Warranty claims',
    color: pqiTokens.colors.warning,
    strokeDasharray: '6 3',
  },
  {
    key: 'support_ticket',
    name: 'Support tickets',
    color: pqiTokens.colors.error,
    strokeDasharray: '2 2',
  },
] as const satisfies ReadonlyArray<{
  key: SourceType
  name: string
  color: string
  strokeDasharray: string | undefined
}>

function alignTrendData(groups: TrendResponse[]): TrendChartPoint[] {
  const pointsByDate = new Map<string, TrendChartPoint>()

  for (const group of groups) {
    const series = sourceSeries.find(({ key }) => key === group.source_type)
    if (!series) {
      continue
    }

    for (const point of group.points) {
      let alignedPoint = pointsByDate.get(point.date)
      if (!alignedPoint) {
        alignedPoint = {
          date: point.date,
          defect_report: 0,
          warranty_claim: 0,
          support_ticket: 0,
        }
        pointsByDate.set(point.date, alignedPoint)
      }
      alignedPoint[series.key] = point.count
    }
  }

  return [...pointsByDate.values()].sort((left, right) =>
    left.date.localeCompare(right.date),
  )
}

function formatDate(value: string): string {
  return new Date(`${value}T00:00:00`).toLocaleDateString(undefined, {
    month: 'short',
    day: 'numeric',
  })
}

export function TrendsChart() {
  const [days, setDays] = useState(30)
  const { data, error, isError, isFetching, isPending, refetch } =
    useAnalyticsTrendsQuery({ days })
  const chartData = data ? alignTrendData(data) : []

  return (
    <Card>
      <div
        style={{
          alignItems: 'flex-start',
          display: 'flex',
          flexWrap: 'wrap',
          gap: pqiTokens.spacing.md,
          justifyContent: 'space-between',
          marginBottom: pqiTokens.spacing.lg,
        }}
      >
        <div style={{ minWidth: 0 }}>
          <Typography.Title
            id="quality-trends-title"
            level={3}
            style={{ margin: 0 }}
          >
            Quality trends
          </Typography.Title>
          <Typography.Text type="secondary">
            Independent records by source type over time.
          </Typography.Text>
        </div>
        <Select<number>
          aria-label="Trend date range in days"
          onChange={setDays}
          options={[
            { label: '7 days', value: 7 },
            { label: '30 days', value: 30 },
            { label: '90 days', value: 90 },
          ]}
          value={days}
          style={{ flex: '0 0 120px' }}
        />
      </div>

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
          message="Unable to load quality trends"
          showIcon
          type="error"
        />
      )}

      {isPending && <Skeleton active paragraph={{ rows: 8 }} />}

      {data && chartData.length === 0 && (
        <Empty
          description={`No quality trend data for the last ${days} days.`}
          image={Empty.PRESENTED_IMAGE_SIMPLE}
        />
      )}

      {chartData.length > 0 && (
        <div
          aria-label="Daily independent records by source type"
          role="img"
          style={{ height: 300, minWidth: 0, width: '100%' }}
        >
          <ResponsiveContainer height="100%" width="100%">
            <LineChart
              data={chartData}
              margin={{ top: 8, right: 8, bottom: 0, left: -20 }}
            >
              <CartesianGrid
                stroke={pqiTokens.colors.border}
                strokeDasharray="3 3"
                vertical={false}
              />
              <XAxis
                dataKey="date"
                minTickGap={16}
                tick={{ fontSize: 11 }}
                tickFormatter={formatDate}
                tickMargin={8}
              />
              <YAxis
                allowDecimals={false}
                tick={{ fontSize: 11 }}
                width={44}
              />
              <Tooltip labelFormatter={(value) => formatDate(String(value))} />
              <Legend
                wrapperStyle={{ fontSize: 12, maxWidth: '100%' }}
              />
              {sourceSeries.map((series) => (
                <Line
                  key={series.key}
                  activeDot={{ r: 4 }}
                  dataKey={series.key}
                  dot={false}
                  name={series.name}
                  stroke={series.color}
                  strokeDasharray={series.strokeDasharray}
                  strokeWidth={2}
                  type="monotone"
                />
              ))}
            </LineChart>
          </ResponsiveContainer>
        </div>
      )}
    </Card>
  )
}
