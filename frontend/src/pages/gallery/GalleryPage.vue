<script setup lang="ts">
import { CheckSquare, LayoutDashboard, LayoutGrid, RefreshCw } from '@lucide/vue'
import { useMutation, useQuery, useQueryClient } from '@tanstack/vue-query'
import { computed, onBeforeUnmount, ref, watch } from 'vue'
import { type LocationQueryValue, useRoute, useRouter } from 'vue-router'

import { usePreference } from '@/app/usePreference'
import {
  type ArtworkListFilters,
  listArtworks,
  type MultiValueMatch,
  useRandomArtwork,
} from '@/features/artworks'
import { listFollowedUsers } from '@/features/authors'
import { artworkQueryKeys } from '@/features/library'
import TopbarActions from '@/layouts/TopbarActions.vue'
import { errorMessage } from '@/shared/errors'
import { useKeyboardShortcuts } from '@/shared/useKeyboardShortcuts'
import { Button } from '@ui/button'
import { Card } from '@ui/card'
import { cn } from '@ui/cn'
import { FilterButton } from '@ui/filter-button'
import { Pagination } from '@ui/pagination'
import { SearchInput } from '@ui/search-input'
import { Select } from '@ui/select'
import { toast } from '@ui/toast'

import GalleryBulkSelectionBar from './components/GalleryBulkSelectionBar.vue'
import GalleryFilterPopup from './components/GalleryFilterPopup.vue'
import GalleryPreferencesPopover from './components/GalleryPreferencesPopover.vue'
import {
  defaultGalleryFilterValues,
  GALLERY_RANDOM_SEED_MODULUS,
  type GalleryFilterValues,
  provideGalleryFilters,
  useGallerySelectionStore,
  useGalleryViewKey,
} from './feature'
import GalleryGrid from './layouts/GalleryGrid.vue'
import GalleryMasonry from './layouts/GalleryMasonry.vue'

const route = useRoute()
const router = useRouter()
const { openRandomArtwork } = useRandomArtwork()
const queryClient = useQueryClient()
const selection = useGallerySelectionStore()
const viewKey = useGalleryViewKey()
const routeSearch = computed(() => firstQueryValue(route.query.search))
const searchInput = ref(routeSearch.value)
const filterOpen = ref(false)
const layout = usePreference('gallery.layout')
const rating = usePreference('gallery.rating')
const preferredPageSize = usePreference('gallery.pageSize')

/**
 * 将 Vue Router 查询参数规范为单个字符串。
 * 同名参数出现多次时取首项，参数不存在或值为 null 时返回空字符串。
 */
function firstQueryValue(value: LocationQueryValue | LocationQueryValue[] | undefined): string {
  return Array.isArray(value) ? (value[0] ?? '') : (value ?? '')
}

function positiveInt(value: string | null | undefined): number | undefined {
  const parsed = Number(value)
  return Number.isSafeInteger(parsed) && parsed > 0 ? parsed : undefined
}

function pageNumber(): number {
  const parsed = Number(firstQueryValue(route.query.page))
  return Number.isSafeInteger(parsed) && parsed >= 0 ? parsed : 0
}

function randomSeed(): number {
  const parsed = Number(firstQueryValue(route.query.randomSeed))
  return Number.isSafeInteger(parsed) && parsed >= 0 && parsed < GALLERY_RANDOM_SEED_MODULUS
    ? parsed
    : 0
}

function multiValueMatch(value: string | null | undefined): MultiValueMatch {
  return value === 'all' ? 'all' : 'any'
}

function selectedTagIds(): number[] {
  const raw = route.query.tagId
  const values = Array.isArray(raw) ? raw : raw === undefined ? [] : [raw]
  return values
    .map((value) => positiveInt(value))
    .filter((value): value is number => value !== undefined)
}

function selectedGroupIds(): number[] {
  const raw = route.query.groupId
  const values = Array.isArray(raw) ? raw : raw === undefined ? [] : [raw]
  return values
    .map((value) => positiveInt(value))
    .filter((value): value is number => value !== undefined)
}

const galleryFilterValues = computed<GalleryFilterValues>({
  get(): GalleryFilterValues {
    const authorId = firstQueryValue(route.query.authorId)
    return {
      selectedTagIds: selectedTagIds(),
      tagMatch: multiValueMatch(firstQueryValue(route.query.tagMatch)),
      authorId:
        authorId === 'followed' || authorId === 'unfollowed' ? authorId : positiveInt(authorId),
      seriesId: positiveInt(firstQueryValue(route.query.seriesId)),
      artworkType: firstQueryValue(route.query.artworkType),
      ai: firstQueryValue(route.query.ai) || 'all',
      favorite: firstQueryValue(route.query.favorite) || 'all',
      selectedGroupIds: selectedGroupIds(),
      groupMatch: multiValueMatch(firstQueryValue(route.query.groupMatch)),
      sort: firstQueryValue(route.query.sort) || 'downloadedAt',
      order: firstQueryValue(route.query.order) || 'desc',
      randomSeed: randomSeed(),
    }
  },
  set(filters) {
    updateGalleryFilters(filters)
  },
})
provideGalleryFilters(galleryFilterValues)

function artworkFilters(): ArtworkListFilters {
  const filters = galleryFilterValues.value
  return {
    page: pageNumber(),
    size: preferredPageSize.value,
    search: routeSearch.value,
    tagIds: filters.selectedTagIds,
    tagMatch: filters.tagMatch,
    ...(filters.authorId === undefined ? {} : { authorId: filters.authorId }),
    ...(filters.seriesId === undefined ? {} : { seriesId: filters.seriesId }),
    ...(filters.artworkType ? { artworkType: filters.artworkType } : {}),
    rating: rating.value,
    ai: filters.ai,
    favorite: filters.favorite,
    groupIds: filters.selectedGroupIds,
    groupMatch: filters.groupMatch,
    sort: filters.sort,
    order: filters.order,
    ...(filters.sort === 'random' ? { randomSeed: filters.randomSeed } : {}),
  }
}

const artworksQuery = useQuery({
  queryKey: computed(() => artworkQueryKeys.list(artworkFilters())),
  queryFn: ({ queryKey }) => listArtworks(queryKey[2]),
})
const nextPage = computed(() => {
  const next = pageNumber() + 1
  return next < (artworksQuery.data.value?.totalPages ?? 0) ? next : null
})

const refreshAuthorSummarysMutation = useMutation({
  mutationFn: () => listFollowedUsers(true),
  onSuccess: async () => {
    await queryClient.invalidateQueries({ queryKey: ['artworks', 'list'], refetchType: 'none' })
    if (pageNumber() === 0) await artworksQuery.refetch()
    else pushQuery({})
    toast.success('作者关注状态已刷新')
  },
  onError: (error) => {
    toast.error('刷新作者关注状态失败', { description: errorMessage(error) })
  },
})

const activeFilterCount = computed(() => {
  const filters = galleryFilterValues.value
  const scalarFilters = [
    filters.authorId,
    filters.seriesId,
    filters.artworkType,
    filters.ai !== 'all' ? filters.ai : undefined,
    filters.favorite !== 'all' ? filters.favorite : undefined,
  ]
  return (
    filters.selectedTagIds.length +
    filters.selectedGroupIds.length +
    scalarFilters.filter(Boolean).length
  )
})
const resultRange = computed(() => {
  const data = artworksQuery.data.value
  if (!data || data.totalElements === 0) return '共 0 项'
  const first = data.page * data.size + 1
  const last = Math.min((data.page + 1) * data.size, data.totalElements)
  return `共 ${String(data.totalElements)} 项，第 ${String(first)}–${String(last)} 项`
})
watch(routeSearch, (search) => {
  searchInput.value = search
})
watch([preferredPageSize, rating], () => pushQuery({}))
onBeforeUnmount(selection.reset)

function pushQuery(changes: Record<string, string | string[] | undefined>, resetPage = true): void {
  const entries = Object.entries({ ...route.query, ...changes }).filter(([key, value]) => {
    if (resetPage && key === 'page') return false
    return value !== '' && value !== undefined && (!Array.isArray(value) || value.length > 0)
  })
  void router.push({ query: Object.fromEntries(entries) }).then(() => window.scrollTo({ top: 0 }))
}

function submitSearch(): void {
  pushQuery({ search: searchInput.value.trim() })
}

function submitSearchOnFocusOut(event: FocusEvent): void {
  const container = event.currentTarget
  const nextTarget = event.relatedTarget
  if (!(container instanceof HTMLElement)) return
  if (nextTarget instanceof Node && container.contains(nextTarget)) return
  if (searchInput.value.trim() === routeSearch.value) return

  submitSearch()
}

function clearSearch(): void {
  searchInput.value = ''
  submitSearch()
}

function updateGalleryFilters(filters: GalleryFilterValues): void {
  pushQuery({
    tagId: filters.selectedTagIds.map(String),
    tagMatch: filters.tagMatch === 'any' ? undefined : filters.tagMatch,
    authorId: filters.authorId === undefined ? undefined : String(filters.authorId),
    seriesId: filters.seriesId === undefined ? undefined : String(filters.seriesId),
    artworkType: filters.artworkType || undefined,
    ai: filters.ai === 'all' ? undefined : filters.ai,
    favorite: filters.favorite === 'all' ? undefined : filters.favorite,
    groupId: filters.selectedGroupIds.map(String),
    groupMatch: filters.groupMatch === 'any' ? undefined : filters.groupMatch,
    sort: filters.sort === 'downloadedAt' ? undefined : filters.sort,
    order: filters.order === 'desc' ? undefined : filters.order,
    randomSeed: filters.sort === 'random' ? String(filters.randomSeed) : undefined,
  })
}

function clearFilters(): void {
  updateGalleryFilters(defaultGalleryFilterValues())
}

function setPage(page: number): void {
  pushQuery({ page: String(page) }, false)
}

function selectAdjacentPage(offset: -1 | 1): void {
  const next = pageNumber() + offset
  const totalPages = artworksQuery.data.value?.totalPages ?? 0
  if (next >= 0 && next < totalPages) setPage(next)
}

useKeyboardShortcuts([
  { key: 'r', action: () => void openRandomArtwork(), repeat: false },
  { key: ['ArrowLeft', 'PageUp'], action: () => selectAdjacentPage(-1) },
  { key: ['ArrowRight', 'PageDown'], action: () => selectAdjacentPage(1) },
])
</script>
<template>
  <TopbarActions>
    <form
      class="hidden min-w-0 flex-1 items-center justify-start gap-2 sm:flex"
      @submit.prevent="submitSearch"
    >
      <SearchInput
        v-model="searchInput"
        class="max-w-xl min-w-40 flex-1"
        placeholder="搜索标题、画师、作品 ID 或作者 ID…"
        clearable
        submit-button
        @clear="clearSearch"
        @focusout="submitSearchOnFocusOut"
      />

      <FilterButton
        :active-count="activeFilterCount"
        hide-label-until-large
        @toggle="filterOpen = !filterOpen"
        @clear="clearFilters"
      />

      <Button
        v-if="layout === 'grid'"
        :variant="selection.enabled ? 'primary' : 'secondary'"
        class="hidden shrink-0 md:inline-flex"
        @click="selection.toggleMode"
      >
        <CheckSquare :size="17" />批量管理
      </Button>
    </form>
    <Button
      v-if="typeof galleryFilterValues.authorId === 'string'"
      variant="secondary"
      class="shrink-0 max-lg:size-10 max-lg:px-0"
      :disabled="refreshAuthorSummarysMutation.isPending.value || artworksQuery.isFetching.value"
      @click="refreshAuthorSummarysMutation.mutate()"
    >
      <RefreshCw
        :size="17"
        :class="cn({ 'animate-spin': refreshAuthorSummarysMutation.isPending.value })"
      />
      <span class="hidden lg:inline">刷新关注</span>
    </Button>
    <div class="ml-auto flex shrink-0 items-center gap-2">
      <Select
        v-model="rating"
        :options="[
          { value: 'all', label: '全部分级' },
          { value: 'safe', label: '仅全年龄' },
          { value: 'r18', label: '仅 R18' },
        ]"
        class="min-w-26 gap-2 px-2.5"
      />
      <Button
        variant="secondary"
        size="icon"
        :title="layout === 'grid' ? '切换为瀑布流视图' : '切换为网格视图'"
        @click="layout = layout === 'grid' ? 'masonry' : 'grid'"
      >
        <component :is="layout === 'grid' ? LayoutDashboard : LayoutGrid" :size="18" />
      </Button>
      <GalleryPreferencesPopover />
    </div>
  </TopbarActions>

  <GalleryFilterPopup v-model:open="filterOpen" />

  <div :class="cn({ 'pb-40 sm:pb-28': layout === 'grid' && selection.enabled })">
    <div class="mb-5 grid gap-3 sm:hidden">
      <div class="flex gap-2">
        <FilterButton
          :active-count="activeFilterCount"
          @toggle="filterOpen = !filterOpen"
          @clear="clearFilters"
        />
        <Button
          v-if="layout === 'grid'"
          :variant="selection.enabled ? 'primary' : 'secondary'"
          @click="selection.toggleMode"
        >
          <CheckSquare :size="17" />批量
        </Button>
      </div>

      <form class="flex w-full" @submit.prevent="submitSearch">
        <SearchInput
          v-model="searchInput"
          class="w-full"
          placeholder="搜索标题、画师、作品 ID 或作者 ID…"
          clearable
          submit-button
          @clear="clearSearch"
          @focusout="submitSearchOnFocusOut"
        />
      </form>
    </div>

    <div class="mb-4 min-w-0">
      <p class="text-sm text-muted-foreground">{{ resultRange }}</p>
      <p v-if="routeSearch" class="mt-0.5 truncate text-xs text-muted-foreground">
        搜索“{{ routeSearch }}”
      </p>
    </div>

    <div v-if="artworksQuery.isPending.value" class="py-20 text-center text-muted-foreground">
      正在读取图库…
    </div>
    <div v-else-if="artworksQuery.error.value" class="py-20 text-center text-destructive">
      {{ artworksQuery.error.value.message }}
    </div>
    <template v-else-if="artworksQuery.data.value?.items.length">
      <GalleryMasonry
        v-if="layout === 'masonry'"
        :key="`masonry:${viewKey}`"
        :artworks="artworksQuery.data.value.items"
      />
      <GalleryGrid v-else :key="`grid:${viewKey}`" :artworks="artworksQuery.data.value.items" />
    </template>
    <Card v-else class="py-20 text-center text-muted-foreground"> 图库中没有符合条件的作品。 </Card>

    <nav class="mt-8 flex justify-center">
      <Pagination
        :page="pageNumber()"
        :next-page="nextPage"
        :total-pages="artworksQuery.data.value?.totalPages ?? null"
        :pending="artworksQuery.isFetching.value"
        @load-page="setPage"
      />
    </nav>
  </div>

  <GalleryBulkSelectionBar
    v-if="layout === 'grid'"
    :visible-artworks="artworksQuery.data.value?.items ?? []"
  />
</template>
