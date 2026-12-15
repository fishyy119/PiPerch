<script setup lang="ts">
import { Pencil, Trash2 } from '@lucide/vue'
import { computed, ref } from 'vue'
import { RouterLink, type UseLinkReturn } from 'vue-router'

import type { ArtworkGroup } from '@/features/groups/groups-api'
import { Button } from '@ui/button'
import { Card } from '@ui/card'
import { cn } from '@ui/cn'
import { SmartCropImage } from '@ui/image'

const props = defineProps<{
  group: ArtworkGroup
  busy: boolean
}>()
const emit = defineEmits<{
  edit: []
  delete: []
}>()

const loadedCoverArtworkId = ref<number | null>(null)
const coverVisible = computed(
  () =>
    props.group.coverArtworkId !== null &&
    loadedCoverArtworkId.value === props.group.coverArtworkId,
)

async function openGroup(event: MouseEvent, navigate: UseLinkReturn['navigate']) {
  const failure = await navigate(event)
  if (event.defaultPrevented && !failure) window.scrollTo({ top: 0 })
}
</script>

<template>
  <Card as="article" class="group relative isolate h-36 min-w-0">
    <div
      :class="
        cn('pointer-events-none absolute inset-0 -z-10 overflow-hidden rounded-[inherit]', {
          invisible: group.coverArtworkId !== null && !coverVisible,
        })
      "
    >
      <SmartCropImage
        v-if="group.coverArtworkId !== null"
        :key="group.coverArtworkId"
        :src="`/api/artworks/${String(group.coverArtworkId)}/thumbnail`"
        :crop-width="16"
        :crop-height="9"
        class="size-full object-cover transition-transform duration-300 ease-out motion-safe:group-hover:scale-105"
        alt=""
        loading="lazy"
        @load="loadedCoverArtworkId = group.coverArtworkId"
        @error="loadedCoverArtworkId = null"
      />
      <div
        v-else
        :class="
          cn(
            'size-full bg-[url(/favicon.png)] bg-size-[6rem] bg-center bg-no-repeat',
            'opacity-20 dark:opacity-25',
            'transition-transform duration-300 ease-out motion-safe:group-hover:scale-105',
          )
        "
      />
      <div v-if="coverVisible" class="absolute inset-0 bg-card/70 dark:bg-card/75" />
    </div>

    <RouterLink
      v-slot="{ href, navigate }"
      :to="{ path: '/gallery', query: { groupId: String(group.groupId) } }"
      custom
    >
      <a
        :href="href"
        :class="
          cn(
            'flex size-full flex-col rounded-[inherit] pt-3 pr-3 pb-1.5 pl-4',
            'cursor-default select-none',
            'focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-ring',
          )
        "
        @click="openGroup($event, navigate)"
      >
        <h3 class="truncate pr-10 font-medium" :title="group.name">{{ group.name }}</h3>
        <p
          v-if="group.description"
          class="mt-1 line-clamp-3 text-sm wrap-anywhere whitespace-pre-line text-muted-foreground"
          :title="group.description"
        >
          {{ group.description }}
        </p>
        <p class="mt-auto truncate py-2 pr-10 text-xs text-muted-foreground">
          {{ group.artworkCount }} 件作品
        </p>
      </a>
    </RouterLink>

    <Button
      variant="ghost"
      size="iconSmall"
      class="absolute top-2 right-2 hover:bg-transparent hover:text-primary"
      title="编辑分组"
      :disabled="busy"
      @click="emit('edit')"
    >
      <Pencil :size="16" />
    </Button>
    <Button
      variant="ghost"
      size="iconSmall"
      class="absolute right-2 bottom-1.5 hover:bg-transparent hover:text-destructive"
      title="删除分组"
      :disabled="busy"
      @click="emit('delete')"
    >
      <Trash2 :size="16" />
    </Button>
  </Card>
</template>
