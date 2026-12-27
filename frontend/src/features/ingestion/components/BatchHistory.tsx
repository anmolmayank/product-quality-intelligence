import { Alert, Button, Card, Drawer, Empty, List, Skeleton, Space, Table, Tag, Typography } from 'antd'
import type { TableColumnsType } from 'antd'
import { useState } from 'react'
import { normalizeApiError } from '../../../services/api/client'
import type {
  BatchStatus,
  FileStatus,
  IndividualFileResult,
} from '../types'
import type { IngestionBatchSummary } from '../../dashboard/types'
import {
  useBatchDetailQuery,
  useBatchHistoryQuery,
  useRetryIngestionFileMutation,
} from '../queries'

const batchStatusColors: Record<BatchStatus, string> = {
  pending: 'default',
  processing: 'processing',
  completed: 'success',
  partially_failed: 'warning',
  failed: 'error',
}

const fileStatusColors: Record<FileStatus, string> = {
  uploaded: 'default',
  validating: 'processing',
  validated: 'success',
  validation_failed: 'error',
  processing: 'processing',
  completed: 'success',
  failed: 'error',
}

function readableStatus(status: string): string {
  return status.replaceAll('_', ' ')
}

function formatTimestamp(value: string | null): string {
  return value ? new Date(value).toLocaleString() : '—'
}

function FileDetails({ file }: { file: IndividualFileResult }) {
  const canRetry =
    file.status === 'failed' ||
    file.status === 'validation_failed' ||
    file.rejected_records > 0
  const retryMutation = useRetryIngestionFileMutation()

  return (
    <Card
      size="small"
      title={
        <Space wrap>
          <span>{file.original_filename}</span>
          <Tag color={fileStatusColors[file.status]}>
            {readableStatus(file.status)}
          </Tag>
        </Space>
      }
    >
      <Space orientation="vertical" size="small" style={{ display: 'flex' }}>
        <Typography.Text type="secondary">
          Source: {file.source_type.replaceAll('_', ' ')} · {file.valid_records}{' '}
          valid · {file.rejected_records} rejected · {file.total_records} total
        </Typography.Text>

        {file.errors.map((error) => (
          <Alert
            key={`${file.source_file_id}-${error}`}
            title={error}
            showIcon
            type="error"
          />
        ))}

        {file.rejected_rows.length > 0 && (
          <List
            bordered
            dataSource={file.rejected_rows}
            header="Rejected rows"
            renderItem={(row) => (
              <List.Item>
                Row {row.row_number}: {row.reason}
              </List.Item>
            )}
            size="small"
          />
        )}

        {retryMutation.isError && (
          <Alert
            description={normalizeApiError(retryMutation.error).message}
            title="Unable to retry this file"
            showIcon
            type="error"
          />
        )}

        {canRetry && (
          <Button
            loading={retryMutation.isPending}
            onClick={() => retryMutation.mutate(file.source_file_id)}
          >
            Retry file
          </Button>
        )}
      </Space>
    </Card>
  )
}

export function BatchHistory() {
  const [offset, setOffset] = useState(0)
  const [selectedBatch, setSelectedBatch] = useState<string | null>(null)
  const limit = 20
  const batchesQuery = useBatchHistoryQuery({ offset, limit })
  const batchQuery = useBatchDetailQuery(selectedBatch)

  const columns: TableColumnsType<IngestionBatchSummary> = [
    {
      title: 'Batch reference',
      dataIndex: 'batch_reference',
      key: 'batch_reference',
      render: (reference: string) => (
        <Button type="link" onClick={() => setSelectedBatch(reference)}>
          {reference}
        </Button>
      ),
    },
    {
      title: 'Status',
      dataIndex: 'status',
      key: 'status',
      render: (status: BatchStatus) => (
        <Tag color={batchStatusColors[status]}>{readableStatus(status)}</Tag>
      ),
    },
    {
      title: 'Created',
      dataIndex: 'created_at',
      key: 'created_at',
      render: (value: string) => formatTimestamp(value),
    },
    {
      title: 'Completed',
      dataIndex: 'completed_at',
      key: 'completed_at',
      render: (value: string | null) => formatTimestamp(value),
    },
    { title: 'Files', dataIndex: 'total_files', key: 'total_files' },
    { title: 'Successful', dataIndex: 'successful_files', key: 'successful_files' },
    { title: 'Failed', dataIndex: 'failed_files', key: 'failed_files' },
    {
      title: 'Details',
      key: 'details',
      render: (_value: unknown, batch: IngestionBatchSummary) => (
        <Button onClick={() => setSelectedBatch(batch.batch_reference)}>
          View
        </Button>
      ),
    },
  ]

  return (
    <section aria-labelledby="ingestion-history-title">
      <Card
        title={
          <Typography.Title
            id="ingestion-history-title"
            level={2}
            style={{ margin: 0 }}
          >
            Recent ingestion batches
          </Typography.Title>
        }
      >
        {batchesQuery.isError && (
          <Alert
            action={
              <Button
                loading={batchesQuery.isFetching}
                onClick={() => {
                  void batchesQuery.refetch()
                }}
              >
                Retry
              </Button>
            }
            description={normalizeApiError(batchesQuery.error).message}
            title="Unable to load batch history"
            showIcon
            type="error"
          />
        )}
        <Table
          columns={columns}
          dataSource={batchesQuery.data?.items ?? []}
          loading={batchesQuery.isPending}
          locale={{
            emptyText: (
              <Empty
                description="Uploaded batches will appear here."
                image={Empty.PRESENTED_IMAGE_SIMPLE}
              />
            ),
          }}
          pagination={{
            current: offset / limit + 1,
            pageSize: limit,
            showSizeChanger: false,
            total: batchesQuery.data?.total ?? 0,
            onChange: (page) => setOffset((page - 1) * limit),
          }}
          rowKey="batch_reference"
          scroll={{ x: 900 }}
        />
      </Card>

      <Drawer
        onClose={() => setSelectedBatch(null)}
        open={selectedBatch !== null}
        title={selectedBatch ? `Batch ${selectedBatch}` : 'Batch details'}
        size="min(92vw, 680px)"
      >
        {batchQuery.isPending && <Skeleton active paragraph={{ rows: 8 }} />}
        {batchQuery.isError && (
          <Alert
            action={
              <Button
                loading={batchQuery.isFetching}
                onClick={() => {
                  void batchQuery.refetch()
                }}
              >
                Retry
              </Button>
            }
            description={normalizeApiError(batchQuery.error).message}
            title="Unable to load batch details"
            showIcon
            type="error"
          />
        )}
        {batchQuery.data && (
          <Space orientation="vertical" size="middle" style={{ display: 'flex' }}>
            <Space wrap>
              <Tag color={batchStatusColors[batchQuery.data.status]}>
                {readableStatus(batchQuery.data.status)}
              </Tag>
              <Typography.Text>
                {batchQuery.data.successful_files} successful ·{' '}
                {batchQuery.data.failed_files} failed of{' '}
                {batchQuery.data.total_files} files
              </Typography.Text>
            </Space>
            {batchQuery.data.files.map((file) => (
              <FileDetails key={file.source_file_id} file={file} />
            ))}
          </Space>
        )}
      </Drawer>
    </section>
  )
}
