<script setup lang="ts">
import { computed, ref } from 'vue'

import ArtworkCard, { type ArtworkCardTarget } from '@/components/artworks/ArtworkCard.vue'
import LibraryArtworkContextMenu from '@/components/artworks/LibraryArtworkContextMenu.vue'

import { artworkMediaUrl, type ArtworkSummary } from './feature'

const props = defineProps<{ artwork: ArtworkSummary }>()

const contextMenuOpen = ref(false)
const target = computed<ArtworkCardTarget>(() => ({
  kind: 'route',
  to: `/artworks/${String(props.artwork.localArtworkId)}`,
}))

function resolvePreviewUrl(pageIndex: number): string {
  return artworkMediaUrl(props.artwork.localArtworkId, props.artwork.artworkType, pageIndex)
}
</script>

<template>
  <LibraryArtworkContextMenu v-model:open="contextMenuOpen" :artwork="artwork">
    <ArtworkCard
      :title="artwork.title"
      :author-name="artwork.authorName"
      :page-count="artwork.pageCount"
      :thumbnail-url="`/api/artworks/${String(artwork.localArtworkId)}/thumbnail`"
      :target="target"
      :resolve-preview-url="resolvePreviewUrl"
      :show-title="false"
      :show-author="false"
      :show-page-preview="!contextMenuOpen"
    />
  </LibraryArtworkContextMenu>
</template>
