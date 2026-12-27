import { Alert, Button, Card, Empty, List, Skeleton, Space, Statistic, Tag, Typography } from 'antd'
import { Link } from 'react-router-dom'
import { normalizeApiError } from '../../../services/api/client'
import { pqiTokens } from '../../../theme/tokens'
import { useAnalyticsCapaQuery } from '../queries'

export function CapaOverview() {
  const { data, error, isError, isFetching, isPending, refetch } =
    useAnalyticsCapaQuery()

  return (
    <Card
      title={
        <Typography.Title level={3} style={{ margin: 0 }}>
          CAPA overview
        </Typography.Title>
      }
      extra={<Link to="/capa">View CAPA</Link>}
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
          title="Unable to load CAPA overview"
          showIcon
          type="error"
        />
      )}
      {isPending && <Skeleton active paragraph={{ rows: 4 }} />}
      {data && (
        <Space orientation="vertical" size="middle" style={{ display: 'flex' }}>
          <Space wrap size="large">
            <Statistic title="Total actions" value={data.total_actions} />
            <Statistic
              title="Overdue"
              value={data.overdue_actions}
              valueStyle={{
                color:
                  data.overdue_actions > 0
                    ? pqiTokens.colors.error
                    : pqiTokens.colors.text,
              }}
            />
          </Space>

          {Object.keys(data.status_counts).length === 0 &&
          Object.keys(data.action_type_counts).length === 0 ? (
            <Empty
              description="No corrective or preventive actions have been created."
              image={Empty.PRESENTED_IMAGE_SIMPLE}
            />
          ) : (
            <>
              <div>
                <Typography.Text strong>Status distribution</Typography.Text>
                <List
                  dataSource={Object.entries(data.status_counts)}
                  renderItem={([status, count]) => (
                    <List.Item>
                      <Space>
                        <Tag>{status.replaceAll('_', ' ')}</Tag>
                        <Typography.Text>{count}</Typography.Text>
                      </Space>
                    </List.Item>
                  )}
                  size="small"
                />
              </div>
              <div>
                <Typography.Text strong>Action type</Typography.Text>
                <Space wrap style={{ display: 'flex', marginTop: 8 }}>
                  <Tag color={pqiTokens.colors.primary}>
                    Corrective: {data.action_type_counts.corrective ?? 0}
                  </Tag>
                  <Tag color={pqiTokens.colors.warning}>
                    Preventive: {data.action_type_counts.preventive ?? 0}
                  </Tag>
                </Space>
              </div>
            </>
          )}
        </Space>
      )}
    </Card>
  )
}
