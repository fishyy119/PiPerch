<script lang="ts">
export type ArtworkPreviewUrlResolver = (
  pageIndex: number,
) => string | null | Promise<string | null>
</script>

<script setup lang="ts">
import { ImageOff, LoaderCircle } from '@lucide/vue'
import { useEventListener } from '@vueuse/core'
import { nextTick, ref, watch } from 'vue'

import { cn } from '@ui/cn'
import { HoverCard } from '@ui/hover-card'
import { ManagedImage } from '@ui/image'

const props = defineProps<{
  title: string
  pageCount: number
  resolveUrl: ArtworkPreviewUrlResolver
}>()

const SIDE_OFFSET = 12
const COLLISION_PADDING = 16
const FRAME_PADDING = 4
const FRAME_SIZE = 2 * (FRAME_PADDING + 1)

const previewTrigger = ref<HTMLElement | null>(null)
const previewPage = ref(0)
const previewOpen = ref(false)
const previewSide = ref<'right' | 'top' | 'bottom' | 'left'>('right')
const previewTargetWidth = ref(0)
const previewUrl = ref<string | null>(null)
const previewLoading = ref(false)
const previewImageLoaded = ref(false)
const previewImageFailed = ref(false)
const previewImageAspectRatio = ref(1)
const cachedUrls = new Map<number, string | null>()
let requestId = 0
let previewPointActivated = false

watch(
  () => props.resolveUrl,
  () => {
    requestId += 1
    cachedUrls.clear()
    previewUrl.value = null
    previewLoading.value = false
    previewImageLoaded.value = false
    previewImageFailed.value = false
    if (previewOpen.value) void showPreview(Math.min(previewPage.value, props.pageCount - 1))
  },
)

watch(previewOpen, (open) => {
  if (!open) return
  updatePreviewGeometry()
  // 保证进入边缘但是未进入预览点时，仍然有图片加载
  if (!previewPointActivated) void showPreview(0)
})

useEventListener(() => (previewOpen.value ? window : undefined), 'resize', updatePreviewGeometry)

function updatePreviewGeometry(): void {
  if (!previewOpen.value || !previewTrigger.value) return

  const viewport = document.documentElement
  const aspectRatio = previewImageAspectRatio.value
  const viewportInset = 2 * COLLISION_PADDING + FRAME_SIZE
  const targetHeight = Math.max(0, Math.min(720, viewport.clientHeight - viewportInset))
  const targetWidth = Math.min(
    600,
    Math.max(320, window.innerWidth * 0.42),
    Math.max(0, viewport.clientWidth - viewportInset),
    targetHeight * aspectRatio,
  )
  previewTargetWidth.value = targetWidth

  const trigger = previewTrigger.value.getBoundingClientRect()
  const edgeSpacing = FRAME_SIZE + SIDE_OFFSET + COLLISION_PADDING
  const candidates = [
    { side: 'right', width: Math.max(0, viewport.clientWidth - trigger.right - edgeSpacing) },
    { side: 'top', width: Math.max(0, trigger.top - edgeSpacing) * aspectRatio },
    {
      side: 'bottom',
      width: Math.max(0, viewport.clientHeight - trigger.bottom - edgeSpacing) * aspectRatio,
    },
    { side: 'left', width: Math.max(0, trigger.left - edgeSpacing) },
  ] as const
  const bestWidth = Math.min(targetWidth, Math.max(...candidates.map(({ width }) => width)))
  previewSide.value = candidates.find(({ width }) => width >= bestWidth)?.side ?? 'right'
}

function applyPreviewUrl(url: string | null): void {
  if (previewUrl.value !== url) {
    previewImageLoaded.value = false
    previewImageFailed.value = false
  }
  previewUrl.value = url
}

function handlePreviewImageLoad(event: Event): void {
  const image = event.currentTarget
  if (!(image instanceof HTMLImageElement)) return

  previewImageAspectRatio.value = image.naturalWidth / image.naturalHeight
  updatePreviewGeometry()
  previewImageLoaded.value = true
}

async function showPreview(page: number): Promise<void> {
  const alreadyLoading = previewLoading.value && previewPage.value === page
  previewPage.value = page
  previewOpen.value = true
  if (alreadyLoading) return

  if (cachedUrls.has(page)) {
    requestId += 1
    previewLoading.value = false
    applyPreviewUrl(cachedUrls.get(page) ?? null)
    return
  }

  const currentRequest = ++requestId
  previewLoading.value = true
  applyPreviewUrl(null)
  try {
    const url = await props.resolveUrl(page)
    if (currentRequest !== requestId) return
    cachedUrls.set(page, url)
    applyPreviewUrl(url)
  } catch {
    if (currentRequest !== requestId) return
    previewImageFailed.value = true
  } finally {
    if (currentRequest === requestId) previewLoading.value = false
  }
}

function showPreviewFromPoint(page: number): void {
  previewPointActivated = true
  void showPreview(page)
  void nextTick(() => {
    previewPointActivated = false
  })
}

function hidePreviewOnFocusOut(event: FocusEvent): void {
  const container = event.currentTarget
  const nextTarget = event.relatedTarget
  if (!(container instanceof HTMLElement)) return
  if (nextTarget instanceof Node && container.contains(nextTarget)) return

  previewOpen.value = false
}
</script>

<template>
  <HoverCard
    v-model:open="previewOpen"
    :side="previewSide"
    :side-flip="false"
    :open-delay="0"
    :close-delay="75"
    :side-offset="SIDE_OFFSET"
    :collision-padding="COLLISION_PADDING"
    content-class="overflow-hidden"
  >
    <template #trigger>
      <div
        ref="previewTrigger"
        :class="
          cn(
            'absolute top-2 right-2 z-10',
            'max-w-[calc(100%-2rem)]',
            'grid grid-cols-[repeat(auto-fit,0.625rem)] justify-between gap-0.5 rounded-md p-1',
            'bg-foreground/55 shadow-sm backdrop-blur-sm transition dark:bg-background/55',
            previewOpen
              ? 'opacity-100'
              : 'opacity-0 group-hover:opacity-100 focus-within:opacity-100',
          )
        "
        @focusout="hidePreviewOnFocusOut"
      >
        <button
          v-for="page in pageCount"
          :key="page"
          type="button"
          :class="
            cn(
              'size-2.5 rounded-full',
              'bg-background/70 ring-1 ring-foreground/20 transition dark:bg-foreground/70 dark:ring-background/20',
              'hover:scale-125 hover:bg-primary focus-visible:scale-125 focus-visible:bg-primary',
              { 'bg-primary!': previewOpen && previewPage === page - 1 },
            )
          "
          @pointerenter="showPreviewFromPoint(page - 1)"
          @focus="showPreviewFromPoint(page - 1)"
        />
      </div>
    </template>

    <div
      class="relative"
      :style="{
        padding: `${String(FRAME_PADDING)}px`,
        '--preview-frame-size': `${String(FRAME_SIZE)}px`,
      }"
      @click.left.stop="previewOpen = false"
    >
      <div
        :class="
          cn('preview-frame relative grid place-items-center rounded-lg bg-muted', {
            'preview-placeholder': !previewImageLoaded || previewImageFailed,
          })
        "
      >
        <ManagedImage
          v-if="previewUrl && !previewImageFailed"
          :key="previewUrl"
          :class="
            cn(
              'preview-image block h-auto',
              'rounded-lg object-contain transition-opacity',
              previewImageLoaded ? 'opacity-100' : 'absolute opacity-0',
            )
          "
          :style="{
            '--preview-aspect-ratio': previewImageAspectRatio,
            '--preview-target-width': `${String(previewTargetWidth)}px`,
          }"
          :src="previewUrl"
          :alt="`${title} 第 ${String(previewPage + 1)} 页快速预览`"
          @load="handlePreviewImageLoad"
          @error="previewImageFailed = true"
        />
        <LoaderCircle
          v-if="previewLoading || (previewUrl && !previewImageLoaded && !previewImageFailed)"
          class="absolute inset-0 m-auto animate-spin text-muted-foreground"
          :size="28"
        />
        <ImageOff
          v-else-if="!previewUrl || previewImageFailed"
          class="absolute inset-0 m-auto text-muted-foreground"
          :size="28"
        />
      </div>
      <span
        class="absolute right-3 bottom-3 rounded-lg bg-foreground/65 px-2 py-1 text-xs text-background backdrop-blur-sm dark:bg-background/65 dark:text-foreground"
      >
        {{ previewPage + 1 }} / {{ pageCount }}
      </span>
    </div>
  </HoverCard>
</template>

<style scoped>
.preview-frame {
  --preview-available-width: max(
    0px,
    calc(var(--reka-hover-card-content-available-width, 100vw) - var(--preview-frame-size))
  );
  --preview-available-height: max(
    0px,
    calc(var(--reka-hover-card-content-available-height, 100vh) - var(--preview-frame-size))
  );
}

.preview-placeholder {
  min-width: min(18rem, var(--preview-available-width));
  min-height: min(10rem, var(--preview-available-height));
}

.preview-image {
  width: min(
    var(--preview-target-width),
    var(--preview-available-width),
    calc(var(--preview-available-height) * var(--preview-aspect-ratio))
  );
}
</style>
