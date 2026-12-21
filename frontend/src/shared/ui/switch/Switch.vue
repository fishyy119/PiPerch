<script setup lang="ts">
import { SwitchRoot, SwitchThumb, useForwardProps } from 'reka-ui'

import { type ClassValue, cn } from '../cn'

const props = defineProps<{ disabled?: boolean; class?: ClassValue }>()
const forwarded = useForwardProps(() => ({ disabled: props.disabled }))
const model = defineModel<boolean>({ default: false })
</script>

<template>
  <SwitchRoot
    v-bind="forwarded"
    v-model="model"
    :class="
      cn(
        'relative inline-flex h-6 w-11 cursor-pointer items-center rounded-full',
        'bg-input transition data-[state=checked]:bg-primary',
        'disabled:cursor-not-allowed disabled:opacity-50',
        props.class,
      )
    "
  >
    <SwitchThumb
      class="pointer-events-none block size-5 translate-x-0.5 rounded-full bg-background shadow-sm transition-transform data-[state=checked]:translate-x-5"
    />
  </SwitchRoot>
</template>
