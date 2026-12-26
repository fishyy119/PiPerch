import { keepPreviousData, skipToken, useQuery, useQueryClient } from '@tanstack/vue-query'
import type { DistributedOmit } from 'type-fest'
import { computed, onScopeDispose, type Ref, ref, shallowRef, useId, watch } from 'vue'

import {
  discover,
  type DiscoveryItem,
  type DiscoveryRequest,
  type DiscoveryResponse,
} from '@/features/discover'

import { useDownloadSelection } from '../feature'

type DiscoverySource = DistributedOmit<DiscoveryRequest, 'page'>

interface DiscoveryMessages {
  initial?: string
  loading?: string
  failed?: string
  empty?: string
}

interface DiscoveryPagination<Source> {
  submittedSource: Readonly<Ref<Source | undefined>>
  candidates: Ref<DiscoveryItem[]>
  page: Ref<number>
  nextPage: Ref<number | null>
  totalPages: Ref<number | null>
  emptyMessage: Ref<string>
  pending: Ref<boolean>
  error: Ref<unknown>
  failures: Ref<DiscoveryResponse['failures']>
  startPreview: (targetPage?: number) => void
  loadPage: (targetPage: number) => void
}

export function useDiscoveryPagination<Source extends DiscoverySource>(
  readSource: () => Source,
  messages: DiscoveryMessages = {},
): DiscoveryPagination<Source> {
  const selection = useDownloadSelection()
  const queryClient = useQueryClient()
  const previewKey = ['download-discovery', useId()] as const
  const submittedSource = shallowRef<Source>()
  const targetPage = ref(0)
  const previousPage = ref<number>()
  const error = shallowRef<unknown>(null)

  async function fetchPage(current: DiscoveryRequest): Promise<DiscoveryResponse> {
    const result = await discover(current)
    selection.cacheItems(result.items)
    return result
  }

  const query = useQuery(() => {
    const source = submittedSource.value
    const page = targetPage.value
    const changingPage = previousPage.value !== undefined && page !== previousPage.value
    return {
      queryKey: [...previewKey, source, page],
      queryFn: source ? () => fetchPage({ ...source, page }) : skipToken,
      // 只在同一次预览内翻页时保留原页。
      ...(changingPage ? { placeholderData: keepPreviousData } : {}),
      // 部分作品加载失败时，主动翻回该页可重试，出错回退时直接恢复原页。
      staleTime: ({ state }) =>
        changingPage && state.data?.failures.length ? 0 : Number.POSITIVE_INFINITY,
      gcTime: Number.POSITIVE_INFINITY,
      refetchOnWindowFocus: false,
      refetchOnReconnect: false,
      retry: false,
    }
  })

  // 回退后查询会切回成功状态，保留本次翻页的错误提示。
  watch([query.error, query.isFetching], ([reason, fetching]) => {
    if (fetching || reason === null) return
    error.value = reason
    if (previousPage.value !== undefined) targetPage.value = previousPage.value
  })

  const emptyMessage = computed(() => {
    if (query.data.value) return messages.empty ?? '这一页没有找到候选作品。'
    if (query.isFetching.value) return messages.loading ?? '正在加载作品…'
    if (error.value) return messages.failed ?? '加载失败，请重试。'
    return messages.initial ?? '请先输入来源并预览。'
  })

  function loadPage(page: number): void {
    if (query.isFetching.value || !query.data.value) return
    previousPage.value = query.data.value.page
    error.value = null
    targetPage.value = page
  }

  function clearPreview(): void {
    queryClient.removeQueries({ queryKey: previewKey })
  }

  function startPreview(page = 0): void {
    if (query.isFetching.value) return
    clearPreview()
    previousPage.value = undefined
    targetPage.value = page
    try {
      submittedSource.value = readSource()
      error.value = null
    } catch (reason) {
      submittedSource.value = undefined
      error.value = reason
    }
  }

  onScopeDispose(clearPreview)

  return {
    submittedSource,
    candidates: computed(() => query.data.value?.items ?? []),
    page: computed(() => query.data.value?.page ?? 0),
    nextPage: computed(() => query.data.value?.nextPage ?? null),
    totalPages: computed(() => query.data.value?.totalPages ?? null),
    emptyMessage,
    pending: query.isFetching,
    error,
    failures: computed(() => query.data.value?.failures ?? []),
    startPreview,
    loadPage,
  }
}
