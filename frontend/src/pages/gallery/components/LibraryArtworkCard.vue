<script setup lang="ts">
import { Heart } from '@lucide/vue'
import { useMutation, useQueryClient } from '@tanstack/vue-query'
import { computed, ref } from 'vue'

import { usePreference } from '@/app/usePreference'
import ArtworkCard, { type ArtworkCardTarget } from '@/components/artworks/ArtworkCard.vue'
import LibraryArtworkContextMenu from '@/components/artworks/LibraryArtworkContextMenu.vue'
import { artworkMediaUrl, type ArtworkSummary } from '@/features/artworks'
import { notifyFavoriteUpdate, replaceFavoriteState } from '@/features/favorites'
import { invalidateArtworkData } from '@/features/library'
import { errorMessage } from '@/shared/errors'
import { cn } from '@ui/cn'
import { toast } from '@ui/toast'

import {
  galleryNavigationRouteState,
  useGalleryFilters,
  useGallerySelectionStore,
} from '../feature'

const props = defineProps<{
  artwork: ArtworkSummary
  navigationArtworkIds: readonly number[]
}>()

const target = computed<ArtworkCardTarget>(() => ({
  kind: 'route',
  to: {
    path: `/artworks/${String(props.artwork.localArtworkId)}`,
    state: galleryNavigationRouteState(props.navigationArtworkIds),
  },
}))
const contextMenuOpen = ref(false)
const queryClient = useQueryClient()
const selection = useGallerySelectionStore()
const { update: updateFilters } = useGalleryFilters()
const showTitle = usePreference('gallery.showTitle')
const showAuthor = usePreference('gallery.showAuthor')
const showFavoriteIndicator = usePreference('gallery.showFavoriteIndicator')
const thumbnailUrl = computed(
  () => `/api/artworks/${String(props.artwork.localArtworkId)}/thumbnail`,
)
const favoriteMutation = useMutation({
  mutationFn: () => replaceFavoriteState(props.artwork.localArtworkId, !props.artwork.isFavorite),
  onSuccess: async (favoriteState) => {
    await invalidateArtworkData(queryClient)
    notifyFavoriteUpdate(favoriteState, props.artwork.source)
  },
  onError: (error) => {
    toast.error('更新收藏失败', { description: errorMessage(error) })
  },
})

function resolvePreviewUrl(pageIndex: number): string {
  return artworkMediaUrl(props.artwork.localArtworkId, props.artwork.artworkType, pageIndex)
}

function handleCardClick(event: MouseEvent): void {
  if (!selection.enabled) return
  if (
    event.target instanceof Element &&
    event.target.closest('[data-artwork-card-favorite]') !== null
  ) {
    return
  }

  event.preventDefault()
  event.stopPropagation()
  selection.toggleArtwork(props.artwork.localArtworkId)
}

function handleCardDragStart(event: DragEvent): void {
  // 避免原生图片或链接拖拽吞掉批量选择的点击事件。
  if (selection.enabled) event.preventDefault()
}
</script>

<template>
  <LibraryArtworkContextMenu v-model:open="contextMenuOpen" :artwork="artwork">
    <ArtworkCard
      :data-selection-id="artwork.localArtworkId"
      :title="artwork.title"
      :author-name="artwork.authorName"
      :page-count="artwork.pageCount"
      :thumbnail-url="thumbnailUrl"
      :target="target"
      :resolve-preview-url="resolvePreviewUrl"
      :selected="selection.isSelected(artwork.localArtworkId)"
      :show-title="showTitle"
      :show-author="showAuthor"
      :show-page-preview="!contextMenuOpen"
      @click.capture="handleCardClick"
      @dragstart.capture="handleCardDragStart"
    >
      <template v-if="selection.enabled || showFavoriteIndicator" #leading-action>
        <button
          type="button"
          data-artwork-card-favorite
          :class="
            cn(
              'absolute bottom-2 left-2 z-10 grid size-8 cursor-pointer place-items-center',
              'drop-shadow-sm transition hover:scale-110 focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring',
              'disabled:cursor-wait disabled:opacity-60',
              artwork.isFavorite ? 'text-foreground' : 'text-foreground/60 hover:text-foreground',
            )
          "
          :title="artwork.isFavorite ? '取消收藏' : '收藏'"
          :disabled="favoriteMutation.isPending.value"
          @click.prevent.stop="favoriteMutation.mutate()"
        >
          <Heart :size="28" :class="cn(artwork.isFavorite ? 'fill-destructive' : 'fill-card')" />
        </button>
      </template>

      <template #author="{ selected }">
        <button
          type="button"
          :class="
            cn(
              'block max-w-full cursor-pointer truncate text-left text-xs transition-colors',
              selected ? 'text-primary-foreground' : 'text-muted-foreground hover:text-primary',
              showTitle ? 'mt-0.5' : '',
            )
          "
          @click="updateFilters({ authorId: artwork.authorId })"
        >
          {{ artwork.authorName }}
        </button>
      </template>
    </ArtworkCard>
  </LibraryArtworkContextMenu>
</template>
