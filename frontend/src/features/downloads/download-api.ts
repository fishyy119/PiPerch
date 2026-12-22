import { z } from 'zod'

import { api } from '@/shared/http'

import { artworkSourceSchema, type DownloadReference } from '../artworks/artwork-source'

const jobStateSchema = z.enum([
  'queued',
  'running',
  'succeeded',
  'partiallySucceeded',
  'failed',
  'cancelled',
])

const countsSchema = z.object({
  queued: z.number().int(),
  running: z.number().int(),
  skipped: z.number().int(),
  succeeded: z.number().int(),
  failed: z.number().int(),
  cancelled: z.number().int(),
})

export const downloadJobSchema = z.object({
  jobId: z.string(),
  sourceLabel: z.string(),
  state: jobStateSchema,
  createdAt: z.string(),
  startedAt: z.string().nullable(),
  finishedAt: z.string().nullable(),
  errorSummary: z.string().nullable(),
  counts: countsSchema,
})
export type DownloadJob = z.infer<typeof downloadJobSchema>

const downloadItemSchema = z.object({
  itemId: z.number().int(),
  source: artworkSourceSchema,
  remoteId: z.number().int(),
  state: z.enum(['queued', 'running', 'skipped', 'succeeded', 'failed', 'cancelled']),
  attempts: z.number().int(),
  error: z.string().nullable(),
})

const downloadJobDetailSchema = downloadJobSchema.extend({
  items: z.array(downloadItemSchema),
})
export type DownloadJobDetail = z.infer<typeof downloadJobDetailSchema>

const jobPageSchema = z.object({
  items: z.array(downloadJobSchema),
  page: z.number().int(),
  size: z.number().int(),
  totalElements: z.number().int(),
  totalPages: z.number().int(),
})
export type DownloadJobPage = z.infer<typeof jobPageSchema>

export type DownloadBatch =
  | { source: 'pixiv'; references: readonly Extract<DownloadReference, { source: 'pixiv' }>[] }
  | { source: 'fanbox'; references: readonly Extract<DownloadReference, { source: 'fanbox' }>[] }

export async function createDownloadJob(
  batch: DownloadBatch,
  sourceLabel: string,
): Promise<{ jobId: string }> {
  const schema = z.object({ jobId: z.string() })
  return schema.parse(
    await api.post<unknown>('/api/download-jobs', {
      artworkIds: batch.references.map((item) => item.remoteId),
      sourceLabel,
      source: batch.source,
      ...(batch.source === 'fanbox'
        ? {
            authorIds: Object.fromEntries(
              batch.references.map((item) => [item.remoteId, item.authorId]),
            ),
          }
        : {}),
    }),
  )
}

export async function listDownloadJobs(): Promise<DownloadJobPage> {
  return jobPageSchema.parse(await api.get<unknown>('/api/download-jobs?size=100'))
}

export async function getDownloadJob(jobId: string): Promise<DownloadJobDetail> {
  return downloadJobDetailSchema.parse(
    await api.get<unknown>(`/api/download-jobs/${encodeURIComponent(jobId)}`),
  )
}

export async function cancelDownloadJob(jobId: string): Promise<void> {
  await api.post<undefined>(`/api/download-jobs/${encodeURIComponent(jobId)}/cancel`)
}

export async function retryDownloadJob(jobId: string): Promise<void> {
  await api.post<undefined>(`/api/download-jobs/${encodeURIComponent(jobId)}/retry`)
}
