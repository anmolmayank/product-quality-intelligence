import { Space } from 'antd'
import { BatchHistory } from './components/BatchHistory'
import { UploadWorkspace } from './components/UploadWorkspace'

export function IngestionPage() {
  return (
    <main>
      <Space orientation="vertical" size="large" style={{ display: 'flex' }}>
        <UploadWorkspace />
        <BatchHistory />
      </Space>
    </main>
  )
}
