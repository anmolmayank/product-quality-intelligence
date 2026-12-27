import {
  BarChartOutlined,
  ClusterOutlined,
  FileSearchOutlined,
  InboxOutlined,
  SafetyCertificateOutlined,
  ToolOutlined,
  WarningOutlined,
} from '@ant-design/icons'
import { Drawer, Layout, Menu, Typography, type MenuProps } from 'antd'
import { useLocation, useNavigate } from 'react-router-dom'
import { pqiTokens } from '../../theme/tokens'

interface AppSidebarProps {
  isMobile: boolean
  open: boolean
  onClose: () => void
}

const navigationItems: NonNullable<MenuProps['items']> = [
  { key: '/ingestion', icon: <InboxOutlined />, label: 'Data Ingestion' },
  { key: '/dashboard', icon: <BarChartOutlined />, label: 'Dashboard' },
  { key: '/records', icon: <FileSearchOutlined />, label: 'Source Records' },
  { key: '/semantic', icon: <ClusterOutlined />, label: 'Semantic Analysis' },
  { key: '/risks', icon: <WarningOutlined />, label: 'Risk Assessment' },
  {
    key: '/root-cause',
    icon: <SafetyCertificateOutlined />,
    label: 'Root Cause Analysis',
  },
  { key: '/capa', icon: <ToolOutlined />, label: 'CAPA' },
]

function SidebarBrand() {
  return (
    <div className="pqi-sidebar-brand">
      <Typography.Title level={4} style={{ margin: 0 }}>
        PQI
      </Typography.Title>
      <Typography.Text type="secondary">Quality operations</Typography.Text>
    </div>
  )
}

export function AppSidebar({ isMobile, open, onClose }: AppSidebarProps) {
  const { pathname } = useLocation()
  const navigate = useNavigate()
  const isKnownPath = navigationItems.some((item) => item?.key === pathname)
  const menu = (
    <Menu
      className="pqi-sidebar-menu"
      mode="inline"
      selectedKeys={isKnownPath ? [pathname] : []}
      items={navigationItems}
      onClick={({ key }) => {
        navigate(key)
        onClose()
      }}
    />
  )

  if (isMobile) {
    return (
      <Drawer
        className="pqi-mobile-sidebar"
        title={<SidebarBrand />}
        placement="left"
        size={pqiTokens.spacing.sidebarWidth}
        open={open}
        onClose={onClose}
        styles={{ body: { padding: 0 } }}
      >
        {menu}
      </Drawer>
    )
  }

  return (
    <Layout.Sider
      aria-label="Primary navigation"
      className="pqi-sidebar"
      width={pqiTokens.spacing.sidebarWidth}
      theme="light"
    >
      <SidebarBrand />
      {menu}
      <div className="pqi-sidebar-footer">
        <Typography.Text type="secondary" style={{ fontSize: 12 }}>
          Product quality workspace
        </Typography.Text>
      </div>
    </Layout.Sider>
  )
}
