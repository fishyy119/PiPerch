<script lang="ts">
import type { MasonryAnchor } from '@/shared/useMasonry'

// 所有图库视图共用最近一次浏览位置，按图片身份恢复。
let savedAnchor: MasonryAnchor | undefined
</script>

<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import { computed, onBeforeUnmount, useTemplateRef } from 'vue'
import { useRouter } from 'vue-router'

import { usePreference } from '@/app/usePreference'
import { artworkMediaUrl, type ArtworkSummary, listArtworkImages } from '@/features/artworks'
import { artworkQueryKeys } from '@/features/library'
import { useMasonry } from '@/shared/useMasonry'
import { type LightboxAction, LightboxGallery, type LightboxItem } from '@ui/lightbox-gallery'

import GalleryMasonryImage from '../components/GalleryMasonryImage.vue'
import { galleryMediaItems, galleryNavigationRouteState } from '../feature'

const props = defineProps<{
  artworks: readonly ArtworkSummary[]
}>()
const router = useRouter()
const artworkIds = computed(() => props.artworks.map((artwork) => artwork.localArtworkId))
const imagesQuery = useQuery({
  queryKey: computed(() => artworkQueryKeys.images(artworkIds.value)),
  queryFn: ({ signal }) => listArtworkImages(artworkIds.value, signal),
  enabled: computed(() => artworkIds.value.length > 0),
})
const items = computed(() => galleryMediaItems(props.artworks, imagesQuery.data.value ?? []))
const lightboxItems = computed(() =>
  items.value.map((item) => ({
    key: item.key,
    src: artworkMediaUrl(item.media.artworkId, item.artwork.artworkType, item.media.pageIndex ?? 0),
    alt: item.artwork.title,
  })),
)
const lightboxActions: readonly LightboxAction[] = [
  { title: '查看作品详情', icon: 'icon-[mdi--information]', action: openArtworkDetail },
]
const root = useTemplateRef<HTMLElement>('root')
const imageWidth = usePreference('gallery.masonryImageWidth')
const { renderedItems, totalHeight, getAnchor } = useMasonry(root, items, imageWidth, {
  // 为页面顶部的固定工具栏预留滚动空间，与图片内容无关。
  scrollPaddingStart: 64,
  initialAnchor: savedAnchor,
})
onBeforeUnmount(() => {
  const anchor = getAnchor()
  if (anchor) savedAnchor = anchor
})

function openArtworkDetail({ key }: LightboxItem): void {
  const item = items.value.find((item) => item.key === key)
  if (!item) return
  void router
    .push({
      path: `/artworks/${String(item.artwork.localArtworkId)}`,
      state: galleryNavigationRouteState(artworkIds.value),
    })
    .then(() => window.scrollTo({ top: 0 }))
}
</script>

<template>
  <div v-if="imagesQuery.isPending.value" class="py-20 text-center text-muted-foreground">
    正在读取图片…
  </div>
  <div v-else-if="imagesQuery.error.value" class="py-20 text-center text-destructive">
    {{ imagesQuery.error.value.message }}
  </div>
  <LightboxGallery v-else v-slot="{ open }" :items="lightboxItems" :actions="lightboxActions">
    <div
      ref="root"
      class="relative"
      :style="{ height: `${String(totalHeight)}px`, overflowAnchor: 'none' }"
    >
      <div
        v-for="{ item, style } in renderedItems"
        :key="item.key"
        class="absolute top-0 left-0"
        :style="style"
      >
        <GalleryMasonryImage :item="item" @open="open(item.key)" />
      </div>
    </div>
  </LightboxGallery>
</template>
