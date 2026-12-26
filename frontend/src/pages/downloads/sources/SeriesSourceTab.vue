<script setup lang="ts">
import { Search } from '@lucide/vue'
import { ref } from 'vue'

import { errorMessage } from '@/shared/errors'
import { Button } from '@ui/button'
import { Input } from '@ui/input'

import DiscoverySourceLayout from '../DiscoverySourceLayout.vue'
import { useDiscoveryPagination } from './useDiscoveryPagination'

const sourceInput = ref('')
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
} = useDiscoveryPagination(() => {
  const seriesId = Number(sourceInput.value.trim())
  if (!Number.isSafeInteger(seriesId) || seriesId <= 0) {
    throw new Error('请输入有效的正整数 ID。')
  }
  return { sourceType: 'series', seriesId }
})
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
        <Input v-model="sourceInput" class="flex-1" placeholder="插画系列 ID" />
        <Button type="submit" class="sm:self-start" :disabled="pending">
          <Search :size="18" />
          {{ pending ? '加载中…' : '预览' }}
        </Button>
      </form>
      <p v-if="error" class="mt-3 text-sm text-destructive">
        {{ errorMessage(error) }}
      </p>
    </template>
  </DiscoverySourceLayout>
</template>
