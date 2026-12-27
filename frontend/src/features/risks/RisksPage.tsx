import {
  Alert,
  Button,
  Card,
  Col,
  Descriptions,
  Drawer,
  Empty,
  InputNumber,
  Row,
  Select,
  Skeleton,
  Space,
  Table,
  Tag,
  Typography,
} from 'antd'
import type { TableColumnsType } from 'antd'
import { useState } from 'react'
import { Link } from 'react-router-dom'
import { normalizeApiError } from '../../services/api/client'
import type { RiskAssessment, RiskAssessmentParams } from './types'
import {
  useAssessClusterRiskMutation,
  useAssessRecordRiskMutation,
  useRiskAssessmentQuery,
  useRiskAssessmentsQuery,
} from './queries'

const categories = ['low', 'medium', 'high', 'critical'] as const

export function RisksPage() {
  const [offset, setOffset] = useState(0)
  const [category, setCategory] =
    useState<RiskAssessmentParams['category']>()
  const [assessmentId, setAssessmentId] = useState<number | null>(null)
  const [targetId, setTargetId] = useState<number | null>(null)
  const [targetType, setTargetType] = useState<'record' | 'cluster'>('record')
  const params: RiskAssessmentParams = {
    ...(category ? { category } : {}),
    offset,
    limit: 50,
  }
  const listQuery = useRiskAssessmentsQuery(params)
  const detailQuery = useRiskAssessmentQuery(assessmentId)
  const recordMutation = useAssessRecordRiskMutation()
  const clusterMutation = useAssessClusterRiskMutation()
  const assessmentMutation =
    targetType === 'record' ? recordMutation : clusterMutation

  const columns: TableColumnsType<RiskAssessment> = [
    { title: 'ID', dataIndex: 'id', key: 'id' },
    {
      title: 'Target',
      key: 'target',
      render: (_value: unknown, item) =>
        item.cluster_id !== null
          ? `Cluster ${item.cluster_id}`
          : `Record ${item.source_record_id}`,
    },
    {
      title: 'Score',
      dataIndex: 'risk_score',
      key: 'risk_score',
      render: (score: number) => score.toFixed(2),
    },
    {
      title: 'Category',
      dataIndex: 'risk_category',
      key: 'risk_category',
      render: (value: string) => <Tag color={value}>{value}</Tag>,
    },
    {
      title: 'Safety escalation',
      dataIndex: 'safety_escalation',
      key: 'safety_escalation',
      render: (value: boolean) => (
        <Tag color={value ? 'red' : 'default'}>{value ? 'Escalated' : 'No'}</Tag>
      ),
    },
    {
      title: 'Created',
      dataIndex: 'created_at',
      key: 'created_at',
      render: (value: string) => new Date(value).toLocaleString(),
    },
    {
      title: 'Details',
      key: 'details',
      render: (_value: unknown, item) => (
        <Button onClick={() => setAssessmentId(item.id)}>View</Button>
      ),
    },
  ]

  return (
    <main aria-labelledby="risks-title">
      <Space orientation="vertical" size="large" style={{ display: 'flex' }}>
        <header>
          <Typography.Title id="risks-title" level={1}>
            Risk assessment
          </Typography.Title>
          <Typography.Paragraph type="secondary">
            Deterministic, explainable risk scores with explicit safety escalation.
          </Typography.Paragraph>
        </header>

        <Card title="Assess a target">
          <Space wrap>
            <Select
              aria-label="Risk assessment target type"
              onChange={setTargetType}
              options={[
                { label: 'Source record', value: 'record' },
                { label: 'Cluster', value: 'cluster' },
              ]}
              value={targetType}
              style={{ width: 170 }}
            />
            <InputNumber
              aria-label={`${targetType} ID to assess`}
              min={1}
              onChange={setTargetId}
              placeholder={`${targetType} ID`}
              value={targetId}
            />
            <Button
              disabled={targetId === null}
              loading={assessmentMutation.isPending}
              onClick={() => {
                if (targetId !== null) assessmentMutation.mutate(targetId)
              }}
              type="primary"
            >
              Assess risk
            </Button>
          </Space>
          {assessmentMutation.isError && (
            <Alert
              description={normalizeApiError(assessmentMutation.error).message}
              title="Risk assessment failed"
              showIcon
              style={{ marginTop: 16 }}
              type="error"
            />
          )}
          {assessmentMutation.data && (
            <Alert
              title={`Assessment ${assessmentMutation.data.id}: ${assessmentMutation.data.risk_category.toUpperCase()} risk (${assessmentMutation.data.risk_score.toFixed(2)})`}
              description={assessmentMutation.data.explanation}
              showIcon
              style={{ marginTop: 16 }}
              type={assessmentMutation.data.safety_escalation ? 'error' : 'success'}
            />
          )}
        </Card>

        <Row gutter={[16, 16]} align="middle">
          <Col>
            <Select
              allowClear
              aria-label="Filter risk assessments by category"
              onChange={(value: RiskAssessmentParams['category']) => {
                setOffset(0)
                setCategory(value)
              }}
              options={categories.map((value) => ({
                label: value[0].toUpperCase() + value.slice(1),
                value,
              }))}
              placeholder="All risk categories"
              style={{ width: 200 }}
            />
          </Col>
          <Col>
            <Button onClick={() => void listQuery.refetch()}>Refresh</Button>
          </Col>
        </Row>
        {listQuery.isError && (
          <Alert
            action={<Button onClick={() => void listQuery.refetch()}>Retry</Button>}
            description={normalizeApiError(listQuery.error).message}
            title="Unable to load risk assessments"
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
            locale={{ emptyText: <Empty description="No risk assessments found." /> }}
            loading={listQuery.isFetching}
            pagination={{
              current: offset / params.limit + 1,
              pageSize: params.limit,
              showSizeChanger: false,
              total: listQuery.data?.total ?? 0,
              onChange: (page) => setOffset((page - 1) * params.limit),
            }}
            rowKey="id"
            scroll={{ x: 900 }}
          />
        )}
      </Space>
      <Drawer
        onClose={() => setAssessmentId(null)}
        open={assessmentId !== null}
        title={`Risk assessment ${assessmentId ?? ''}`}
        size="min(92vw, 680px)"
      >
        {detailQuery.isPending && <Skeleton active paragraph={{ rows: 8 }} />}
        {detailQuery.isError && (
          <Alert
            description={normalizeApiError(detailQuery.error).message}
            title="Unable to load assessment details"
            showIcon
            type="error"
          />
        )}
        {detailQuery.data && (
          <Descriptions bordered column={1} size="small">
            <Descriptions.Item label="Category">
              <Tag color={detailQuery.data.risk_category}>
                {detailQuery.data.risk_category}
              </Tag>
            </Descriptions.Item>
            <Descriptions.Item label="Risk score">
              {detailQuery.data.risk_score.toFixed(2)}
            </Descriptions.Item>
            <Descriptions.Item label="Frequency">
              {detailQuery.data.frequency}
            </Descriptions.Item>
            <Descriptions.Item label="Severity score">
              {detailQuery.data.severity_score}
            </Descriptions.Item>
            <Descriptions.Item label="Customer impact score">
              {detailQuery.data.customer_impact_score}
            </Descriptions.Item>
            <Descriptions.Item label="Business impact score">
              {detailQuery.data.business_impact_score}
            </Descriptions.Item>
            <Descriptions.Item label="Safety escalation">
              {detailQuery.data.safety_escalation ? 'Yes — escalated' : 'No'}
            </Descriptions.Item>
            <Descriptions.Item label="Rule version">
              {detailQuery.data.rule_version}
            </Descriptions.Item>
            <Descriptions.Item label="Explanation">
              {detailQuery.data.explanation}
            </Descriptions.Item>
            <Descriptions.Item label="Target">
              {detailQuery.data.source_record_id !== null ? (
                <Link to={`/records?record_id=${detailQuery.data.source_record_id}`}>
                  Record {detailQuery.data.source_record_id}
                </Link>
              ) : (
                `Cluster ${detailQuery.data.cluster_id}`
              )}
            </Descriptions.Item>
          </Descriptions>
        )}
      </Drawer>
    </main>
  )
}
