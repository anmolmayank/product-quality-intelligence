import {
  Alert,
  Button,
  Card,
  Empty,
  Form,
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
import { Link, useNavigate } from 'react-router-dom'
import { normalizeApiError } from '../../services/api/client'
import type {
  RootCauseAnalysis,
  RootCauseRequest,
  RootCauseStatus,
} from './types'
import {
  useAnalyzeRootCauseMutation,
  useRootCauseAnalysesQuery,
} from './queries'

const statuses: RootCauseStatus[] = [
  'running',
  'insufficient_evidence',
  'pending_review',
  'approved',
  'rejected',
  'failed',
]

export function RootCausePage() {
  const [offset, setOffset] = useState(0)
  const [status, setStatus] = useState<RootCauseStatus>()
  const [targetType, setTargetType] = useState<'record' | 'cluster'>('record')
  const [requestForm] = Form.useForm<RootCauseRequest>()
  const navigate = useNavigate()
  const listQuery = useRootCauseAnalysesQuery(status, offset, 50)
  const analyzeMutation = useAnalyzeRootCauseMutation()

  const columns: TableColumnsType<RootCauseAnalysis> = [
    { title: 'ID', dataIndex: 'id', key: 'id' },
    {
      title: 'Problem',
      dataIndex: 'problem_statement',
      key: 'problem',
      ellipsis: true,
    },
    {
      title: 'Target',
      key: 'target',
      render: (_value: unknown, item) =>
        item.cluster_id !== null
          ? `Cluster ${item.cluster_id}`
          : `Record ${item.source_record_id}`,
    },
    {
      title: 'Status',
      dataIndex: 'status',
      key: 'status',
      render: (value: string) => <Tag>{value.replaceAll('_', ' ')}</Tag>,
    },
    {
      title: 'Review',
      dataIndex: 'review_status',
      key: 'review_status',
      render: (value: string) => <Tag color={value === 'approved' ? 'green' : undefined}>{value}</Tag>,
    },
    {
      title: 'Generated',
      dataIndex: 'generated_at',
      key: 'generated_at',
      render: (value: string) => new Date(value).toLocaleString(),
    },
    {
      title: 'Details',
      key: 'details',
      render: (_value: unknown, item) => (
        <Link to={`/root-cause/analyses/${item.id}`}>Open analysis</Link>
      ),
    },
  ]

  const submitAnalysis = (values: RootCauseRequest) => {
    const request: RootCauseRequest = {
      problem_statement: values.problem_statement.trim(),
      ...(values.cluster_id !== undefined
        ? { cluster_id: values.cluster_id }
        : { source_record_id: values.source_record_id }),
    }
    analyzeMutation.mutate(request, {
      onSuccess: (analysis) => {
        requestForm.resetFields()
        navigate(`/root-cause/analyses/${analysis.id}`)
      },
    })
  }

  return (
    <main aria-labelledby="root-cause-title">
      <Space orientation="vertical" size="large" style={{ display: 'flex' }}>
        <header>
          <Typography.Title id="root-cause-title" level={1}>
            Root cause analysis
          </Typography.Title>
          <Typography.Paragraph type="secondary">
            Evidence-backed 5-Why analyses distinguish facts, inferences, and
            hypotheses, and require human review before approval.
          </Typography.Paragraph>
        </header>

        <Card title="Start an analysis">
          <Form
            form={requestForm}
            layout="vertical"
            onFinish={submitAnalysis}
            style={{ maxWidth: 720 }}
          >
            <Form.Item
              label="Problem statement"
              name="problem_statement"
              rules={[
                { required: true, whitespace: true, message: 'Enter the problem statement.' },
                { max: 4000, message: 'Use at most 4,000 characters.' },
              ]}
            >
              <Input.TextArea rows={3} maxLength={4000} />
            </Form.Item>
            <Form.Item label="Analyze by">
              <Space wrap>
                <Select
                  aria-label="Root-cause analysis target type"
                  onChange={(value: 'record' | 'cluster') => {
                    setTargetType(value)
                    requestForm.setFieldsValue({
                      cluster_id: undefined,
                      source_record_id: undefined,
                    })
                  }}
                  options={[
                    { label: 'Source record', value: 'record' },
                    { label: 'Cluster', value: 'cluster' },
                  ]}
                  value={targetType}
                  style={{ width: 170 }}
                />
                <Form.Item
                  name={targetType === 'cluster' ? 'cluster_id' : 'source_record_id'}
                  noStyle
                  rules={[
                    {
                      required: true,
                      message:
                        targetType === 'cluster'
                          ? 'Enter a cluster ID.'
                          : 'Enter a record ID.',
                    },
                  ]}
                >
                  <InputNumber
                    min={1}
                    placeholder={
                      targetType === 'cluster' ? 'Cluster ID' : 'Record ID'
                    }
                  />
                </Form.Item>
                <Button
                  htmlType="submit"
                  loading={analyzeMutation.isPending}
                  type="primary"
                >
                  Analyze with evidence
                </Button>
              </Space>
            </Form.Item>
          </Form>
          {analyzeMutation.isError && (
            <Alert
              description={normalizeApiError(analyzeMutation.error).message}
              title="Analysis could not be completed"
              showIcon
              type="error"
            />
          )}
        </Card>

        <Space wrap>
          <Select
            allowClear
            aria-label="Filter root-cause analyses by status"
            onChange={(value: RootCauseStatus | undefined) => {
              setOffset(0)
              setStatus(value)
            }}
            options={statuses.map((value) => ({
              label: value.replaceAll('_', ' '),
              value,
            }))}
            placeholder="All statuses"
            style={{ width: 220 }}
          />
          <Button onClick={() => void listQuery.refetch()}>Refresh</Button>
        </Space>
        {listQuery.isError && (
          <Alert
            action={<Button onClick={() => void listQuery.refetch()}>Retry</Button>}
            description={normalizeApiError(listQuery.error).message}
            title="Unable to load analyses"
            showIcon
            type="error"
          />
        )}
        {listQuery.isPending ? (
          <Skeleton active paragraph={{ rows: 8 }} />
        ) : (
          <Table
            columns={columns}
            dataSource={listQuery.data?.items ?? []}
            locale={{ emptyText: <Empty description="No analyses found." /> }}
            loading={listQuery.isFetching}
            pagination={{
              current: offset / 50 + 1,
              pageSize: 50,
              showSizeChanger: false,
              total: listQuery.data?.total ?? 0,
              onChange: (page) => setOffset((page - 1) * 50),
            }}
            rowKey="id"
            scroll={{ x: 900 }}
          />
        )}
      </Space>

    </main>
  )
}
