import {
  CloudUploadOutlined,
  DeleteOutlined,
  InboxOutlined,
} from '@ant-design/icons'
import {
  Alert,
  Button,
  Card,
  Col,
  Empty,
  List,
  Row,
  Select,
  Space,
  Tag,
  Typography,
  Upload,
  message,
} from 'antd'
import type { UploadFile, UploadProps } from 'antd'
import { useState } from 'react'
import { normalizeApiError } from '../../../services/api/client'
import { pqiTokens } from '../../../theme/tokens'
import type { BatchStatus, FileStatus, SourceType } from '../types'
import { useUploadIngestionBatchMutation } from '../queries'

const sourceTypeOptions: { label: string; value: SourceType }[] = [
  { label: 'Defect report', value: 'defect_report' },
  { label: 'Warranty claim', value: 'warranty_claim' },
  { label: 'Support ticket', value: 'support_ticket' },
]

const batchStatusColors: Record<BatchStatus, string> = {
  pending: 'default',
  processing: 'processing',
  completed: 'success',
  partially_failed: 'warning',
  failed: 'error',
}

const fileStatusColors: Record<FileStatus, string> = {
  uploaded: 'default',
  validating: 'processing',
  validated: 'success',
  validation_failed: 'error',
  processing: 'processing',
  completed: 'success',
  failed: 'error',
}

function readableStatus(status: string): string {
  return status.replaceAll('_', ' ')
}

function formatFileSize(bytes: number): string {
  if (bytes < 1024) {
    return `${bytes} B`
  }
  if (bytes < 1024 * 1024) {
    return `${(bytes / 1024).toFixed(1)} KB`
  }
  return `${(bytes / (1024 * 1024)).toFixed(1)} MB`
}

export function UploadWorkspace() {
  const [fileList, setFileList] = useState<UploadFile[]>([])
  const [sourceTypes, setSourceTypes] = useState<Record<string, SourceType>>({})
  const [validationError, setValidationError] = useState<string | null>(null)
  const uploadMutation = useUploadIngestionBatchMutation()

  const beforeUpload: UploadProps['beforeUpload'] = (file) => {
    if (!file.name.toLowerCase().endsWith('.csv')) {
      message.error(`${file.name} is not a CSV file.`)
      return Upload.LIST_IGNORE
    }
    return false
  }

  const updateFileList = (nextFiles: UploadFile[]) => {
    const limitedFiles = nextFiles.slice(0, 5)
    setFileList(limitedFiles)
    setSourceTypes((current) =>
      Object.fromEntries(
        limitedFiles.map((file) => [
          file.uid,
          current[file.uid] ?? 'defect_report',
        ]),
      ),
    )
    setValidationError(null)
    uploadMutation.reset()
  }

  const removeFile = (fileUid: string) => {
    updateFileList(fileList.filter((file) => file.uid !== fileUid))
  }

  const submitUploads = () => {
    if (fileList.length === 0) {
      setValidationError('Select at least one CSV file to upload.')
      return
    }
    if (fileList.length > 5) {
      setValidationError('A batch can contain no more than five CSV files.')
      return
    }

    const uploads = fileList.flatMap((file) =>
      file.originFileObj
        ? [
            {
              file: file.originFileObj,
              source_type: sourceTypes[file.uid] ?? 'defect_report',
            },
          ]
        : [],
    )
    if (uploads.length !== fileList.length) {
      setValidationError('One or more selected files could not be read.')
      return
    }

    setValidationError(null)
    uploadMutation.mutate(uploads, {
      onSuccess: () => {
        setFileList([])
        setSourceTypes({})
      },
    })
  }

  return (
    <Card>
      <Space orientation="vertical" size="middle" style={{ display: 'flex' }}>
        <div>
          <Typography.Title level={2} style={{ marginTop: 0 }}>
            Data ingestion
          </Typography.Title>
          <Typography.Paragraph type="secondary">
            Upload defect reports, warranty claims, or customer support tickets
            as CSV files. Each file can use a different source type.
          </Typography.Paragraph>
          <Typography.Paragraph type="secondary">
            CSV files require <code>external_record_id</code> and{' '}
            <code>description</code> headers. UTF-8 and UTF-8 BOM are supported.
            Batches support up to five files; the backend enforces its configured
            combined upload size limit.
          </Typography.Paragraph>
        </div>

        <Upload.Dragger
          accept=".csv,text/csv"
          beforeUpload={beforeUpload}
          fileList={fileList}
          maxCount={5}
          multiple
          onChange={({ fileList: nextFiles }) => updateFileList(nextFiles)}
          showUploadList={false}
        >
          <p>
            <InboxOutlined
              style={{ color: pqiTokens.colors.primary, fontSize: 32 }}
            />
          </p>
          <p>Drag CSV files here or choose files</p>
          <p>Up to five files per batch</p>
        </Upload.Dragger>

        {fileList.length > 0 && (
          <List
            bordered
            dataSource={fileList}
            renderItem={(file) => (
              <List.Item>
                <Row align="middle" gutter={[12, 8]} style={{ width: '100%' }}>
                  <Col md={10} xs={24}>
                    <Space orientation="vertical" size={0}>
                      <Typography.Text strong>{file.name}</Typography.Text>
                      <Typography.Text type="secondary">
                        {formatFileSize(file.size ?? 0)}
                      </Typography.Text>
                    </Space>
                  </Col>
                  <Col md={10} xs={18}>
                    <Select
                      aria-label={`Source type for ${file.name}`}
                      onChange={(sourceType) =>
                        setSourceTypes((current) => ({
                          ...current,
                          [file.uid]: sourceType,
                        }))
                      }
                      options={sourceTypeOptions}
                      value={sourceTypes[file.uid] ?? 'defect_report'}
                      style={{ width: '100%' }}
                    />
                  </Col>
                  <Col md={4} xs={6}>
                    <Button
                      aria-label={`Remove ${file.name}`}
                      block
                      icon={<DeleteOutlined />}
                      onClick={() => removeFile(file.uid)}
                    />
                  </Col>
                </Row>
              </List.Item>
            )}
          />
        )}

        {validationError && (
          <Alert title={validationError} showIcon type="warning" />
        )}
        {uploadMutation.isError && (
          <Alert
            description={normalizeApiError(uploadMutation.error).message}
            title="Unable to upload this batch"
            showIcon
            type="error"
          />
        )}

        <Button
          disabled={fileList.length === 0}
          icon={<CloudUploadOutlined />}
          loading={uploadMutation.isPending}
          onClick={submitUploads}
          type="primary"
        >
          Upload and validate
        </Button>

        {uploadMutation.data && (
          <Card
            size="small"
            title={`Batch ${uploadMutation.data.batch_reference}`}
          >
            <Space orientation="vertical" size="middle" style={{ display: 'flex' }}>
              <Space wrap>
                <Tag color={batchStatusColors[uploadMutation.data.status]}>
                  {readableStatus(uploadMutation.data.status)}
                </Tag>
                <Typography.Text>
                  {uploadMutation.data.successful_files} successful ·{' '}
                  {uploadMutation.data.failed_files} failed of{' '}
                  {uploadMutation.data.total_files} files
                </Typography.Text>
              </Space>
              <List
                dataSource={uploadMutation.data.files}
                renderItem={(result) => (
                  <List.Item>
                    <Space
                      orientation="vertical"
                      size="small"
                      style={{ width: '100%' }}
                    >
                      <Space wrap>
                        <Typography.Text strong>
                          {result.original_filename}
                        </Typography.Text>
                        <Tag color={fileStatusColors[result.status]}>
                          {readableStatus(result.status)}
                        </Tag>
                      </Space>
                      <Typography.Text type="secondary">
                        {result.valid_records} valid · {result.rejected_records}{' '}
                        rejected · {result.total_records} total
                      </Typography.Text>
                      {result.errors.map((error) => (
                        <Alert
                          key={`${result.source_file_id}-${error}`}
                          title={error}
                          showIcon
                          type="error"
                        />
                      ))}
                      {result.rejected_rows.length > 0 && (
                        <List
                          size="small"
                          bordered
                          dataSource={result.rejected_rows}
                          renderItem={(row) => (
                            <List.Item>
                              Row {row.row_number}: {row.reason}
                            </List.Item>
                          )}
                        />
                      )}
                    </Space>
                  </List.Item>
                )}
              />
            </Space>
          </Card>
        )}

        {fileList.length === 0 && !uploadMutation.data && (
          <Empty
            description="Choose CSV files to begin a new ingestion batch."
            image={Empty.PRESENTED_IMAGE_SIMPLE}
          />
        )}
      </Space>
    </Card>
  )
}
