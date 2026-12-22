import { useQuery } from '@tanstack/vue-query'
import { computed, type ComputedRef, type Ref, ref } from 'vue'

import {
  listAuthors,
  listSeries,
  listTags,
  type NamedCount,
  type Tag,
} from '../artworks/artworks-api'
import { type ArtworkGroup, listGroups } from '../groups/groups-api'
import { artworkQueryKeys, groupQueryKeys } from '../library/library-query-cache'

interface GalleryFilterOptionSources {
  open: () => boolean
  selectedTagIds: () => number[]
  authorId: () => number | undefined
}

interface GalleryFilterOptions {
  tagSearch: Ref<string>
  authorSearch: Ref<string>
  seriesSearch: Ref<string>
  tags: ComputedRef<Tag[]>
  authors: ComputedRef<NamedCount[]>
  series: ComputedRef<NamedCount[]>
  groups: ComputedRef<ArtworkGroup[]>
  groupsReady: Ref<boolean>
}

export function useGalleryFilterOptions(sources: GalleryFilterOptionSources): GalleryFilterOptions {
  const tagSearch = ref('')
  const authorSearch = ref('')
  const seriesSearch = ref('')

  const tagsQuery = useQuery({
    queryKey: computed(() => artworkQueryKeys.tags(tagSearch.value, sources.selectedTagIds())),
    queryFn: () => listTags(tagSearch.value, sources.selectedTagIds()),
    enabled: computed(sources.open),
    placeholderData: (previousData) => previousData,
  })
  const authorsQuery = useQuery({
    queryKey: computed(() => {
      const authorId = sources.authorId()
      return artworkQueryKeys.authors(authorSearch.value, authorId === undefined ? [] : [authorId])
    }),
    queryFn: () => {
      const authorId = sources.authorId()
      return listAuthors(authorSearch.value, authorId === undefined ? [] : [authorId])
    },
    enabled: computed(sources.open),
    placeholderData: (previousData) => previousData,
  })
  const seriesQuery = useQuery({
    queryKey: computed(() => artworkQueryKeys.series(0, seriesSearch.value)),
    queryFn: () => listSeries(0, seriesSearch.value),
    enabled: computed(sources.open),
    placeholderData: (previousData) => previousData,
  })
  const groupsQuery = useQuery({
    queryKey: groupQueryKeys.list(),
    queryFn: listGroups,
    enabled: computed(sources.open),
  })

  return {
    tagSearch,
    authorSearch,
    seriesSearch,
    tags: computed(() => tagsQuery.data.value ?? []),
    authors: computed(() => authorsQuery.data.value ?? []),
    series: computed(() => seriesQuery.data.value?.items ?? []),
    groups: computed(() => groupsQuery.data.value ?? []),
    groupsReady: groupsQuery.isSuccess,
  }
}
