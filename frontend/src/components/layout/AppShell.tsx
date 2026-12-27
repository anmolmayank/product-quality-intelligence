import { Layout } from 'antd'
import { Outlet } from 'react-router-dom'
import { pqiTokens } from '../../theme/tokens'
import { AppHeader } from './AppHeader'
import { AppSidebar } from './AppSidebar'

export function AppShell() {
  return (
    <Layout className="pqi-shell" hasSider>
      <AppSidebar />
      <Layout className="pqi-main-layout">
        <AppHeader />
        <Layout.Content
          className="pqi-content"
          style={{ padding: pqiTokens.spacing.page }}
        >
          <Outlet />
        </Layout.Content>
      </Layout>
    </Layout>
  )
}
