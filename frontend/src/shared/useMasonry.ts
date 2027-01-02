import {
  useVirtualizer,
  useWindowVirtualizer,
  type VirtualItem,
  type Virtualizer,
} from '@tanstack/vue-virtual'
import { useResizeObserver } from '@vueuse/core'
import { computed, type ComputedRef, nextTick, onBeforeUnmount, type Ref, ref, watch } from 'vue'

const IMAGE_GAP = 8

interface MasonryItem {
  key: string
  aspectRatio: number
}

export interface MasonryAnchor {
  key: string
  offset: number
}

interface MasonryOptions {
  viewport?: Readonly<Ref<HTMLElement | null>>
  scrollPaddingStart?: number
  overscan?: number
  /** 图片总数少于列数时，保持列宽并将整组图片水平居中。 */
  centerWhenSparse?: boolean
  initialAnchor?: MasonryAnchor | undefined
}

interface MasonryRenderItem<T> {
  item: T
  style: {
    width: string
    height: string
    transform: string
  }
}

export interface MasonryResult<T> {
  renderedItems: ComputedRef<MasonryRenderItem<T>[]>
  totalHeight: ComputedRef<number>
  getAnchor: () => MasonryAnchor | undefined
}

type MasonryVirtualizer = Virtualizer<Window, HTMLElement> | Virtualizer<HTMLElement, HTMLElement>

/** root 为瀑布流内容容器，传入 viewport 时在该元素内滚动，否则跟随窗口滚动。 */
export function useMasonry<T extends MasonryItem>(
  root: Readonly<Ref<HTMLElement | null>>,
  items: Readonly<Ref<readonly T[]>>,
  imageWidth: Readonly<Ref<number>>,
  {
    viewport,
    scrollPaddingStart = 0,
    overscan = 6,
    centerWhenSparse = false,
    initialAnchor,
  }: MasonryOptions = {},
): MasonryResult<T> {
  const containerWidth = ref(0)
  const scrollMargin = ref(0)
  let anchor: MasonryAnchor | undefined
  let disposed = false
  let restoreFrame: number | undefined

  const columns = computed(() =>
    Math.max(1, Math.floor((containerWidth.value + IMAGE_GAP) / (imageWidth.value + IMAGE_GAP))),
  )
  const columnWidth = computed(() =>
    Math.max(1, (containerWidth.value - (columns.value - 1) * IMAGE_GAP) / columns.value),
  )
  const itemIndexes = computed(() => new Map(items.value.map((item, index) => [item.key, index])))

  function visibleAnchor(instance: MasonryVirtualizer): MasonryAnchor | undefined {
    const offset = instance.scrollOffset ?? 0
    const top = offset + scrollPaddingStart
    const bottom = offset + (instance.scrollRect?.height ?? 0)
    const candidates = instance
      .getVirtualItems()
      .filter((item) => item.end > top && item.start < bottom)
    const nearest = candidates.reduce<VirtualItem | undefined>(
      (current, item) =>
        !current || Math.abs(item.start - top) < Math.abs(current.start - top) ? item : current,
      undefined,
    )
    const key = nearest && items.value[nearest.index]?.key
    return nearest && key ? { key, offset: nearest.start - offset } : undefined
  }

  const options = computed(() => ({
    enabled: root.value !== null && containerWidth.value > 0,
    count: items.value.length,
    lanes: columns.value,
    gap: IMAGE_GAP,
    scrollMargin: scrollMargin.value,
    scrollPaddingStart,
    estimateSize: (index: number) => columnWidth.value / (items.value[index]?.aspectRatio ?? 1),
    getItemKey: (index: number) => items.value[index]?.key ?? index,
    overscan,
    onChange: (instance: MasonryVirtualizer, sync: boolean) => {
      if (sync || !anchor) anchor = visibleAnchor(instance)
    },
  }))
  const virtualizer = viewport
    ? useVirtualizer(computed(() => ({ ...options.value, getScrollElement: () => viewport.value })))
    : useWindowVirtualizer<HTMLElement>(options)

  const totalHeight = computed(() => virtualizer.value.getTotalSize())
  const renderedItems = computed(() => {
    const instance = virtualizer.value
    const height = instance.scrollRect?.height ?? 0
    const buffer = Math.max(600, height * 0.75)
    const top = instance.scrollOffset ?? 0
    const bottom = top + height
    const emptyColumns = centerWhenSparse ? Math.max(0, columns.value - items.value.length) : 0
    const columnStep = columnWidth.value + IMAGE_GAP
    const leftOffset = (emptyColumns * columnStep) / 2
    // 极长图会拉大库返回的连续索引范围，按实际区间过滤，保持挂载数量受控。
    return instance.getVirtualItems().flatMap((position) => {
      const item = items.value[position.index]
      if (!item) return []
      if (position.end < top - buffer || position.start > bottom + buffer) return []
      const left = leftOffset + position.lane * columnStep
      const y = position.start - scrollMargin.value
      return [
        {
          item,
          style: {
            width: `${String(columnWidth.value)}px`,
            height: `${String(position.size)}px`,
            transform: `translate(${String(left)}px, ${String(y)}px)`,
          },
        },
      ]
    })
  })

  async function restorePosition(position: MasonryAnchor): Promise<void> {
    await nextTick()
    if (disposed) return
    const index = itemIndexes.value.get(position.key)
    if (index === undefined) return
    virtualizer.value.scrollToIndex(index, { align: 'start' })
    if (restoreFrame !== undefined) cancelAnimationFrame(restoreFrame)
    restoreFrame = requestAnimationFrame(() => {
      const item = virtualizer.value.getVirtualItems().find((entry) => entry.index === index)
      if (item) {
        virtualizer.value.scrollToOffset(item.start - position.offset)
        anchor = position
      }
    })
  }

  function updateGeometry(): void {
    if (!root.value) return
    containerWidth.value = root.value.clientWidth
    scrollMargin.value = viewport ? 0 : root.value.getBoundingClientRect().top + window.scrollY
  }

  // 只在图片身份、比例或容器几何变化时重排，忽略其他作品信息的刷新。
  watch(
    [
      columnWidth,
      columns,
      scrollMargin,
      () => items.value.map((item) => `${item.key}:${String(item.aspectRatio)}`).join(','),
    ],
    (_layout, [previousWidth]) => {
      const previous = anchor
      virtualizer.value.measure()
      if (previous && containerWidth.value > 0 && previousWidth > 1) void restorePosition(previous)
    },
    { flush: 'post' },
  )
  useResizeObserver(root, updateGeometry)
  watch(
    root,
    (element) => {
      if (!element) return
      const position = anchor ?? initialAnchor
      updateGeometry()
      if (position) void restorePosition(position)
    },
    { flush: 'post' },
  )
  onBeforeUnmount(() => {
    disposed = true
    if (restoreFrame !== undefined) cancelAnimationFrame(restoreFrame)
  })

  return {
    renderedItems,
    totalHeight,
    getAnchor: () => visibleAnchor(virtualizer.value) ?? anchor,
  }
}
