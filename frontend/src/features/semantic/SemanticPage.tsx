import {
  Alert,
  Button,
  Card,
  Checkbox,
  Col,
  Drawer,
  Empty,
  InputNumber,
  List,
  Row,
  Select,
  Skeleton,
  Space,
  Statistic,
  Table,
  Tag,
  Typography,
} from 'antd'
import type { TableColumnsType } from 'antd'
import { useState } from 'react'
import { Link, useSearchParams } from 'react-router-dom'
import { normalizeApiError } from '../../services/api/client'
import type { ClusterResponse } from './types'
import {
  useClusterQuery,
  useClustersQuery,
  useGenerateEmbeddingsMutation,
  useRebuildClustersMutation,
  useSimilarRecordsQuery,
} from './queries'

export function SemanticPage() {
  const [recordInput, setRecordInput] = useState<number | null>(null)
  const [searchRecordId, setSearchRecordId] = useState<number | null>(null)
  const [topK, setTopK] = useState(10)
  const [includeArchived, setIncludeArchived] = useState(false)
  const [searchParams, setSearchParams] = useSearchParams()
  const clusterIdParam = Number(searchParams.get('cluster_id'))
  const selectedClusterId =
    Number.isSafeInteger(clusterIdParam) && clusterIdParam > 0
      ? clusterIdParam
      : null
  const clustersQuery = useClustersQuery(includeArchived)
  const similarityQuery = useSimilarRecordsQuery(searchRecordId, topK)
  const clusterQuery = useClusterQuery(selectedClusterId)
  const embeddingMutation = useGenerateEmbeddingsMutation()
  const clusteringMutation = useRebuildClustersMutation()

  const columns: TableColumnsType<ClusterResponse> = [
    { title: 'ID', dataIndex: 'id', key: 'id' },
    { title: 'Cluster', dataIndex: 'label', key: 'label' },
    { title: 'Summary', dataIndex: 'summary', key: 'summary', ellipsis: true },
    { title: 'Members', dataIndex: 'member_count', key: 'member_count' },
    { title: 'Algorithm', dataIndex: 'algorithm', key: 'algorithm' },
    {
      title: 'Status',
      dataIndex: 'status',
      key: 'status',
      render: (status: string) => <Tag>{status}</Tag>,
    },
    {
      title: 'Details',
      key: 'details',
      render: (_value: unknown, cluster: ClusterResponse) => (
        <Button
          onClick={() =>
            setSearchParams((current) => {
              current.set('cluster_id', String(cluster.id))
              return current
            })
          }
        >
          View
        </Button>
      ),
    },
  ]

  return (
    <main aria-labelledby="semantic-title">
      <Space orientation="vertical" size="large" style={{ display: 'flex' }}>
        <header>
          <Typography.Title id="semantic-title" level={1}>
            Semantic analysis
          </Typography.Title>
          <Typography.Paragraph type="secondary">
            Similarity search retrieves related records; clustering groups
            embedded records into defect patterns.
          </Typography.Paragraph>
        </header>

        <Card title="Semantic similarity search">
          <Space wrap>
            <InputNumber
              aria-label="Source record ID for similarity search"
              min={1}
              onChange={setRecordInput}
              placeholder="Source record ID"
              value={recordInput}
            />
            <Select
              aria-label="Number of similar records"
              onChange={setTopK}
              options={[5, 10, 20, 50].map((value) => ({
                label: `Top ${value}`,
                value,
              }))}
              value={topK}
              style={{ width: 120 }}
            />
            <Button
              disabled={recordInput === null}
              onClick={() => setSearchRecordId(recordInput)}
              type="primary"
            >
              Search
            </Button>
          </Space>

          {similarityQuery.isError && (
            <Alert
              description={normalizeApiError(similarityQuery.error).message}
              title="Unable to search similar records"
              showIcon
              style={{ marginTop: 16 }}
              type="error"
            />
          )}
          {similarityQuery.isPending && searchRecordId !== null && (
            <Skeleton active paragraph={{ rows: 4 }} />
          )}
          {similarityQuery.data && (
            <div style={{ marginTop: 16 }}>
              <Typography.Text type="secondary">
                Model: {similarityQuery.data.model_name} · Retrieval:{' '}
                {similarityQuery.data.retrieval_method} ·{' '}
                {similarityQuery.data.elapsed_ms.toFixed(1)} ms
              </Typography.Text>
              {similarityQuery.data.results.length === 0 ? (
                <Empty description="No similar records found." />
              ) : (
                <List
                  dataSource={similarityQuery.data.results}
                  renderItem={(record) => (
                    <List.Item>
                      <Space orientation="vertical">
                        <Typography.Text strong>
                          <Link to={`/records?record_id=${record.source_record_id}`}>
                            {record.external_record_id ??
                              `Record ${record.source_record_id}`}
                          </Link>
                          {' — '}
                          {(record.similarity_score * 100).toFixed(1)}% similar
                        </Typography.Text>
                        <Typography.Text type="secondary">
                          {record.record_type.replaceAll('_', ' ')} ·{' '}
                          {record.description}
                        </Typography.Text>
                      </Space>
                    </List.Item>
                  )}
                />
              )}
            </div>
          )}
        </Card>

        <Card
          title="Embeddings and clustering"
          extra={
            <Space wrap>
              <Button
                loading={embeddingMutation.isPending}
                onClick={() => embeddingMutation.mutate()}
              >
                Generate embeddings
              </Button>
              <Button
                loading={clusteringMutation.isPending}
                onClick={() => clusteringMutation.mutate()}
                type="primary"
              >
                Rebuild clusters
              </Button>
            </Space>
          }
        >
          {(embeddingMutation.isError || clusteringMutation.isError) && (
            <Alert
              description={normalizeApiError(
                embeddingMutation.error ?? clusteringMutation.error,
              ).message}
              title="Semantic operation failed"
              showIcon
              type="error"
            />
          )}
          {embeddingMutation.data && (
            <Alert
              title={`${embeddingMutation.data.embedded_records} of ${embeddingMutation.data.requested_records} records embedded using ${embeddingMutation.data.model_name}.`}
              showIcon
              style={{ marginBottom: 16 }}
              type="success"
            />
          )}
          {clusteringMutation.data && (
            <Row gutter={[16, 16]} style={{ marginBottom: 16 }}>
              <Col xs={12} md={6}>
                <Statistic
                  title="Clusters created"
                  value={clusteringMutation.data.clusters_created}
                />
              </Col>
              <Col xs={12} md={6}>
                <Statistic
                  title="Clustered records"
                  value={clusteringMutation.data.clustered_records}
                />
              </Col>
              <Col xs={12} md={6}>
                <Statistic
                  title="Unclustered records"
                  value={clusteringMutation.data.unclustered_records}
                />
              </Col>
              <Col xs={12} md={6}>
                <Statistic
                  title="Elapsed time"
                  value={clusteringMutation.data.elapsed_ms}
                  suffix="ms"
                />
              </Col>
            </Row>
          )}
          <Space wrap style={{ marginBottom: 16 }}>
            <Checkbox
              checked={includeArchived}
              onChange={(event) => setIncludeArchived(event.target.checked)}
            >
              Include archived clusters
            </Checkbox>
            <Button
              onClick={() => {
                void clustersQuery.refetch()
              }}
            >
              Refresh clusters
            </Button>
          </Space>
          {clustersQuery.isError && (
            <Alert
              description={normalizeApiError(clustersQuery.error).message}
              title="Unable to load clusters"
              showIcon
              type="error"
            />
          )}
          {clustersQuery.isPending ? (
            <Skeleton active paragraph={{ rows: 6 }} />
          ) : (
            <Table
              columns={columns}
              dataSource={clustersQuery.data ?? []}
              locale={{ emptyText: <Empty description="No clusters found." /> }}
              loading={clustersQuery.isFetching}
              pagination={{ pageSize: 10 }}
              rowKey="id"
              scroll={{ x: 760 }}
            />
          )}
        </Card>
      </Space>

      <Drawer
        onClose={() =>
          setSearchParams((current) => {
            current.delete('cluster_id')
            return current
          })
        }
        open={selectedClusterId !== null}
        title={clusterQuery.data?.label ?? 'Cluster details'}
        size="min(92vw, 600px)"
      >
        {clusterQuery.isPending && <Skeleton active paragraph={{ rows: 6 }} />}
        {clusterQuery.isError && (
          <Alert
            description={normalizeApiError(clusterQuery.error).message}
            title="Unable to load cluster details"
            showIcon
            type="error"
          />
        )}
        {clusterQuery.data && (
          <Space orientation="vertical" size="middle" style={{ display: 'flex' }}>
            <Typography.Paragraph>
              {clusterQuery.data.summary}
            </Typography.Paragraph>
            <Typography.Text>
              {clusterQuery.data.member_count} records ·{' '}
              {clusterQuery.data.algorithm} · {clusterQuery.data.status}
            </Typography.Text>
            <List
              dataSource={clusterQuery.data.members}
              header="Cluster members"
              renderItem={(member) => (
                <List.Item>
                  <Link to={`/records?record_id=${member.source_record_id}`}>
                    Record {member.source_record_id}
                  </Link>
                  <Tag>
                    {(member.cluster_confidence * 100).toFixed(1)}% confidence
                  </Tag>
                </List.Item>
              )}
            />
          </Space>
        )}
      </Drawer>
    </main>
  )
}
