<script setup lang="ts">
import { keepPreviousData, useQuery } from '@tanstack/vue-query'
import { computed, ref, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { usePreference } from '@/app/usePreference'
import {
  galleryNavigationRouteState,
  type GalleryNavigationState,
  parseGalleryNavigationState,
} from '@/features/gallery'
import { artworkQueryKeys } from '@/features/library'
import TopbarActions from '@/layouts/TopbarActions.vue'
import { type KeyboardShortcut, useKeyboardShortcuts } from '@/shared/useKeyboardShortcuts'
import { SettingsPopover } from '@ui/settings-popover'
import { Slider } from '@ui/slider'

import ArtworkDescriptionSection from './ArtworkDescriptionSection.vue'
import ArtworkInfoSidebar from './ArtworkInfoSidebar.vue'
import ArtworkMediaSection from './ArtworkMediaSection.vue'
import { type ArtworkDetail, getArtwork, useRandomArtwork } from './feature'
import RecommendedArtworksSection from './RecommendedArtworksSection.vue'
import RelatedArtworksSection from './RelatedArtworksSection.vue'

const route = useRoute()
const router = useRouter()
const { openRandomArtwork } = useRandomArtwork()
const imageWidth = usePreference('artworkDetail.masonryImageWidth')
const cardWidth = usePreference('artworkDetail.relatedCardWidth')
const relatedCount = usePreference('artworkDetail.relatedCount')
const localArtworkId = computed(() => Number(route.params.artworkId))
const galleryNavigation = ref<GalleryNavigationState | null>(
  parseGalleryNavigationState(router.options.history.state),
)

const artworkQuery = useQuery({
  queryKey: computed(() => artworkQueryKeys.detail(localArtworkId.value)),
  queryFn: () => getArtwork(localArtworkId.value),
  // 保留上一份数据以避免中间加载态高度坍缩；遮罩层负责阻止旧内容被操作。
  placeholderData: keepPreviousData,
})
// 侧栏只接收当前作品的数据，切换时卸载旧侧栏及其作者资料查询。
const currentArtwork = computed(() =>
  !artworkQuery.isPlaceholderData.value &&
  artworkQuery.data.value?.localArtworkId === localArtworkId.value
    ? artworkQuery.data.value
    : undefined,
)
const displayedArtwork = shallowRef<ArtworkDetail | null>(null)

watch(
  () => artworkQuery.data.value,
  (artwork) => {
    if (artwork !== undefined) displayedArtwork.value = artwork
  },
  { immediate: true },
)
watch(
  () => artworkQuery.error.value,
  (error) => {
    if (error !== null) displayedArtwork.value = null
  },
)

watch(localArtworkId, (currentArtworkId) => {
  const navigation = parseGalleryNavigationState(router.options.history.state)
  galleryNavigation.value = navigation?.localArtworkIds.includes(currentArtworkId)
    ? navigation
    : null
})

function selectAdjacentArtwork(offset: -1 | 1): void {
  const navigation = galleryNavigation.value
  if (navigation === null) return

  const currentIndex = navigation.localArtworkIds.indexOf(localArtworkId.value)
  if (currentIndex < 0) return

  const nextArtworkId = navigation.localArtworkIds[currentIndex + offset]
  if (nextArtworkId === undefined) return

  void router
    .replace({
      path: `/artworks/${String(nextArtworkId)}`,
      state: galleryNavigationRouteState(navigation.localArtworkIds),
    })
    .then(() => window.scrollTo({ top: 0 }))
}

const artworkNavigationShortcuts: readonly KeyboardShortcut[] = [
  {
    key: 'ArrowUp',
    action: () => selectAdjacentArtwork(-1),
    enabled: () => galleryNavigation.value?.localArtworkIds.includes(localArtworkId.value) ?? false,
  },
  {
    key: 'ArrowDown',
    action: () => selectAdjacentArtwork(1),
    enabled: () => galleryNavigation.value?.localArtworkIds.includes(localArtworkId.value) ?? false,
  },
]

useKeyboardShortcuts([
  { key: 'r', action: () => void openRandomArtwork(), repeat: false },
  ...artworkNavigationShortcuts,
])
</script>

<template>
  <TopbarActions v-if="displayedArtwork">
    <div class="ml-auto">
      <SettingsPopover title="作品详情显示设置">
        <div class="space-y-4">
          <div
            v-if="displayedArtwork.artworkType !== 'ugoira' && displayedArtwork.pageCount > 1"
            class="space-y-2"
          >
            <p class="text-sm font-medium">多图预览宽度</p>
            <div class="flex items-center gap-3">
              <Slider v-model="imageWidth" class="flex-1" :min="200" :max="600" :step="20" />
              <output class="w-11 text-right text-xs tabular-nums">{{ imageWidth }}px</output>
            </div>
          </div>
          <div class="space-y-2">
            <p class="text-sm font-medium">推荐卡片大小</p>
            <div class="flex items-center gap-3">
              <Slider v-model="cardWidth" class="flex-1" :min="120" :max="320" :step="10" />
              <output class="w-11 text-right text-xs tabular-nums">{{ cardWidth }}px</output>
            </div>
          </div>
          <div class="space-y-2">
            <p class="text-sm font-medium">相关作品数量</p>
            <div class="flex items-center gap-3">
              <Slider v-model.lazy="relatedCount" class="flex-1" :min="10" :max="50">
                <template #value="{ value }">
                  <output class="w-11 text-right text-xs tabular-nums">{{ value }}</output>
                </template>
              </Slider>
            </div>
          </div>
        </div>
      </SettingsPopover>
    </div>
  </TopbarActions>

  <div v-if="artworkQuery.isPending.value" class="py-24 text-center text-muted-foreground">
    正在读取作品…
  </div>
  <div v-else-if="artworkQuery.error.value" class="py-24 text-center text-destructive">
    {{ artworkQuery.error.value.message }}
  </div>
  <article v-if="displayedArtwork" class="relative">
    <div
      v-if="artworkQuery.isPlaceholderData.value"
      class="absolute inset-0 z-10 cursor-progress"
    />
    <div class="grid items-start gap-5 xl:grid-cols-[minmax(0,1fr)_20rem]">
      <div class="min-w-0 space-y-5">
        <!-- 查询下一件作品时保留组件实例，使 Teleport 中已打开的 Lightbox 不被销毁。 -->
        <div v-show="artworkQuery.data.value !== undefined">
          <ArtworkMediaSection
            :artwork="displayedArtwork"
            :lightbox-shortcuts="artworkNavigationShortcuts"
          />
        </div>
        <template v-if="artworkQuery.data.value">
          <ArtworkDescriptionSection :artwork="artworkQuery.data.value" />
          <RelatedArtworksSection :local-artwork-id="localArtworkId" />
          <RecommendedArtworksSection
            v-if="artworkQuery.data.value?.source === 'pixiv'"
            :remote-id="artworkQuery.data.value.remoteId"
          />
        </template>
      </div>

      <ArtworkInfoSidebar v-if="currentArtwork" :artwork="currentArtwork" />
    </div>
  </article>
</template>
