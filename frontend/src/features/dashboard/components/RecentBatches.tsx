import { Alert, Button, Card, Empty, List, Skeleton, Space, Tag, Typography } from 'antd'
import { Link } from 'react-router-dom'
import { normalizeApiError } from '../../../services/api/client'
import type { BatchStatus } from '../types'
import { useIngestionBatchesQuery } from '../queries'

const batchStatusColors: Record<BatchStatus, string> = {
  pending: 'default',
  processing: 'processing',
  completed: 'success',
  partially_failed: 'warning',
  failed: 'error',
}

export function RecentBatches() {
  const { data, error, isError, isFetching, isPending, refetch } =
    useIngestionBatchesQuery({ offset: 0, limit: 5 })

  return (
    <Card
      title={
        <Typography.Title level={3} style={{ margin: 0 }}>
          Recent ingestion
        </Typography.Title>
      }
      extra={<Link to="/ingestion">Open ingestion</Link>}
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
          title="Unable to load recent batches"
          showIcon
          type="error"
        />
      )}
      {isPending && <Skeleton active paragraph={{ rows: 5 }} />}
      {data && data.items.length === 0 && (
        <Empty
          description="No ingestion batches yet."
          image={Empty.PRESENTED_IMAGE_SIMPLE}
        />
      )}
      {data && data.items.length > 0 && (
        <List
          dataSource={data.items}
          renderItem={(batch) => (
            <List.Item>
              <Space orientation="vertical" size={4}>
                <Typography.Text strong>{batch.batch_reference}</Typography.Text>
                <Typography.Text type="secondary">
                  {new Date(batch.created_at).toLocaleString()} ·{' '}
                  {batch.total_files} files · {batch.successful_files} successful ·{' '}
                  {batch.failed_files} failed
                </Typography.Text>
              </Space>
              <Tag color={batchStatusColors[batch.status]}>
                {batch.status.replaceAll('_', ' ')}
              </Tag>
            </List.Item>
          )}
        />
      )}
    </Card>
  )
}
