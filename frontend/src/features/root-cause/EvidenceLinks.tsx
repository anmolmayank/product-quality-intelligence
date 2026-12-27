import { Space, Typography } from 'antd'
import { Link } from 'react-router-dom'

export function EvidenceLinks({ ids }: { ids: number[] }) {
  if (ids.length === 0) {
    return <Typography.Text type="secondary">None cited</Typography.Text>
  }
  return (
    <Space wrap>
      {ids.map((id) => (
        <Link key={id} to={`/records?record_id=${id}`}>
          Record {id}
        </Link>
      ))}
    </Space>
  )
}
