import {
  Alert,
  Button,
  Card,
  Descriptions,
  Drawer,
  Empty,
  Form,
  Input,
  Select,
  Skeleton,
  Space,
  Table,
  Tag,
  Typography,
} from 'antd'
import type { TableColumnsType } from 'antd'
import { useState } from 'react'
import { normalizeApiError } from '../../services/api/client'
import { useRootCauseAnalysesQuery } from '../root-cause/queries'
import type {
  CapaAction,
  CapaActionCreate,
  CapaActionDetail,
  CapaStatus,
} from './types'
import {
  useCapaActionQuery,
  useCapaActionsQuery,
  useCreateCapaActionMutation,
  useUpdateCapaActionMutation,
} from './queries'

const statuses: CapaStatus[] = [
  'planned',
  'open',
  'in_progress',
  'implemented',
  'verified',
  'ineffective',
  'cancelled',
]

const allowedTransitions: Record<CapaStatus, CapaStatus[]> = {
  planned: ['open', 'cancelled'],
  open: ['in_progress', 'cancelled'],
  in_progress: ['implemented', 'cancelled'],
  implemented: ['verified', 'ineffective'],
  verified: [],
  ineffective: ['in_progress', 'cancelled'],
  cancelled: [],
}

function ActionDetails({ action }: { action: CapaActionDetail }) {
  return (
    <Space orientation="vertical" size="large" style={{ display: 'flex' }}>
      <Descriptions bordered column={1} size="small">
        <Descriptions.Item label="Type">{action.action_type}</Descriptions.Item>
        <Descriptions.Item label="Status">
          <Tag>{action.status.replaceAll('_', ' ')}</Tag>
        </Descriptions.Item>
        <Descriptions.Item label="Owner">{action.owner}</Descriptions.Item>
        <Descriptions.Item label="Priority">{action.priority}</Descriptions.Item>
        <Descriptions.Item label="Due date">{action.due_date}</Descriptions.Item>
        <Descriptions.Item label="Description">{action.description}</Descriptions.Item>
        <Descriptions.Item label="Success criteria">
          {action.success_criteria}
        </Descriptions.Item>
        <Descriptions.Item label="Verification evidence">
          {action.verification_evidence ?? 'Not provided'}
        </Descriptions.Item>
      </Descriptions>
      <Card size="small" title="Action history">
        {action.history.length === 0 ? (
          <Empty description="No status history." />
        ) : (
          <Space orientation="vertical" style={{ display: 'flex' }}>
            {action.history.map((entry) => (
              <Card
                key={entry.id}
                size="small"
                title={`${entry.previous_status ?? 'Created'} → ${entry.new_status}`}
              >
                <Typography.Text>
                  {entry.changed_by} · {new Date(entry.created_at).toLocaleString()}
                </Typography.Text>
                {entry.note && <Typography.Paragraph>{entry.note}</Typography.Paragraph>}
                {entry.verification_evidence && (
                  <Typography.Paragraph>
                    Verification: {entry.verification_evidence}
                  </Typography.Paragraph>
                )}
              </Card>
            ))}
          </Space>
        )}
      </Card>
    </Space>
  )
}

export function CapaPage() {
  const [offset, setOffset] = useState(0)
  const [status, setStatus] = useState<CapaStatus>()
  const [actionId, setActionId] = useState<number | null>(null)
  const [createForm] = Form.useForm<CapaActionCreate & { analysis_id: number }>()
  const [updateForm] = Form.useForm<{
    changed_by: string
    note?: string
    verification_evidence?: string
  }>()
  const listQuery = useCapaActionsQuery(status, offset, 50)
  const detailQuery = useCapaActionQuery(actionId)
  const approvedAnalysesQuery = useRootCauseAnalysesQuery('approved', 0, 200)
  const createMutation = useCreateCapaActionMutation()
  const updateMutation = useUpdateCapaActionMutation()
  const action = detailQuery.data

  const columns: TableColumnsType<CapaAction> = [
    { title: 'ID', dataIndex: 'id', key: 'id' },
    { title: 'Title', dataIndex: 'title', key: 'title', ellipsis: true },
    { title: 'Type', dataIndex: 'action_type', key: 'action_type' },
    { title: 'Owner', dataIndex: 'owner', key: 'owner' },
    {
      title: 'Priority',
      dataIndex: 'priority',
      key: 'priority',
      render: (value: string) => <Tag color={value}>{value}</Tag>,
    },
    {
      title: 'Due date',
      dataIndex: 'due_date',
      key: 'due_date',
      render: (value: string) => new Date(`${value}T00:00:00`).toLocaleDateString(),
    },
    {
      title: 'Status',
      dataIndex: 'status',
      key: 'status',
      render: (value: string) => <Tag>{value.replaceAll('_', ' ')}</Tag>,
    },
    {
      title: 'Details',
      key: 'details',
      render: (_value: unknown, item) => (
        <Button onClick={() => setActionId(item.id)}>Open</Button>
      ),
    },
  ]

  const createAction = (values: CapaActionCreate & { analysis_id: number }) => {
    const { analysis_id, ...payload } = values
    createMutation.mutate(
      { analysisId: analysis_id, payload },
      { onSuccess: () => createForm.resetFields() },
    )
  }

  const updateStatus = (nextStatus: CapaStatus) => {
    if (!action) return
    void updateForm.validateFields().then((values) => {
      updateMutation.mutate(
        {
          id: action.id,
          payload: {
            status: nextStatus,
            changed_by: values.changed_by.trim(),
            ...(values.note?.trim() ? { note: values.note.trim() } : {}),
            ...(values.verification_evidence?.trim()
              ? { verification_evidence: values.verification_evidence.trim() }
              : {}),
          },
        },
        {
          onSuccess: (updated) => {
            setActionId(updated.id)
            updateForm.resetFields()
          },
        },
      )
    })
  }

  return (
    <main aria-labelledby="capa-title">
      <Space orientation="vertical" size="large" style={{ display: 'flex' }}>
        <header>
          <Typography.Title id="capa-title" level={1}>
            Corrective and preventive actions
          </Typography.Title>
          <Typography.Paragraph type="secondary">
            Track ownership, due dates, lifecycle history, and evidence required
            to verify effectiveness.
          </Typography.Paragraph>
        </header>

        <Card title="Create action from an approved analysis">
          <Form
            form={createForm}
            layout="vertical"
            onFinish={createAction}
            style={{ maxWidth: 760 }}
          >
            <Form.Item
              label="Approved root-cause analysis"
              name="analysis_id"
              rules={[{ required: true }]}
            >
              <Select
                loading={approvedAnalysesQuery.isPending}
                options={(approvedAnalysesQuery.data?.items ?? [])
                  .filter((analysis) => analysis.review_status === 'approved')
                  .map((analysis) => ({
                    label: `Analysis ${analysis.id}: ${analysis.problem_statement}`,
                    value: analysis.id,
                  }))}
                placeholder="Select approved analysis"
                showSearch
                optionFilterProp="label"
              />
            </Form.Item>
            {approvedAnalysesQuery.isError && (
              <Alert
                description={normalizeApiError(approvedAnalysesQuery.error).message}
                title="Unable to load approved analyses"
                showIcon
                type="error"
              />
            )}
            <Form.Item label="Action type" name="action_type" rules={[{ required: true }]}>
              <Select
                options={[
                  { label: 'Corrective', value: 'corrective' },
                  { label: 'Preventive', value: 'preventive' },
                ]}
              />
            </Form.Item>
            <Form.Item label="Title" name="title" rules={[{ required: true, whitespace: true }]}>
              <Input maxLength={255} />
            </Form.Item>
            <Form.Item label="Description" name="description" rules={[{ required: true, whitespace: true }]}>
              <Input.TextArea rows={3} />
            </Form.Item>
            <Space wrap align="start">
              <Form.Item label="Owner" name="owner" rules={[{ required: true, whitespace: true }]}>
                <Input maxLength={255} />
              </Form.Item>
              <Form.Item label="Priority" name="priority" rules={[{ required: true }]}>
                <Select
                  options={['low', 'medium', 'high', 'critical'].map((value) => ({
                    label: value,
                    value,
                  }))}
                  style={{ width: 140 }}
                />
              </Form.Item>
              <Form.Item label="Due date" name="due_date" rules={[{ required: true }]}>
                <Input type="date" />
              </Form.Item>
            </Space>
            <Form.Item
              label="Measurable success criteria"
              name="success_criteria"
              rules={[{ required: true, whitespace: true }]}
            >
              <Input.TextArea rows={2} />
            </Form.Item>
            <Button htmlType="submit" loading={createMutation.isPending} type="primary">
              Create planned action
            </Button>
          </Form>
          {createMutation.isError && (
            <Alert
              description={normalizeApiError(createMutation.error).message}
              title="Could not create CAPA action"
              showIcon
              style={{ marginTop: 16 }}
              type="error"
            />
          )}
        </Card>

        <Space wrap>
          <Select
            allowClear
            aria-label="Filter CAPA by status"
            onChange={(value: CapaStatus | undefined) => {
              setOffset(0)
              setStatus(value)
            }}
            options={statuses.map((value) => ({
              label: value.replaceAll('_', ' '),
              value,
            }))}
            placeholder="All action statuses"
            style={{ width: 210 }}
          />
          <Button onClick={() => void listQuery.refetch()}>Refresh</Button>
        </Space>
        {listQuery.isError && (
          <Alert
            action={<Button onClick={() => void listQuery.refetch()}>Retry</Button>}
            description={normalizeApiError(listQuery.error).message}
            title="Unable to load CAPA actions"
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
            locale={{ emptyText: <Empty description="No CAPA actions found." /> }}
            loading={listQuery.isFetching}
            pagination={{
              current: offset / 50 + 1,
              pageSize: 50,
              showSizeChanger: false,
              total: listQuery.data?.total ?? 0,
              onChange: (page) => setOffset((page - 1) * 50),
            }}
            rowKey="id"
            scroll={{ x: 1000 }}
          />
        )}
      </Space>

      <Drawer
        onClose={() => setActionId(null)}
        open={actionId !== null}
        title={action ? `CAPA action ${action.id}` : 'CAPA action details'}
        size="min(94vw, 780px)"
      >
        {detailQuery.isPending && <Skeleton active paragraph={{ rows: 10 }} />}
        {detailQuery.isError && (
          <Alert
            description={normalizeApiError(detailQuery.error).message}
            title="Unable to load action details"
            showIcon
            type="error"
          />
        )}
        {action && (
          <Space orientation="vertical" size="large" style={{ display: 'flex' }}>
            <ActionDetails action={action} />
            {allowedTransitions[action.status].length > 0 && (
              <Card title="Update lifecycle status">
                <Form form={updateForm} layout="vertical">
                  <Form.Item
                    label="Changed by"
                    name="changed_by"
                    rules={[{ required: true, whitespace: true }]}
                  >
                    <Input maxLength={255} />
                  </Form.Item>
                  <Form.Item label="Note" name="note">
                    <Input.TextArea rows={2} />
                  </Form.Item>
                  {allowedTransitions[action.status].includes('verified') && (
                    <Form.Item
                      label="Verification evidence (required for verified status)"
                      name="verification_evidence"
                      rules={[
                        {
                          required: true,
                          whitespace: true,
                          message: 'Provide verification evidence before verifying.',
                        },
                      ]}
                    >
                      <Input.TextArea rows={3} />
                    </Form.Item>
                  )}
                  <Space wrap>
                    {allowedTransitions[action.status].map((nextStatus) => (
                      <Button
                        danger={nextStatus === 'cancelled' || nextStatus === 'ineffective'}
                        key={nextStatus}
                        loading={updateMutation.isPending}
                        onClick={() => updateStatus(nextStatus)}
                        type={nextStatus === 'verified' ? 'primary' : 'default'}
                      >
                        Mark {nextStatus.replaceAll('_', ' ')}
                      </Button>
                    ))}
                  </Space>
                  {updateMutation.isError && (
                    <Alert
                      description={normalizeApiError(updateMutation.error).message}
                      title="Status update failed"
                      showIcon
                      style={{ marginTop: 16 }}
                      type="error"
                    />
                  )}
                </Form>
              </Card>
            )}
          </Space>
        )}
      </Drawer>
    </main>
  )
}
