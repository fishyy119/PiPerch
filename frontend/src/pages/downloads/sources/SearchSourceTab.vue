<script setup lang="ts">
import { Search } from '@lucide/vue'
import { computed, ref } from 'vue'

import { errorMessage } from '@/shared/errors'
import { Autocomplete } from '@ui/autocomplete'
import { Button } from '@ui/button'

import DiscoverySourceLayout from '../DiscoverySourceLayout.vue'
import { useInputHistory } from '../feature'
import { useDiscoveryPagination } from './useDiscoveryPagination'

const keywordInput = ref('')
const keyword = computed(() => keywordInput.value.trim())
const historyOpen = ref(false)
const {
  items: keywordHistory,
  record: recordKeyword,
  remove: removeKeyword,
} = useInputHistory('download-search')
const {
  candidates,
  page,
  nextPage,
  totalPages,
  emptyMessage,
  pending,
  error,
  startPreview,
  loadPage,
} = useDiscoveryPagination(() => ({ sourceType: 'search', keyword: keyword.value }), {
  initial: '请输入搜索内容。',
  loading: '正在搜索作品…',
  failed: '搜索失败，请重试。',
  empty: '这一页没有找到匹配的作品。',
})

function search(): void {
  if (!keyword.value || pending.value) return
  historyOpen.value = false
  recordKeyword(keyword.value)
  startPreview()
}
</script>

<template>
  <DiscoverySourceLayout
    :candidates="candidates"
    :page="page"
    :next-page="nextPage"
    :total-pages="totalPages"
    :pending="pending"
    :empty-message="emptyMessage"
    @load-page="loadPage"
  >
    <template #source>
      <form class="flex flex-col gap-3 sm:flex-row" @submit.prevent="search">
        <Autocomplete
          v-model="keywordInput"
          v-model:open="historyOpen"
          :options="keywordHistory"
          class="flex-1"
          placeholder="输入搜索内容"
          @remove="removeKeyword"
        />
        <Button type="submit" class="sm:self-start" :disabled="!keyword || pending">
          <Search :size="18" />
          {{ pending ? '搜索中…' : '搜索' }}
        </Button>
      </form>
      <p v-if="error" class="mt-3 text-sm text-destructive">
        {{ errorMessage(error) }}
      </p>
    </template>
  </DiscoverySourceLayout>
</template>
