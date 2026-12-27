import {
  BarChartOutlined,
  ClusterOutlined,
  FileSearchOutlined,
  InboxOutlined,
  SafetyCertificateOutlined,
  ToolOutlined,
  WarningOutlined,
} from '@ant-design/icons'
import { Layout, Menu, Typography, type MenuProps } from 'antd'
import { useLocation, useNavigate } from 'react-router-dom'
import { pqiTokens } from '../../theme/tokens'

const navigationItems: NonNullable<MenuProps['items']> = [
  { key: '/dashboard', icon: <BarChartOutlined />, label: 'Dashboard' },
  { key: '/ingestion', icon: <InboxOutlined />, label: 'Ingestion' },
  { key: '/records', icon: <FileSearchOutlined />, label: 'Records' },
  { key: '/semantic', icon: <ClusterOutlined />, label: 'Semantic Analysis' },
  { key: '/risks', icon: <WarningOutlined />, label: 'Risk Assessment' },
  {
    key: '/root-cause',
    icon: <SafetyCertificateOutlined />,
    label: 'Root Cause Analysis',
  },
  { key: '/capa', icon: <ToolOutlined />, label: 'CAPA' },
]

export function AppSidebar() {
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const isKnownPath = navigationItems.some((item) => item?.key === pathname)

  return (
    <Layout.Sider
      aria-label="Primary navigation"
      className="pqi-sidebar"
      width={pqiTokens.spacing.sidebarWidth}
      breakpoint="lg"
      collapsedWidth={0}
      collapsible
      theme="light"
    >
      <div className="pqi-sidebar-brand">
        <Typography.Title level={4} style={{ margin: 0 }}>
          PQI
        </Typography.Title>
        <Typography.Text type="secondary">Quality operations</Typography.Text>
      </div>
      <Menu
        className="pqi-sidebar-menu"
        mode="inline"
        selectedKeys={isKnownPath ? [pathname] : []}
        items={navigationItems}
        onClick={({ key }) => navigate(key)}
      />
      <div className="pqi-sidebar-footer">
        <Typography.Text type="secondary" style={{ fontSize: 12 }}>
          Product quality workspace
        </Typography.Text>
      </div>
    </Layout.Sider>
  )
}
