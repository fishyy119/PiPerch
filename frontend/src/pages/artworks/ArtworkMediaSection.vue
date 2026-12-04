<script setup lang="ts">
import {
  ChevronDown,
  ChevronUp,
  ExternalLink,
  FolderHeart,
  Heart,
  Images,
  Plus,
  Trash2,
} from '@lucide/vue'
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { computed, ref, watch } from 'vue'
import { useRouter } from 'vue-router'
import { toast } from 'vue-sonner'

import { artworkMediaUrl, artworkTypeLabel } from '@/features/artworks/artwork'
import { artworkOriginalUrl } from '@/features/artworks/artwork-source'
import { type ArtworkDetail, deleteArtworks } from '@/features/artworks/artworks-api'
import { notifyFavoriteUpdate } from '@/features/favorites/favorite-feedback'
import { replaceFavoriteState } from '@/features/favorites/favorites-api'
import { createGroupAndAddArtwork } from '@/features/groups/group-actions'
import { listGroups, replaceArtworkGroups } from '@/features/groups/groups-api'
import {
  groupQueryKeys,
  invalidateArtworkData,
  invalidateArtworkGroupData,
  removeArtworkData,
  updateArtworkDetail,
} from '@/features/library/library-query-cache'
import CreateGroupDialog from '@/shared/components/groups/CreateGroupDialog.vue'
import { errorMessage } from '@/shared/errors'
import { type KeyboardShortcut, useKeyboardShortcuts } from '@/shared/lib/useKeyboardShortcuts'
import { Button } from '@ui/button'
import { Card } from '@ui/card'
import { Checkbox } from '@ui/checkbox'
import { ConfirmDialog } from '@ui/confirm-dialog'
import { LightboxGallery, type LightboxItem } from '@ui/lightbox-gallery'
import { Popover } from '@ui/popover'

const PAGE_SELECTOR_ITEM_SIZE_PX = 80
const PAGE_SELECTOR_GAP_PX = 8

const props = withDefaults(
  defineProps<{ artwork: ArtworkDetail; lightboxShortcuts?: readonly KeyboardShortcut[] }>(),
  { lightboxShortcuts: () => [] },
)

const router = useRouter()
const queryClient = useQueryClient()
const selectedMediaKey = ref<string | null>(null)
const pageSelectorExpanded = ref(false)
const pageSelectorGrid = ref<HTMLElement | null>(null)
const pageSelectorColumns = ref(Number.POSITIVE_INFINITY)
const deleteOpen = ref(false)
const groupsOpen = ref(false)
const createGroupOpen = ref(false)

const groupsQuery = useQuery({
  queryKey: groupQueryKeys.list(),
  queryFn: listGroups,
})

const deleteMutation = useMutation({
  mutationFn: () =>
    deleteArtworks({ mode: 'single', localArtworkId: props.artwork.localArtworkId }),
  onSuccess: async () => {
    const localArtworkId = props.artwork.localArtworkId
    deleteOpen.value = false
    router.back()
    removeArtworkData(queryClient, localArtworkId)
    await invalidateArtworkGroupData(queryClient)
  },
  onError: (error) => {
    toast.error('永久删除作品失败', { description: errorMessage(error) })
  },
})

const favoriteMutation = useMutation({
  mutationFn: (request: { localArtworkId: number; isFavorite: boolean }) =>
    replaceFavoriteState(request.localArtworkId, request.isFavorite),
  onSuccess: async (favoriteState) => {
    updateArtworkDetail(queryClient, favoriteState.localArtworkId, (artwork) => ({
      ...artwork,
      isFavorite: favoriteState.isFavorite,
    }))
    await invalidateArtworkData(queryClient)
    notifyFavoriteUpdate(favoriteState, props.artwork.source)
  },
  onError: (error) => {
    toast.error('更新收藏失败', { description: errorMessage(error) })
  },
})

const groupMutation = useMutation({
  mutationFn: (request: { localArtworkId: number; groupIds: number[]; selected: boolean }) =>
    replaceArtworkGroups(request.localArtworkId, request.groupIds),
  onSuccess: async (_, request) => {
    await invalidateArtworkGroupData(queryClient)
    toast.success(request.selected ? '已添加到本地分组' : '已从本地分组移除')
  },
  onError: (error) => {
    toast.error('修改本地分组失败', { description: errorMessage(error) })
  },
})

const createAndAddGroupMutation = useMutation({
  mutationFn: createGroupAndAddArtwork,
  onSuccess: async () => {
    createGroupOpen.value = false
    await invalidateArtworkGroupData(queryClient)
    toast.success('已创建本地分组并添加作品')
  },
  onError: async (error) => {
    await invalidateArtworkGroupData(queryClient)
    toast.error('添加到新分组失败', { description: errorMessage(error) })
  },
})

const pageIndexes = computed(() =>
  props.artwork.images
    .filter((image) => image.role === 'page')
    .map((image) => image.pageIndex)
    .filter((page): page is number => page !== null)
    .sort((left, right) => left - right),
)
const currentPage = computed(
  () =>
    pageIndexes.value.find((page) => mediaUrl(page) === selectedMediaKey.value) ??
    pageIndexes.value[0] ??
    null,
)
const previewUrl = computed(() => {
  if (props.artwork.artworkType !== 'ugoira' && currentPage.value === null) return ''
  return mediaUrl(currentPage.value ?? 0)
})
const lightboxItems = computed<LightboxItem[]>(() => {
  if (props.artwork.artworkType === 'ugoira') {
    return [{ key: previewUrl.value, src: previewUrl.value, alt: props.artwork.title }]
  }
  return pageIndexes.value.map((page, index) => ({
    key: mediaUrl(page),
    src: mediaUrl(page),
    alt:
      pageIndexes.value.length > 1
        ? `${props.artwork.title} 第 ${String(index + 1)} 页`
        : props.artwork.title,
  }))
})
const visiblePageIndexes = computed(() =>
  pageSelectorExpanded.value
    ? pageIndexes.value
    : pageIndexes.value.slice(0, pageSelectorColumns.value),
)
const pageSelectorCanExpand = computed(
  () =>
    Number.isFinite(pageSelectorColumns.value) &&
    pageIndexes.value.length > pageSelectorColumns.value,
)

watch(
  () => props.artwork.localArtworkId,
  () => {
    selectedMediaKey.value = null
    pageSelectorExpanded.value = false
    groupsOpen.value = false
    createGroupOpen.value = false
  },
)

watch(
  pageSelectorGrid,
  (element, _previous, onCleanup) => {
    if (element === null) return

    const updateColumns = (width: number) => {
      if (width <= 0) return
      pageSelectorColumns.value = Math.max(
        1,
        Math.floor(
          (width + PAGE_SELECTOR_GAP_PX) / (PAGE_SELECTOR_ITEM_SIZE_PX + PAGE_SELECTOR_GAP_PX),
        ),
      )
    }
    updateColumns(element.clientWidth)

    const observer = new ResizeObserver((entries) => {
      const entry = entries[0]
      if (entry !== undefined) updateColumns(entry.contentRect.width)
    })
    observer.observe(element)
    onCleanup(() => observer.disconnect())
  },
  { flush: 'post' },
)

function mediaUrl(page: number) {
  return artworkMediaUrl(props.artwork.localArtworkId, props.artwork.artworkType, page)
}

function mediaThumbnailUrl(page: number) {
  return `${mediaUrl(page)}/thumbnail`
}

function selectAdjacentPage(offset: -1 | 1) {
  if (props.artwork.artworkType === 'ugoira') return

  const currentIndex = pageIndexes.value.indexOf(currentPage.value ?? -1)
  const nextPage = pageIndexes.value[currentIndex + offset]
  if (nextPage !== undefined) selectedMediaKey.value = mediaUrl(nextPage)
}

function toggleFavorite() {
  favoriteMutation.mutate({
    localArtworkId: props.artwork.localArtworkId,
    isFavorite: !props.artwork.isFavorite,
  })
}

function changeGroup(groupId: number, selected: boolean) {
  groupMutation.mutate({
    localArtworkId: props.artwork.localArtworkId,
    groupIds: selected
      ? [...new Set([...props.artwork.groupIds, groupId])]
      : props.artwork.groupIds.filter((currentGroupId) => currentGroupId !== groupId),
    selected,
  })
}

function openCreateGroup() {
  groupsOpen.value = false
  createGroupOpen.value = true
}

function createAndAddGroup(name: string) {
  createAndAddGroupMutation.mutate({
    localArtworkId: props.artwork.localArtworkId,
    name,
    groupIds: props.artwork.groupIds,
  })
}

useKeyboardShortcuts(() =>
  props.artwork.artworkType === 'ugoira' || pageIndexes.value.length <= 1
    ? []
    : [
        { key: 'ArrowLeft', action: () => selectAdjacentPage(-1) },
        { key: 'ArrowRight', action: () => selectAdjacentPage(1) },
      ],
)
</script>

<template>
  <Card as="section" class="overflow-hidden">
    <LightboxGallery
      v-slot="{ open }"
      v-model:active-key="selectedMediaKey"
      :items="lightboxItems"
      :shortcuts="lightboxShortcuts"
    >
      <div class="h-80 bg-muted/40 sm:h-120">
        <button
          type="button"
          class="flex size-full items-center justify-center p-2 sm:p-4"
          @click="open()"
        >
          <img
            class="block h-auto max-h-full w-auto max-w-full object-contain"
            :src="previewUrl"
            :alt="artwork.title"
            decoding="async"
          />
        </button>
      </div>
    </LightboxGallery>

    <div v-if="artwork.artworkType !== 'ugoira' && pageIndexes.length > 1" class="border-t p-3">
      <div
        ref="pageSelectorGrid"
        class="grid grid-cols-[repeat(auto-fill,5rem)] justify-between gap-2"
      >
        <button
          v-for="page in visiblePageIndexes"
          :key="page"
          type="button"
          class="relative size-20 overflow-hidden rounded-lg bg-muted ring-primary transition"
          :class="currentPage === page ? 'ring-2' : 'opacity-65 hover:opacity-100'"
          @click="selectedMediaKey = mediaUrl(page)"
        >
          <img
            class="size-full object-cover"
            :src="mediaThumbnailUrl(page)"
            alt=""
            loading="lazy"
            decoding="async"
          />
          <span
            class="absolute right-1 bottom-1 rounded bg-foreground/65 px-1.5 text-xs text-background dark:bg-background/65 dark:text-foreground"
          >
            {{ page + 1 }}
          </span>
        </button>
      </div>
      <div v-if="pageSelectorCanExpand" class="mt-2 flex justify-center">
        <Button variant="ghost" size="small" @click="pageSelectorExpanded = !pageSelectorExpanded">
          <ChevronUp v-if="pageSelectorExpanded" :size="15" />
          <ChevronDown v-else :size="15" />
          {{ pageSelectorExpanded ? '收起' : '展开全部' }}
        </Button>
      </div>
    </div>

    <div class="flex flex-wrap items-center justify-between gap-3 border-t p-3 sm:p-4">
      <div class="flex items-center gap-2 text-sm text-muted-foreground">
        <Images :size="17" />
        <span v-if="artwork.artworkType === 'ugoira'">
          {{ artwork.ugoiraFrames.length }} 帧 · 自动循环播放
        </span>
        <span v-else>
          第 {{ (currentPage ?? 0) + 1 }} / {{ artwork.pageCount }} 页 ·
          {{ artworkTypeLabel(artwork.artworkType) }}
        </span>
      </div>
      <div class="flex flex-wrap gap-2">
        <Button
          :variant="artwork.isFavorite ? 'secondary' : 'primary'"
          :disabled="
            favoriteMutation.isPending.value ||
            groupMutation.isPending.value ||
            createAndAddGroupMutation.isPending.value
          "
          @click="toggleFavorite"
        >
          <Heart :size="16" :fill="artwork.isFavorite ? 'currentColor' : 'none'" />
          {{ artwork.isFavorite ? '取消收藏' : '收藏' }}
        </Button>
        <Popover
          v-model:open="groupsOpen"
          side="left"
          align="end"
          content-class="flex max-h-[max(80vh,18rem)] flex-col p-2"
          prioritize-position
        >
          <template #trigger>
            <Button
              variant="secondary"
              :disabled="
                favoriteMutation.isPending.value ||
                groupMutation.isPending.value ||
                createAndAddGroupMutation.isPending.value
              "
            >
              <FolderHeart :size="16" />分组管理
            </Button>
          </template>

          <div class="min-h-0 overflow-y-auto overscroll-contain">
            <button
              type="button"
              class="flex w-full cursor-pointer items-center gap-2 rounded-lg px-2 py-2 text-left hover:bg-accent disabled:cursor-not-allowed disabled:opacity-50"
              :disabled="createAndAddGroupMutation.isPending.value"
              @click="openCreateGroup"
            >
              <Plus :size="17" class="text-primary" />
              <span class="truncate text-sm">新增分组</span>
            </button>
            <div class="my-1 h-px bg-border" />
            <p v-if="groupsQuery.isPending.value" class="px-2 py-3 text-sm text-muted-foreground">
              正在读取本地分组…
            </p>
            <p v-else-if="groupsQuery.error.value" class="px-2 py-3 text-sm text-destructive">
              {{ groupsQuery.error.value.message }}
            </p>
            <template v-else-if="groupsQuery.data.value?.length">
              <button
                v-for="group in groupsQuery.data.value"
                :key="group.groupId"
                type="button"
                :title="group.description || undefined"
                class="flex w-full cursor-pointer items-center gap-2 rounded-lg px-2 py-2 text-left hover:bg-accent disabled:cursor-not-allowed disabled:opacity-50"
                :disabled="groupMutation.isPending.value"
                @click="changeGroup(group.groupId, !artwork.groupIds.includes(group.groupId))"
              >
                <Checkbox
                  class="pointer-events-none"
                  :model-value="artwork.groupIds.includes(group.groupId)"
                  :disabled="groupMutation.isPending.value"
                />
                <span class="truncate text-sm">{{ group.name }}</span>
              </button>
            </template>
            <p v-else class="px-2 py-3 text-sm text-muted-foreground">还没有本地分组。</p>
          </div>
        </Popover>
        <Button
          as="a"
          variant="secondary"
          :href="artworkOriginalUrl(artwork)"
          target="_blank"
          rel="noreferrer"
        >
          <ExternalLink :size="16" />打开 {{ artwork.source === 'fanbox' ? 'FANBOX' : 'Pixiv' }}
        </Button>
        <Button
          variant="danger"
          :disabled="artwork.isFavorite"
          :title="artwork.isFavorite ? '收藏作品不可删除，请先取消收藏' : undefined"
          @click="deleteOpen = true"
        >
          <Trash2 :size="16" />永久删除
        </Button>
      </div>
    </div>
  </Card>

  <CreateGroupDialog
    :open="createGroupOpen"
    description="创建分组后会将当前作品加入该本地分组，不影响收藏状态。"
    :busy="createAndAddGroupMutation.isPending.value"
    @close="createGroupOpen = false"
    @save="createAndAddGroup"
  />

  <ConfirmDialog
    :open="deleteOpen"
    title="永久删除作品"
    description="作品记录和本地文件将被永久删除，此操作无法撤销。"
    confirm-text="永久删除"
    :busy="deleteMutation.isPending.value"
    @close="deleteOpen = false"
    @confirm="deleteMutation.mutate()"
  />
</template>
