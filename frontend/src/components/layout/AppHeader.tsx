import { Layout, Space, Tag, Typography } from 'antd'
import { pqiTokens } from '../../theme/tokens'

export function AppHeader() {
  return (
    <Layout.Header
      className="pqi-header"
      style={{
        height: pqiTokens.spacing.headerHeight,
        lineHeight: `${pqiTokens.spacing.headerHeight}px`,
      }}
    >
      <div className="pqi-header-copy">
        <Typography.Text strong>Product Quality Intelligence</Typography.Text>
      </div>
      <Space size="middle">
        <Tag color="success">Local workspace</Tag>
      </Space>
    </Layout.Header>
  )
}
