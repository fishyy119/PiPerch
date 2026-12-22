import SelectionArea, { type SelectionEvent } from '@viselect/vanilla'
import { onBeforeUnmount, type Ref, watch } from 'vue'

const SELECTABLE_SELECTOR = '[data-selection-id]'
const REMOVING_CLASS = 'selection-area--removing'
const IGNORED_START_SELECTOR = 'button, input, select, textarea, [data-selection-ignore]'

let nextScopeId = 0

interface MarqueeSelectionOptions<Item> {
  selectedItems: () => readonly Item[]
  setSelectedItems: (items: readonly Item[]) => void
  getKey: (item: Item) => string
  resolveItem: (element: HTMLElement) => Item | undefined
  enabled?: () => boolean
  canStart?: (event: MouseEvent) => boolean
}

export interface MarqueeSelection {
  handleClick: (event: MouseEvent) => void
  reset: () => void
}

function mergeMarqueeSelection<Item>(
  initial: readonly Item[],
  intersecting: readonly Item[],
  getKey: (item: Item) => string,
  removing: boolean,
): Item[] {
  const next = new Map(initial.map((item) => [getKey(item), item]))
  for (const item of intersecting) {
    const key = getKey(item)
    if (removing) next.delete(key)
    else next.set(key, item)
  }
  return [...next.values()]
}

export function useMarqueeSelection<Item>(
  root: Ref<HTMLElement | null>,
  options: MarqueeSelectionOptions<Item>,
): MarqueeSelection {
  const scopeId = `marquee-${String(nextScopeId++)}`
  let selectionRoot: HTMLElement | null = null
  let selectionArea: SelectionArea | null = null
  let initialItems: Item[] = []
  let intersectingItems: Item[] = []
  let active = false
  let removing = false
  let suppressClick = false
  let suppressClickTimer: ReturnType<typeof setTimeout> | null = null

  function isEnabled(): boolean {
    return options.enabled?.() ?? true
  }

  function applySelection(): void {
    if (!active) return
    // 普通框选追加，按住 Shift 时从初始选择中移除。
    options.setSelectedItems(
      mergeMarqueeSelection(initialItems, intersectingItems, options.getKey, removing),
    )
  }

  function selectionItems(elements: Element[]): Item[] {
    return elements.flatMap((element) => {
      if (!(element instanceof HTMLElement)) return []
      const item = options.resolveItem(element)
      return item === undefined ? [] : [item]
    })
  }

  function setRemoving(value: boolean): void {
    removing = value
    selectionArea?.getSelectionArea().classList.toggle(REMOVING_CLASS, value)
    applySelection()
  }

  function handleModifierChange(event: KeyboardEvent): void {
    if (event.key === 'Shift') setRemoving(event.type === 'keydown')
  }

  function stopInteraction(): void {
    window.removeEventListener('keydown', handleModifierChange)
    window.removeEventListener('keyup', handleModifierChange)
    active = false
    initialItems = []
    intersectingItems = []
    setRemoving(false)
  }

  function clearClickSuppression(): void {
    suppressClick = false
    if (suppressClickTimer !== null) {
      clearTimeout(suppressClickTimer)
      suppressClickTimer = null
    }
  }

  function armClickSuppression(): void {
    clearClickSuppression()
    suppressClick = true
    suppressClickTimer = setTimeout(clearClickSuppression, 0)
  }

  function handleClick(event: MouseEvent): void {
    if (!suppressClick) return
    event.preventDefault()
    event.stopPropagation()
    clearClickSuppression()
  }

  function handleBeforeStart({ event, selection: area }: SelectionEvent): false | undefined {
    const target = event?.target
    if (
      !isEnabled() ||
      !(event instanceof MouseEvent) ||
      !(target instanceof Element) ||
      target.closest(IGNORED_START_SELECTOR) ||
      (target.closest('a, img') && !target.closest(SELECTABLE_SELECTOR)) ||
      options.canStart?.(event) === false
    ) {
      return false
    }
    area.clearSelection(true, true)
  }

  function handleStart({ event }: SelectionEvent): void {
    initialItems = [...options.selectedItems()]
    intersectingItems = []
    active = true
    setRemoving(event instanceof MouseEvent && event.shiftKey)
    window.addEventListener('keydown', handleModifierChange)
    window.addEventListener('keyup', handleModifierChange)
  }

  function handleMove({ store }: SelectionEvent): void {
    if (!active) return
    intersectingItems = selectionItems(store.selected)
    applySelection()
  }

  function handleStop({ store }: SelectionEvent): void {
    if (!active) return
    intersectingItems = selectionItems(store.selected)
    applySelection()
    armClickSuppression()
    stopInteraction()
  }

  function destroySelectionArea(): void {
    stopInteraction()
    clearClickSuppression()
    selectionArea?.destroy()
    selectionArea = null
    if (selectionRoot?.dataset.marqueeSelectionScope === scopeId) {
      delete selectionRoot.dataset.marqueeSelectionScope
    }
    selectionRoot = null
  }

  function createSelectionArea(element: HTMLElement): void {
    destroySelectionArea()
    selectionRoot = element
    element.dataset.marqueeSelectionScope = scopeId
    selectionArea = new SelectionArea({
      container: document.body,
      selectables: `[data-marquee-selection-scope="${scopeId}"] ${SELECTABLE_SELECTOR}`,
      startAreas: [element],
      boundaries: [document.documentElement],
      selectionContainerClass: 'selection-area-container',
      behaviour: {
        intersect: 'touch',
        overlap: 'keep',
        startThreshold: { x: 5, y: 5 },
        scrolling: { startScrollMargins: { x: 0, y: 72 } },
      },
      features: {
        range: false,
        touch: false,
        singleTap: { allow: false },
      },
    })
      .on('beforestart', handleBeforeStart)
      .on('start', handleStart)
      .on('move', handleMove)
      .on('stop', handleStop)

    if (!isEnabled()) selectionArea.disable()
  }

  function reset(): void {
    selectionArea?.cancel()
    selectionArea?.clearSelection(true, true)
    stopInteraction()
    clearClickSuppression()
  }

  watch(root, (element) => {
    if (element) createSelectionArea(element)
    else destroySelectionArea()
  })
  watch(
    () => isEnabled(),
    (enabled) => {
      if (!selectionArea) return
      if (enabled) selectionArea.enable()
      else {
        reset()
        selectionArea.disable()
      }
    },
  )
  onBeforeUnmount(destroySelectionArea)

  return { handleClick, reset }
}
