import {
  CheckCircleOutlined,
  ClusterOutlined,
  CopyOutlined,
  DatabaseOutlined,
} from '@ant-design/icons'
import { Card, Col, Row, Skeleton, Statistic } from 'antd'
import { pqiTokens } from '../../../theme/tokens'
import type { AnalyticsSummaryResponse } from '../types'

interface SummaryMetricsProps {
  summary?: AnalyticsSummaryResponse
  loading?: boolean
}

const numberFormatter = new Intl.NumberFormat()

const metrics = [
  {
    key: 'total_records',
    title: 'Total Records',
    icon: <DatabaseOutlined />,
    color: pqiTokens.colors.primary,
  },
  {
    key: 'independent_records',
    title: 'Independent Records',
    icon: <CheckCircleOutlined />,
    color: pqiTokens.colors.success,
  },
  {
    key: 'duplicate_submissions',
    title: 'Duplicate Submissions',
    icon: <CopyOutlined />,
    color: pqiTokens.colors.warning,
  },
  {
    key: 'active_clusters',
    title: 'Active Clusters',
    icon: <ClusterOutlined />,
    color: pqiTokens.colors.primaryActive,
  },
] as const

export function SummaryMetrics({
  summary,
  loading = false,
}: SummaryMetricsProps) {
  return (
    <Row
      aria-label="Dashboard key performance indicators"
      gutter={[16, 16]}
      role="group"
    >
      {metrics.map((metric) => (
        <Col key={metric.key} xs={24} sm={12} xl={6}>
          <Card style={{ height: '100%' }}>
            {loading ? (
              <Skeleton
                active
                title={{ width: '55%' }}
                paragraph={{ rows: 1, width: '70%' }}
              />
            ) : (
              <Statistic
                formatter={(value) => numberFormatter.format(Number(value))}
                prefix={
                  <span
                    aria-hidden="true"
                    style={{ color: metric.color, fontSize: 20 }}
                  >
                    {metric.icon}
                  </span>
                }
                title={metric.title}
                value={summary?.[metric.key] ?? 0}
              />
            )}
          </Card>
        </Col>
      ))}
    </Row>
  )
}
