import { useLocalStorage } from '@vueuse/core'
import { readonly, type Ref } from 'vue'

const MAX_HISTORY_ITEMS = 50

interface InputHistory {
  items: Readonly<Ref<readonly string[]>>
  record: (value: string) => void
  remove: (value: string) => void
}

export function useInputHistory(scope: string): InputHistory {
  const items = useLocalStorage<string[]>(`piperch.input-history.${scope}`, [])

  function record(value: string): void {
    const input = value.trim()
    if (!input) return
    items.value = [input, ...items.value.filter((item) => item !== input)].slice(
      0,
      MAX_HISTORY_ITEMS,
    )
  }

  function remove(value: string): void {
    items.value = items.value.filter((item) => item !== value)
  }

  return { items: readonly(items), record, remove }
}
