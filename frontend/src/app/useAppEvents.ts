import { useQueryClient } from '@tanstack/vue-query'
import { onBeforeUnmount, onMounted } from 'vue'
import { z } from 'zod'

import { libraryArtworkReferenceSchema } from '@/features/artworks/artwork-source'
import { useLibraryMembershipStore } from '@/features/library/library-membership'
import {
  invalidateArtworkImages,
  invalidateGroupQueries,
} from '@/features/library/library-query-cache'

const libraryChangeSchema = z.object({
  references: z.array(libraryArtworkReferenceSchema),
})

export function useAppEvents(): void {
  const library = useLibraryMembershipStore()
  const queryClient = useQueryClient()
  let events: EventSource | undefined

  function refreshJobs(): void {
    void queryClient.invalidateQueries({ queryKey: ['download-jobs'] })
  }

  function handleLibraryChange(event: Event, inLibrary: boolean): void {
    try {
      if (!(event instanceof MessageEvent) || typeof event.data !== 'string') return
      const { references } = libraryChangeSchema.parse(JSON.parse(event.data) as unknown)
      for (const item of references) {
        library.applyReference(item, inLibrary)
      }
      void invalidateGroupQueries(queryClient)
      void invalidateArtworkImages(
        queryClient,
        references.map((item) => item.localArtworkId),
      )
    } catch {
      // 忽略无效事件，保留当前图库状态。
    }
  }

  onMounted(() => {
    events = new EventSource('/api/events/downloads')
    events.addEventListener('job-updated', refreshJobs)
    events.addEventListener('library-added', (event) => handleLibraryChange(event, true))
    events.addEventListener('library-removed', (event) => handleLibraryChange(event, false))
  })

  onBeforeUnmount(() => {
    events?.close()
  })
}
