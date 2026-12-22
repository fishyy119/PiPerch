import { useMutation, type UseMutationReturnType } from '@tanstack/vue-query'
import { type Ref, ref } from 'vue'

import {
  discover,
  type DiscoveryItem,
  type DiscoveryRequest,
  type DiscoveryResponse,
} from '@/features/discover'

import { useDownloadSelection } from '../feature'

interface DiscoveryPagination {
  candidates: Ref<DiscoveryItem[]>
  page: Ref<number>
  nextPage: Ref<number | null>
  totalPages: Ref<number | null>
  emptyMessage: Ref<string>
  mutation: UseMutationReturnType<DiscoveryResponse, Error, number, unknown>
  loadPage: (targetPage: number) => void
  reset: () => void
}

export function useDiscoveryPagination(
  makeRequest: (page: number) => DiscoveryRequest,
  emptyResultsMessage = '这一页没有找到候选作品。',
): DiscoveryPagination {
  const selection = useDownloadSelection()
  const candidates = ref<DiscoveryItem[]>([])
  const page = ref(0)
  const nextPage = ref<number | null>(null)
  const totalPages = ref<number | null>(null)
  const emptyMessage = ref('请先输入来源并预览。')

  const mutation = useMutation({
    mutationFn: async (targetPage: number) => discover(makeRequest(targetPage)),
    onSuccess: (result) => {
      candidates.value = result.items
      selection.cacheItems(result.items)
      page.value = result.page
      nextPage.value = result.nextPage
      totalPages.value = result.totalPages
      emptyMessage.value = result.items.length === 0 ? emptyResultsMessage : ''
    },
  })

  function loadPage(targetPage: number): void {
    mutation.mutate(targetPage)
  }

  function reset(): void {
    candidates.value = []
    page.value = 0
    nextPage.value = null
    totalPages.value = null
    emptyMessage.value = '请先输入来源并预览。'
    mutation.reset()
  }

  return { candidates, page, nextPage, totalPages, emptyMessage, mutation, loadPage, reset }
}
