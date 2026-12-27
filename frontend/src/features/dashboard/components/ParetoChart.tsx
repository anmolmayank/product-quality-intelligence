import { Alert, Button, Card, Drawer, Empty, Select, Skeleton, Space, Typography } from 'antd'
import {
  Bar,
  CartesianGrid,
  ComposedChart,
  Line,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from 'recharts'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { normalizeApiError } from '../../../services/api/client'
import { pqiTokens } from '../../../theme/tokens'
import type { ParetoItem } from '../types'
import { useAnalyticsParetoQuery } from '../queries'

function truncateDescription(value: string): string {
  return value.length > 18 ? `${value.slice(0, 15)}...` : value
}

export function ParetoChart() {
  const [limit, setLimit] = useState(20)
  const [selectedItem, setSelectedItem] = useState<ParetoItem | null>(null)
  const { data, error, isError, isFetching, isPending, refetch } =
    useAnalyticsParetoQuery({ limit })

  return (
    <>
      <Card
        title={
          <Typography.Title level={3} style={{ margin: 0 }}>
            Pareto analysis
          </Typography.Title>
        }
        extra={
          <Select<number>
            aria-label="Number of Pareto categories"
            onChange={setLimit}
            options={[
              { label: 'Top 5', value: 5 },
              { label: 'Top 10', value: 10 },
              { label: 'Top 20', value: 20 },
            ]}
            value={limit}
            style={{ width: 110 }}
          />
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
            title="Unable to load Pareto analysis"
            showIcon
            type="error"
          />
        )}
        {isPending && <Skeleton active paragraph={{ rows: 8 }} />}
        {data && data.items.length === 0 && (
          <Empty
            description="No independent records are available for Pareto analysis."
            image={Empty.PRESENTED_IMAGE_SIMPLE}
          />
        )}
        {data && data.items.length > 0 && (
          <div
            aria-label="Pareto frequency and cumulative percentage"
            role="img"
            style={{ height: 340, minWidth: 0, width: '100%' }}
          >
            <ResponsiveContainer height="100%" width="100%">
              <ComposedChart
                data={data.items}
                margin={{ top: 8, right: 12, bottom: 40, left: 0 }}
              >
                <CartesianGrid
                  stroke={pqiTokens.colors.border}
                  strokeDasharray="3 3"
                  vertical={false}
                />
                <XAxis
                  dataKey="description"
                  interval={0}
                  tick={{ fontSize: 11 }}
                  tickFormatter={truncateDescription}
                  angle={-30}
                  textAnchor="end"
                />
                <YAxis
                  allowDecimals={false}
                  tick={{ fontSize: 11 }}
                  yAxisId="frequency"
                  width={40}
                />
                <YAxis
                  domain={[0, 100]}
                  orientation="right"
                  tick={{ fontSize: 11 }}
                  tickFormatter={(value: number) => `${value}%`}
                  yAxisId="cumulative"
                  width={48}
                />
                <Tooltip
                  formatter={(value, name) => [
                    name === 'Cumulative percentage' ? `${value}%` : value,
                    name,
                  ]}
                />
                <Bar
                  dataKey="frequency"
                  fill={pqiTokens.colors.primary}
                  name="Independent records"
                  yAxisId="frequency"
                  onClick={(entry) => {
                    if (entry && typeof entry === 'object' && 'payload' in entry) {
                      setSelectedItem(entry.payload as ParetoItem)
                    }
                  }}
                />
                <Line
                  dataKey="cumulative_percent"
                  dot={{ r: 3 }}
                  name="Cumulative percentage"
                  stroke={pqiTokens.colors.warning}
                  strokeWidth={2}
                  type="monotone"
                  yAxisId="cumulative"
                />
              </ComposedChart>
            </ResponsiveContainer>
          </div>
        )}
      </Card>

      <Drawer
        onClose={() => setSelectedItem(null)}
        open={selectedItem !== null}
        title="Pareto category details"
        size="min(92vw, 560px)"
      >
        {selectedItem && (
          <Space orientation="vertical" size="middle" style={{ display: 'flex' }}>
            <Typography.Title level={4}>{selectedItem.description}</Typography.Title>
            <Typography.Text>
              Fingerprint: {selectedItem.fingerprint}
            </Typography.Text>
            <Typography.Text>
              Frequency: {selectedItem.frequency}
            </Typography.Text>
            <Typography.Text>
              Cumulative: {selectedItem.cumulative_percent}%
            </Typography.Text>
            <div>
              <Typography.Text strong>Source record IDs</Typography.Text>
              <Space wrap>
                {selectedItem.source_record_ids.length > 0
                  ? selectedItem.source_record_ids.map((id) => (
                      <Link key={id} to={`/records?record_id=${id}`}>
                        Record {id}
                      </Link>
                    ))
                  : 'No associated independent records.'}
              </Space>
            </div>
            <div>
              <Typography.Text strong>Active cluster IDs</Typography.Text>
              <Space wrap>
                {selectedItem.cluster_ids.length > 0
                  ? selectedItem.cluster_ids.map((id) => (
                      <Link key={id} to={`/semantic?cluster_id=${id}`}>
                        Cluster {id}
                      </Link>
                    ))
                  : 'No active cluster associations.'}
              </Space>
            </div>
          </Space>
        )}
      </Drawer>
    </>
  )
}
