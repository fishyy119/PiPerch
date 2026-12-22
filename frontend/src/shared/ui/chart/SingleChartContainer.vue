<script setup lang="ts" generic="T">
import type { SingleContainerConfigInterface } from '@unovis/ts/containers/single-container/config'
import VisSingleContainer from '@unovis/vue/containers/single-container'
import { objectOmit } from '@vueuse/core'
import { useForwardProps } from 'reka-ui'
import { computed } from 'vue'

import { type ClassValue, cn } from '../cn'

const props = withDefaults(
  defineProps<SingleContainerConfigInterface<T> & { data: T; class?: ClassValue }>(),
  { duration: 0 },
)
const forwarded = useForwardProps(computed(() => objectOmit(props, ['class'])))
</script>

<template>
  <VisSingleContainer
    v-bind="forwarded"
    :class="
      cn(
        'aspect-square max-h-[min(42rem,75vh)] min-w-0 select-none',
        '[&>svg]:absolute [&>svg]:inset-0',
        props.class,
      )
    "
  >
    <slot />
  </VisSingleContainer>
</template>
