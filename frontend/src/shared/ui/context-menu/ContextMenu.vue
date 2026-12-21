<script setup lang="ts">
import { ContextMenuContent, ContextMenuPortal, ContextMenuRoot, ContextMenuTrigger } from 'reka-ui'

import { type ClassValue, cn } from '../cn'
import ContextMenuItems from './ContextMenuItems.vue'

export interface ContextMenuOption {
  value: string
  label: string
  title?: string | null
  disabled?: boolean
  danger?: boolean
  keepOpen?: boolean
  separatorBefore?: boolean
  children?: readonly ContextMenuOption[]
}

const props = defineProps<{ items: readonly ContextMenuOption[]; class?: ClassValue }>()
const open = defineModel<boolean>('open', { default: false })
const emit = defineEmits<{ select: [value: string] }>()
</script>

<template>
  <ContextMenuRoot v-model:open="open">
    <ContextMenuTrigger as-child>
      <slot />
    </ContextMenuTrigger>
    <ContextMenuPortal>
      <ContextMenuContent
        :class="
          cn(
            'z-50 min-w-48 origin-(--reka-context-menu-content-transform-origin) rounded-xl',
            'border border-border bg-popover p-1 text-popover-foreground shadow-xl',
            props.class,
          )
        "
        data-app-floating-content
      >
        <ContextMenuItems :items="items" @select="emit('select', $event)" />
      </ContextMenuContent>
    </ContextMenuPortal>
  </ContextMenuRoot>
</template>
