<script setup lang="ts">
import { ExternalLink, FolderHeart, Heart, Images, Plus, Trash2 } from '@lucide/vue'
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { computed, ref, useTemplateRef, watch } from 'vue'
import { useRouter } from 'vue-router'
import { toast } from 'vue-sonner'

import { usePreference } from '@/app/usePreference'
import CreateGroupDialog from '@/components/CreateGroupDialog.vue'
import { notifyFavoriteUpdate, replaceFavoriteState } from '@/features/favorites'
import { bulkUpdateArtworkGroups, createGroupAndAddArtwork, listGroups } from '@/features/groups'
import {
  groupQueryKeys,
  invalidateArtworkData,
  invalidateArtworkGroupData,
  removeArtworkData,
  updateArtworkDetail,
} from '@/features/library'
import { errorMessage } from '@/shared/errors'
import type { KeyboardShortcut } from '@/shared/useKeyboardShortcuts'
import { useMasonry } from '@/shared/useMasonry'
import { Button } from '@ui/button'
import { Card } from '@ui/card'
import { Checkbox } from '@ui/checkbox'
import { ConfirmDialog } from '@ui/confirm-dialog'
import { ManagedImage } from '@ui/image'
import { LightboxGallery, type LightboxItem } from '@ui/lightbox-gallery'
import { Popover } from '@ui/popover'

import {
  type ArtworkDetail,
  artworkMediaUrl,
  artworkOriginalUrl,
  artworkTypeLabel,
  deleteArtworks,
} from './feature'

const props = withDefaults(
  defineProps<{ artwork: ArtworkDetail; lightboxShortcuts?: readonly KeyboardShortcut[] }>(),
  { lightboxShortcuts: () => [] },
)

const router = useRouter()
const queryClient = useQueryClient()
const imageWidth = usePreference('artworkDetail.masonryImageWidth')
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
  mutationFn: (request: { localArtworkId: number; groupId: number; selected: boolean }) =>
    bulkUpdateArtworkGroups(
      [request.localArtworkId],
      request.selected ? [request.groupId] : [],
      request.selected ? [] : [request.groupId],
    ),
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

const pages = computed(() => {
  const { artworkType, images, localArtworkId, title } = props.artwork
  if (artworkType === 'ugoira') return []

  return images
    .filter((image) => image.role === 'page' && image.pageIndex !== null)
    .sort((left, right) => (left.pageIndex ?? 0) - (right.pageIndex ?? 0))
    .map(({ pageIndex, width, height }, index) => {
      const src = artworkMediaUrl(localArtworkId, artworkType, pageIndex ?? 0)
      return {
        key: src,
        src,
        alt: images.length > 1 ? `${title} 第 ${String(index + 1)} 页` : title,
        aspectRatio: width && height ? width / height : 1,
      }
    })
})
const lightboxItems = computed<LightboxItem[]>(() => {
  const { artworkType, localArtworkId, title } = props.artwork
  if (artworkType !== 'ugoira') return pages.value
  const src = artworkMediaUrl(localArtworkId, artworkType, 0)
  return [{ key: src, src, alt: title }]
})

const viewport = useTemplateRef<HTMLElement>('viewport')
const content = useTemplateRef<HTMLElement>('content')
const { renderedItems, totalHeight } = useMasonry(content, pages, imageWidth, {
  viewport,
  overscan: 2,
  centerWhenSparse: true,
})

watch(
  () => props.artwork.localArtworkId,
  () => {
    groupsOpen.value = false
    createGroupOpen.value = false
  },
)

function toggleFavorite(): void {
  favoriteMutation.mutate({
    localArtworkId: props.artwork.localArtworkId,
    isFavorite: !props.artwork.isFavorite,
  })
}

function changeGroup(groupId: number, selected: boolean): void {
  groupMutation.mutate({
    localArtworkId: props.artwork.localArtworkId,
    groupId,
    selected,
  })
}

function openCreateGroup(): void {
  groupsOpen.value = false
  createGroupOpen.value = true
}

function createAndAddGroup(name: string): void {
  createAndAddGroupMutation.mutate({
    localArtworkId: props.artwork.localArtworkId,
    name,
  })
}
</script>

<template>
  <Card as="section" class="overflow-hidden">
    <LightboxGallery v-slot="{ open }" :items="lightboxItems" :shortcuts="lightboxShortcuts">
      <div
        v-if="pages.length > 1"
        ref="viewport"
        :key="artwork.localArtworkId"
        class="max-h-240 scrollbar-none overflow-y-auto overscroll-y-auto bg-muted/40"
      >
        <div
          ref="content"
          class="relative"
          :style="{ height: `${String(totalHeight)}px`, overflowAnchor: 'none' }"
        >
          <Button
            v-for="{ item: page, style } in renderedItems"
            :key="page.key"
            variant="blank"
            class="absolute top-0 left-0 block overflow-hidden bg-muted"
            :style="style"
            @click="open(page.key)"
          >
            <ManagedImage class="block size-full object-contain" :src="page.src" :alt="page.alt" />
          </Button>
        </div>
      </div>
      <div v-else class="h-80 bg-muted/40 sm:h-120">
        <button
          type="button"
          class="flex size-full items-center justify-center p-2 sm:p-4"
          @click="open()"
        >
          <img
            class="block h-auto max-h-full w-auto max-w-full object-contain"
            :src="lightboxItems[0]?.src"
            :alt="artwork.title"
            decoding="async"
          />
        </button>
      </div>
    </LightboxGallery>

    <div class="flex flex-wrap items-center justify-between gap-3 border-t p-3 sm:p-4">
      <div class="flex items-center gap-2 text-sm text-muted-foreground">
        <Images :size="17" />
        <span v-if="artwork.artworkType === 'ugoira'">
          {{ artwork.ugoiraFrames.length }} 帧 · 自动循环播放
        </span>
        <span v-else>
          共 {{ artwork.pageCount }} 页 ·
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
