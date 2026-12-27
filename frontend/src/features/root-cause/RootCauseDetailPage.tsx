import {
  Alert,
  Button,
  Card,
  Descriptions,
  Empty,
  Form,
  Input,
  Skeleton,
  Space,
  Tag,
  Typography,
} from 'antd'
import { Link, useParams } from 'react-router-dom'
import { normalizeApiError } from '../../services/api/client'
import { EvidenceLinks } from './EvidenceLinks'
import type {
  RootCauseAnalysis,
  RootCauseReviewRequest,
} from './types'
import {
  useReviewRootCauseMutation,
  useRootCauseAnalysisQuery,
} from './queries'

interface AssessmentStep {
  why_number: number
  answer: string
  conclusion_type: 'fact' | 'inference' | 'hypothesis'
  evidence_record_ids: number[]
}

interface CausalPath {
  path_number: number
  steps: AssessmentStep[]
}

interface AssessmentData {
  evidenceSufficient: boolean | null
  rootCauseAssessment: string | null
  missingEvidence: string[] | null
  paths: CausalPath[] | null
  error: string | null
}

function isObject(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function isInteger(value: unknown): value is number {
  return typeof value === 'number' && Number.isInteger(value)
}

function isPositiveInteger(value: unknown): value is number {
  return isInteger(value) && value > 0
}

function isUnknownArray(value: unknown): value is unknown[] {
  return Array.isArray(value)
}

function isConclusionType(
  value: unknown,
): value is AssessmentStep['conclusion_type'] {
  return value === 'fact' || value === 'inference' || value === 'hypothesis'
}

function readAssessmentData(value: Record<string, unknown>): AssessmentData {
  const rawPaths = value.paths
  let paths: CausalPath[] | null = null

  if (isUnknownArray(rawPaths)) {
    const parsedPaths: CausalPath[] = []
    let valid = true
    for (const rawPathValue of rawPaths) {
      const rawPath = rawPathValue
      if (
        !isObject(rawPath) ||
        !isPositiveInteger(rawPath.path_number) ||
        !isUnknownArray(rawPath.steps) ||
        rawPath.steps.length < 1 ||
        rawPath.steps.length > 5
      ) {
        valid = false
        break
      }
      const steps: AssessmentStep[] = []
      for (const rawStep of rawPath.steps) {
        if (
          !isObject(rawStep) ||
          !isInteger(rawStep.why_number) ||
          rawStep.why_number < 1 ||
          rawStep.why_number > 5 ||
          typeof rawStep.answer !== 'string' ||
          rawStep.answer.trim().length === 0 ||
          !isConclusionType(rawStep.conclusion_type) ||
          !isUnknownArray(rawStep.evidence_record_ids) ||
          rawStep.evidence_record_ids.length === 0 ||
          !rawStep.evidence_record_ids.every(isPositiveInteger)
        ) {
          valid = false
          break
        }
        steps.push({
          why_number: rawStep.why_number,
          answer: rawStep.answer,
          conclusion_type: rawStep.conclusion_type,
          evidence_record_ids: rawStep.evidence_record_ids,
        })
      }
      if (!valid) break
      if (steps.some((step, index) => step.why_number !== index + 1)) {
        valid = false
        break
      }
      parsedPaths.push({
        path_number: rawPath.path_number,
        steps,
      })
    }
    if (valid) paths = parsedPaths
  }

  return {
    evidenceSufficient:
      typeof value.evidence_sufficient === 'boolean'
        ? value.evidence_sufficient
        : null,
    rootCauseAssessment:
      typeof value.root_cause_assessment === 'string'
        ? value.root_cause_assessment
        : null,
    missingEvidence:
      Array.isArray(value.missing_evidence) &&
      value.missing_evidence.every((item) => typeof item === 'string')
        ? value.missing_evidence
        : null,
    paths,
    error: typeof value.error === 'string' ? value.error : null,
  }
}

function AssessmentDisplay({
  analysis,
  assessment,
}: {
  analysis: RootCauseAnalysis
  assessment: AssessmentData
}) {
  return (
    <Space orientation="vertical" size="large" style={{ display: 'flex' }}>
      {analysis.status === 'failed' ? (
        <Alert
          showIcon
          title="Analysis failed; no root-cause conclusion is available."
          description={assessment.error ?? 'The backend did not provide an error detail.'}
          type="error"
        />
      ) : analysis.status === 'insufficient_evidence' ? (
        <Alert
          showIcon
          title="Insufficient evidence"
          description="This analysis does not support a causal conclusion. Review the missing evidence below; no causal paths should be interpreted as established."
          type="warning"
        />
      ) : analysis.status === 'running' ? (
        <Alert
          showIcon
          title="Analysis is still running"
          description="The assessment is not yet complete."
          type="info"
        />
      ) : null}

      {assessment.evidenceSufficient === null && analysis.status !== 'failed' && (
        <Alert
          showIcon
          title="Evidence sufficiency was not reported"
          description="Do not treat this analysis as evidence-supported."
          type="warning"
        />
      )}

      <Descriptions bordered column={1} size="small">
        <Descriptions.Item label="Evidence sufficiency">
          {assessment.evidenceSufficient === null
            ? 'Not reported'
            : assessment.evidenceSufficient
              ? 'Sufficient'
              : 'Insufficient'}
        </Descriptions.Item>
        <Descriptions.Item label="Root-cause assessment">
          {assessment.rootCauseAssessment ?? 'Not provided'}
        </Descriptions.Item>
        <Descriptions.Item label="Missing evidence">
          {assessment.missingEvidence === null ? (
            'Not reported'
          ) : assessment.missingEvidence.length ? (
            <ul>
              {assessment.missingEvidence.map((item, index) => (
                <li key={`${index}-${item}`}>{item}</li>
              ))}
            </ul>
          ) : (
            'No missing evidence reported'
          )}
        </Descriptions.Item>
        <Descriptions.Item label="Retrieved evidence records">
          <EvidenceLinks ids={analysis.evidence_record_ids} />
        </Descriptions.Item>
      </Descriptions>

      <section aria-labelledby="causal-paths-title">
        <Typography.Title id="causal-paths-title" level={2}>
          Causal paths and Why steps
        </Typography.Title>
        {assessment.paths === null ? (
          <Alert
            showIcon
            title="Causal path data is unavailable or incomplete"
            description="The stored analysis does not contain a complete, valid paths structure. No paths have been inferred from missing data."
            type="warning"
          />
        ) : assessment.paths.length === 0 ? (
          <Empty
            description={
              assessment.evidenceSufficient === false ||
              analysis.status === 'insufficient_evidence'
                ? 'No causal paths were asserted because evidence was insufficient.'
                : 'No causal paths were reported.'
            }
          />
        ) : (
          <Space orientation="vertical" size="middle" style={{ display: 'flex' }}>
            {assessment.paths.map((path) => (
              <Card key={path.path_number} title={`Causal path ${path.path_number}`}>
                {path.steps.length === 0 ? (
                  <Empty description="This path contains no Why steps." />
                ) : (
                  <Space orientation="vertical" style={{ display: 'flex' }}>
                    {path.steps.map((step) => (
                      <Card
                        key={`${path.path_number}-${step.why_number}`}
                        size="small"
                        title={`Why ${step.why_number}`}
                      >
                        <Space orientation="vertical" style={{ display: 'flex' }}>
                          <Typography.Text strong>
                            {analysis.steps.find(
                              (storedStep) =>
                                storedStep.path_number === path.path_number &&
                                storedStep.why_number === step.why_number,
                            )?.question ?? `Why ${step.why_number}?`}
                          </Typography.Text>
                          <Typography.Paragraph>{step.answer}</Typography.Paragraph>
                          <div>
                            <Typography.Text type="secondary">
                              Conclusion classification:{' '}
                            </Typography.Text>
                            <Tag
                              color={
                                step.conclusion_type === 'fact'
                                  ? 'green'
                                  : step.conclusion_type === 'hypothesis'
                                    ? 'gold'
                                    : 'blue'
                              }
                            >
                              {step.conclusion_type}
                            </Tag>
                          </div>
                          <div>
                            <Typography.Text type="secondary">
                              Supporting records:{' '}
                            </Typography.Text>
                            <EvidenceLinks ids={step.evidence_record_ids} />
                          </div>
                        </Space>
                      </Card>
                    ))}
                  </Space>
                )}
              </Card>
            ))}
          </Space>
        )}
      </section>
    </Space>
  )
}

export function RootCauseDetailPage() {
  const { analysisId: analysisIdParam } = useParams()
  const parsedId = Number(analysisIdParam)
  const analysisId =
    Number.isSafeInteger(parsedId) && parsedId > 0 ? parsedId : null
  const [reviewForm] = Form.useForm<RootCauseReviewRequest>()
  const detailQuery = useRootCauseAnalysisQuery(analysisId)
  const reviewMutation = useReviewRootCauseMutation()

  const submitReview = (decision: RootCauseReviewRequest['decision']) => {
    if (analysisId === null) return
    void reviewForm.validateFields().then((values) => {
      reviewMutation.mutate(
        {
          id: analysisId,
          payload: {
            decision,
            reviewer: values.reviewer.trim(),
            ...(values.note?.trim() ? { note: values.note.trim() } : {}),
          },
        },
        { onSuccess: () => reviewForm.resetFields() },
      )
    })
  }

  const analysis = detailQuery.data
  const assessment = analysis ? readAssessmentData(analysis.analysis_data) : null
  const canReview =
    analysis?.status === 'pending_review' &&
    analysis.review_status === 'pending' &&
    assessment?.evidenceSufficient === true &&
    assessment.paths !== null &&
    assessment.paths.length > 0

  return (
    <main aria-labelledby="root-cause-detail-title">
      <Space orientation="vertical" size="large" style={{ display: 'flex' }}>
        <header>
          <Link to="/root-cause">Back to analyses</Link>
          <Typography.Title id="root-cause-detail-title" level={1}>
            {analysis ? `Root-cause analysis ${analysis.id}` : 'Root-cause analysis'}
          </Typography.Title>
        </header>

        {analysisId === null ? (
          <Alert
            showIcon
            title="Invalid analysis ID"
            description="The URL must contain a positive integer analysis ID."
            type="error"
          />
        ) : detailQuery.isPending ? (
          <Skeleton active paragraph={{ rows: 10 }} />
        ) : detailQuery.isError ? (
          <Alert
            action={
              <Button onClick={() => void detailQuery.refetch()}>
                Retry
              </Button>
            }
            description={normalizeApiError(detailQuery.error).message}
            showIcon
            title="Unable to load root-cause analysis"
            type="error"
          />
        ) : analysis && assessment ? (
          <>
            <Descriptions bordered column={1} size="small">
              <Descriptions.Item label="Problem statement">
                {analysis.problem_statement}
              </Descriptions.Item>
              <Descriptions.Item label="Status">
                <Tag>{analysis.status.replaceAll('_', ' ')}</Tag>
              </Descriptions.Item>
              <Descriptions.Item label="Review status">
                <Tag>{analysis.review_status}</Tag>
              </Descriptions.Item>
              <Descriptions.Item label="Target">
                {analysis.cluster_id !== null
                  ? `Cluster ${analysis.cluster_id}`
                  : `Record ${analysis.source_record_id}`}
              </Descriptions.Item>
              <Descriptions.Item label="Model / prompt">
                {analysis.model_name} / {analysis.prompt_version}
              </Descriptions.Item>
              <Descriptions.Item label="Generated">
                {new Date(analysis.generated_at).toLocaleString()}
              </Descriptions.Item>
              <Descriptions.Item label="Approved">
                {analysis.approved_at
                  ? new Date(analysis.approved_at).toLocaleString()
                  : 'Not approved'}
              </Descriptions.Item>
            </Descriptions>

            <AssessmentDisplay analysis={analysis} assessment={assessment} />

            {analysis.review_status === 'pending' &&
              analysis.status === 'pending_review' &&
              !canReview && (
                <Alert
                  showIcon
                  title="Review actions unavailable"
                  description="The analysis response does not contain verified sufficient evidence and causal paths required before review."
                  type="warning"
                />
              )}

            {canReview && (
              <Card title="Human review">
                <Form form={reviewForm} layout="vertical">
                  <Form.Item
                    label="Reviewer"
                    name="reviewer"
                    rules={[{ required: true, whitespace: true }]}
                  >
                    <Input maxLength={255} />
                  </Form.Item>
                  <Form.Item label="Review note" name="note">
                    <Input.TextArea rows={2} />
                  </Form.Item>
                  <Space>
                    <Button
                      loading={reviewMutation.isPending}
                      onClick={() => submitReview('approved')}
                      type="primary"
                    >
                      Approve
                    </Button>
                    <Button
                      danger
                      loading={reviewMutation.isPending}
                      onClick={() => submitReview('rejected')}
                    >
                      Reject
                    </Button>
                  </Space>
                  {reviewMutation.isError && (
                    <Alert
                      description={normalizeApiError(reviewMutation.error).message}
                      showIcon
                      style={{ marginTop: 16 }}
                      title="Review could not be submitted"
                      type="error"
                    />
                  )}
                  {reviewMutation.data && (
                    <Alert
                      description={`Review status: ${reviewMutation.data.review_status}`}
                      showIcon
                      style={{ marginTop: 16 }}
                      title="Review submitted"
                      type="success"
                    />
                  )}
                </Form>
              </Card>
            )}
          </>
        ) : null}
      </Space>
    </main>
  )
}
