<script setup lang="ts">
import { Search } from '@lucide/vue'
import { ref } from 'vue'

import { errorMessage } from '@/shared/errors'
import { Button } from '@ui/button'
import { Textarea } from '@ui/textarea'

import DiscoverySourceLayout from '../DiscoverySourceLayout.vue'
import { useDownloadWorkspaceStore } from '../feature'
import { useDiscoveryPagination } from './useDiscoveryPagination'

const sourceInput = ref('')
const { takePreviewRequest } = useDownloadWorkspaceStore()
const {
  candidates,
  page,
  nextPage,
  totalPages,
  emptyMessage,
  failures,
  pending,
  error,
  startPreview,
  loadPage,
} = useDiscoveryPagination(() => {
  const inputs = sourceInput.value
    .trim()
    .split(/[\s,]+/u)
    .map((item) => item.trim())
    .filter(Boolean)
  if (inputs.length === 0) throw new Error('请输入至少一个作品 URL 或 ID。')
  return { sourceType: 'artwork', inputs }
})

const previewRequest = takePreviewRequest('artwork')
if (previewRequest?.sourceType === 'artwork') {
  sourceInput.value = previewRequest.inputs.join('\n')
  startPreview(previewRequest.page)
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
      <form class="flex flex-col gap-3 sm:flex-row" @submit.prevent="startPreview()">
        <Textarea
          v-model="sourceInput"
          class="flex-1 resize-y"
          placeholder="作品 URL 或 ID，每行一个"
        />
        <Button type="submit" class="sm:self-start" :disabled="pending">
          <Search :size="18" />
          {{ pending ? '加载中…' : '预览' }}
        </Button>
      </form>
      <p v-if="error" class="mt-3 text-sm text-destructive">
        {{ errorMessage(error) }}
      </p>
    </template>
    <template v-if="failures.length" #errors>
      <div class="p-4 text-sm">
        <p>以下 {{ failures.length }} 个作品未能加载：</p>
        <ul class="mt-2 space-y-1">
          <li v-for="failure in failures" :key="failure.remoteId" class="wrap-break-word">
            {{ failure.remoteId }}：<span class="text-destructive">{{ failure.message }}</span>
          </li>
        </ul>
      </div>
    </template>
  </DiscoverySourceLayout>
</template>
