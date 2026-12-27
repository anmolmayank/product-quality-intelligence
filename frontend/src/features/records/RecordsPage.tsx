import {
  Alert,
  Button,
  Checkbox,
  Descriptions,
  Drawer,
  Empty,
  Input,
  InputNumber,
  Select,
  Skeleton,
  Space,
  Table,
  Tag,
  Typography,
} from 'antd'
import type { TableColumnsType } from 'antd'
import { useState } from 'react'
import { useSearchParams } from 'react-router-dom'
import { normalizeApiError } from '../../services/api/client'
import type { SourceType } from '../dashboard/types'
import type { SourceRecordParams, SourceRecordResponse } from './types'
import { useSourceRecordQuery, useSourceRecordsQuery } from './queries'

const sourceTypeOptions: { label: string; value: SourceType }[] = [
  { label: 'Defect report', value: 'defect_report' },
  { label: 'Warranty claim', value: 'warranty_claim' },
  { label: 'Support ticket', value: 'support_ticket' },
]

function RecordDetails({ record }: { record: SourceRecordResponse }) {
  return (
    <Descriptions bordered column={1} size="small">
      <Descriptions.Item label="Record ID">{record.id}</Descriptions.Item>
      <Descriptions.Item label="Source file">
        {record.original_filename} (file {record.source_file_id}, row{' '}
        {record.row_number})
      </Descriptions.Item>
      <Descriptions.Item label="External ID">
        {record.external_record_id ?? '—'}
      </Descriptions.Item>
      <Descriptions.Item label="Source type">{record.record_type}</Descriptions.Item>
      <Descriptions.Item label="Severity">{record.severity}</Descriptions.Item>
      <Descriptions.Item label="Customer impact">
        {record.customer_impact}
      </Descriptions.Item>
      <Descriptions.Item label="Business impact">
        {record.business_impact}
      </Descriptions.Item>
      <Descriptions.Item label="Original description">
        {record.original_description}
      </Descriptions.Item>
      <Descriptions.Item label="Normalized description">
        {record.normalized_description ?? '—'}
      </Descriptions.Item>
      <Descriptions.Item label="Duplicate">
        {record.is_duplicate
          ? `Yes — duplicate of record ${record.duplicate_of_id}`
          : 'No — independent record'}
      </Descriptions.Item>
      <Descriptions.Item label="Content fingerprint">
        <Typography.Text copyable>{record.content_fingerprint}</Typography.Text>
      </Descriptions.Item>
      <Descriptions.Item label="Created">
        {new Date(record.created_at).toLocaleString()}
      </Descriptions.Item>
      <Descriptions.Item label="Original source data">
        <pre style={{ margin: 0, overflowWrap: 'anywhere', whiteSpace: 'pre-wrap' }}>
          {JSON.stringify(record.source_data, null, 2)}
        </pre>
      </Descriptions.Item>
    </Descriptions>
  )
}

export function RecordsPage() {
  const [offset, setOffset] = useState(0)
  const [search, setSearch] = useState('')
  const [sourceType, setSourceType] = useState<SourceType>()
  const [includeDuplicates, setIncludeDuplicates] = useState(false)
  const [searchParams, setSearchParams] = useSearchParams()
  const initialClusterId = Number(searchParams.get('cluster_id'))
  const [clusterId, setClusterId] = useState<number | undefined>(
    Number.isSafeInteger(initialClusterId) && initialClusterId > 0
      ? initialClusterId
      : undefined,
  )
  const [contentFingerprint, setContentFingerprint] = useState(
    searchParams.get('content_fingerprint') ?? '',
  )
  const recordIdParam = Number(searchParams.get('record_id'))
  const selectedRecordId =
    Number.isSafeInteger(recordIdParam) && recordIdParam > 0
      ? recordIdParam
      : null
  const limit = 50
  const params: SourceRecordParams = {
    ...(sourceType ? { source_type: sourceType } : {}),
    ...(search ? { search } : {}),
    ...(contentFingerprint ? { content_fingerprint: contentFingerprint } : {}),
    ...(clusterId ? { cluster_id: clusterId } : {}),
    include_duplicates: includeDuplicates,
    offset,
    limit,
  }
  const recordsQuery = useSourceRecordsQuery(params)
  const detailQuery = useSourceRecordQuery(selectedRecordId)

  const columns: TableColumnsType<SourceRecordResponse> = [
    {
      title: 'Record',
      dataIndex: 'id',
      key: 'id',
      render: (id: number, record) => (
        <Button
          type="link"
          onClick={() =>
            setSearchParams((current) => {
              current.set('record_id', String(id))
              return current
            })
          }
        >
          {record.external_record_id || `Record ${id}`}
        </Button>
      ),
    },
    {
      title: 'Description',
      dataIndex: 'original_description',
      key: 'description',
      ellipsis: true,
    },
    {
      title: 'Source',
      dataIndex: 'record_type',
      key: 'record_type',
      render: (value: string) => value.replaceAll('_', ' '),
    },
    {
      title: 'Severity',
      dataIndex: 'severity',
      key: 'severity',
    },
    {
      title: 'Record type',
      dataIndex: 'is_duplicate',
      key: 'is_duplicate',
      render: (duplicate: boolean) => (
        <Tag color={duplicate ? 'warning' : 'success'}>
          {duplicate ? 'Duplicate' : 'Independent'}
        </Tag>
      ),
    },
    {
      title: 'File',
      dataIndex: 'original_filename',
      key: 'original_filename',
      ellipsis: true,
    },
  ]

  return (
    <main aria-labelledby="records-title">
      <Space orientation="vertical" size="large" style={{ display: 'flex' }}>
        <header>
          <Typography.Title id="records-title" level={1}>
            Source records
          </Typography.Title>
          <Typography.Paragraph type="secondary">
            Browse source submissions, inspect retained data, and distinguish
            independent occurrences from duplicate submissions.
          </Typography.Paragraph>
        </header>

        <Space wrap>
          <Input.Search
            allowClear
            aria-label="Search record descriptions"
            onSearch={(value) => {
              setOffset(0)
              setSearch(value.trim())
            }}
            placeholder="Search descriptions"
            style={{ width: 280, maxWidth: '100%' }}
          />
          <Select
            allowClear
            aria-label="Filter by source type"
            onChange={(value: SourceType | undefined) => {
              setOffset(0)
              setSourceType(value)
            }}
            options={sourceTypeOptions}
            placeholder="All source types"
            style={{ width: 190 }}
          />
          <Input
            aria-label="Filter by content fingerprint"
            onChange={(event) => {
              setOffset(0)
              setContentFingerprint(event.target.value.trim())
            }}
            placeholder="Content fingerprint"
            value={contentFingerprint}
            style={{ width: 230, maxWidth: '100%' }}
          />
          <InputNumber
            aria-label="Filter by cluster ID"
            min={1}
            onChange={(value) => {
              setOffset(0)
              setClusterId(value ?? undefined)
            }}
            placeholder="Cluster ID"
            value={clusterId}
          />
          <Checkbox
            checked={includeDuplicates}
            onChange={(event) => {
              setOffset(0)
              setIncludeDuplicates(event.target.checked)
            }}
          >
            Include duplicate submissions
          </Checkbox>
        </Space>

        {recordsQuery.isError && (
          <Alert
            action={
              <Button
                loading={recordsQuery.isFetching}
                onClick={() => {
                  void recordsQuery.refetch()
                }}
              >
                Retry
              </Button>
            }
            description={normalizeApiError(recordsQuery.error).message}
            title="Unable to load source records"
            showIcon
            type="error"
          />
        )}

        {recordsQuery.isPending ? (
          <Skeleton active paragraph={{ rows: 8 }} />
        ) : (
          <Table
            columns={columns}
            dataSource={recordsQuery.data?.items ?? []}
            locale={{
              emptyText: (
                <Empty
                  description="No records match the selected filters."
                  image={Empty.PRESENTED_IMAGE_SIMPLE}
                />
              ),
            }}
            loading={recordsQuery.isFetching}
            pagination={{
              current: offset / limit + 1,
              pageSize: limit,
              showSizeChanger: false,
              total: recordsQuery.data?.total ?? 0,
              onChange: (page) => setOffset((page - 1) * limit),
            }}
            rowKey="id"
            scroll={{ x: 900 }}
          />
        )}
      </Space>

      <Drawer
        onClose={() =>
          setSearchParams((current) => {
            current.delete('record_id')
            return current
          })
        }
        open={selectedRecordId !== null}
        title={
          selectedRecordId === null
            ? 'Record details'
            : `Record ${selectedRecordId}`
        }
        size="min(94vw, 760px)"
      >
        {detailQuery.isPending && <Skeleton active paragraph={{ rows: 10 }} />}
        {detailQuery.isError && (
          <Alert
            action={
              <Button
                loading={detailQuery.isFetching}
                onClick={() => {
                  void detailQuery.refetch()
                }}
              >
                Retry
              </Button>
            }
            description={normalizeApiError(detailQuery.error).message}
            title="Unable to load record details"
            showIcon
            type="error"
          />
        )}
        {detailQuery.data && <RecordDetails record={detailQuery.data} />}
      </Drawer>
    </main>
  )
}
