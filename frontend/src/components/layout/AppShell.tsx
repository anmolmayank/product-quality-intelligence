import { Grid, Layout } from 'antd'
import { useState } from 'react'
import { Outlet } from 'react-router-dom'
import { pqiTokens } from '../../theme/tokens'
import { AppHeader } from './AppHeader'
import { AppSidebar } from './AppSidebar'

export function AppShell() {
  const screens = Grid.useBreakpoint()
  const isMobile = screens.lg === false
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false)

  return (
    <Layout className="pqi-shell" hasSider>
      <AppSidebar
        isMobile={isMobile}
        open={mobileMenuOpen}
        onClose={() => setMobileMenuOpen(false)}
      />
      <Layout className="pqi-main-layout">
        <AppHeader
          isMobile={isMobile}
          onMenuClick={() => setMobileMenuOpen((open) => !open)}
        />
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
