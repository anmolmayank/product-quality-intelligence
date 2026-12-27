import { Button, Result } from 'antd'
import { Link } from 'react-router-dom'

export function NotFoundPage() {
  return (
    <Result
      status="404"
      title="Page not found"
      subTitle="The requested workspace page does not exist."
      extra={
        <Button type="primary">
          <Link to="/dashboard">Return to dashboard</Link>
        </Button>
      }
    />
  )
}
