import { useRoute, useRouter } from 'vue-router'

import { getRandomArtworkId } from './artworks-api'

export function useRandomArtwork(): { openRandomArtwork: () => Promise<void> } {
  const route = useRoute()
  const router = useRouter()

  async function openRandomArtwork(): Promise<void> {
    const excludeArtworkId = route.params.artworkId ? Number(route.params.artworkId) : undefined
    const artworkId = await getRandomArtworkId(excludeArtworkId)
    if (artworkId === null) return

    await router.push(`/artworks/${String(artworkId)}`)
    window.scrollTo({ top: 0 })
  }

  return { openRandomArtwork }
}
