import { MenuOutlined } from '@ant-design/icons'
import { Button, Layout, Space, Tag, Typography } from 'antd'
import { pqiTokens } from '../../theme/tokens'

interface AppHeaderProps {
  isMobile: boolean
  onMenuClick: () => void
}

export function AppHeader({ isMobile, onMenuClick }: AppHeaderProps) {
  return (
    <Layout.Header
      className="pqi-header"
      style={{
        height: pqiTokens.spacing.headerHeight,
        lineHeight: `${pqiTokens.spacing.headerHeight}px`,
      }}
    >
      {isMobile && (
        <Button
          aria-label="Open navigation menu"
          className="pqi-mobile-menu-button"
          icon={<MenuOutlined />}
          type="text"
          onClick={onMenuClick}
        />
      )}
      <div className="pqi-header-copy">
        <Typography.Text strong>Product Quality Intelligence</Typography.Text>
      </div>
      <Space size="middle">
        <Tag color="success">Local workspace</Tag>
      </Space>
    </Layout.Header>
  )
}
