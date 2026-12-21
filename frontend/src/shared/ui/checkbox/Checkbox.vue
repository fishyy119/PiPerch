<script setup lang="ts">
import { Check, Minus } from '@lucide/vue'
import { CheckboxIndicator, CheckboxRoot, useForwardProps } from 'reka-ui'

import { type ClassValue, cn } from '../cn'

const props = defineProps<{ disabled?: boolean; class?: ClassValue }>()
const forwarded = useForwardProps(() => ({ disabled: props.disabled }))
const model = defineModel<boolean | 'indeterminate'>({ default: false })
</script>

<template>
  <CheckboxRoot
    v-bind="forwarded"
    v-model="model"
    :class="
      cn(
        'grid size-5 cursor-pointer place-items-center rounded-md',
        'border border-input bg-background shadow-sm',
        'data-[state=checked]:border-primary data-[state=checked]:bg-primary data-[state=checked]:text-primary-foreground',
        'data-[state=indeterminate]:border-primary data-[state=indeterminate]:bg-primary data-[state=indeterminate]:text-primary-foreground',
        'disabled:cursor-not-allowed disabled:opacity-50',
        props.class,
      )
    "
  >
    <CheckboxIndicator>
      <Minus v-if="model === 'indeterminate'" :size="13" :stroke-width="3" />
      <Check v-else :size="13" :stroke-width="3" />
    </CheckboxIndicator>
  </CheckboxRoot>
</template>
