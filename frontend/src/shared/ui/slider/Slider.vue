<script setup lang="ts">
import { reactivePick } from '@vueuse/core'
import {
  SliderRange,
  SliderRoot,
  type SliderRootProps,
  SliderThumb,
  SliderTrack,
  useForwardProps,
} from 'reka-ui'
import { computed, ref, watch } from 'vue'

import { type ClassValue, cn } from '../cn'

defineOptions({ inheritAttrs: false })

defineSlots<{
  value?: (props: { value: number }) => unknown
}>()

type SliderProps = Pick<SliderRootProps, 'min' | 'max' | 'step' | 'disabled'>

const props = defineProps<SliderProps & { class?: ClassValue }>()

const forwarded = useForwardProps(
  reactivePick(props, 'min', 'max', 'step', 'disabled') as SliderProps,
)
const [model, modelModifiers] = defineModel<number, 'lazy'>({ default: 0 })
const emit = defineEmits<{ commit: [value: number] }>()
const draftValue = ref(model.value)

watch(model, (nextValue) => {
  draftValue.value = nextValue
})

const currentValue = computed(() => (modelModifiers.lazy ? draftValue.value : model.value))
const values = computed<number[]>({
  get: () => [currentValue.value],
  set: (nextValues) => {
    const nextValue = nextValues[0]
    if (nextValue === undefined) return
    draftValue.value = nextValue
    if (!modelModifiers.lazy) model.value = nextValue
  },
})

function commitValue(nextValues: number[] | undefined): void {
  const nextValue = nextValues?.[0]
  if (nextValue === undefined) return
  if (modelModifiers.lazy) model.value = nextValue
  emit('commit', nextValue)
}
</script>

<template>
  <SliderRoot
    v-bind="{ ...$attrs, ...forwarded }"
    v-model="values"
    :class="
      cn(
        'relative flex h-5 touch-none items-center select-none',
        'data-disabled:cursor-not-allowed data-disabled:opacity-50',
        props.class,
      )
    "
    @value-commit="commitValue"
  >
    <SliderTrack class="relative h-1.5 grow overflow-hidden rounded-full bg-muted">
      <SliderRange class="absolute h-full bg-primary" />
    </SliderTrack>
    <SliderThumb
      :class="
        cn(
          'block size-4 cursor-grab rounded-full active:cursor-grabbing',
          'border-2 border-primary bg-background shadow-sm ring-ring transition',
          'focus-visible:ring-2 focus-visible:outline-none',
        )
      "
    />
  </SliderRoot>
  <slot name="value" :value="currentValue" />
</template>
