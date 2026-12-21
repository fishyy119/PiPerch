<script setup lang="ts">
import { reactivePick } from '@vueuse/core'
import {
  HoverCardContent,
  HoverCardPortal,
  HoverCardRoot,
  HoverCardTrigger,
  useForwardProps,
} from 'reka-ui'

import { type ClassValue, cn } from '../cn'

const props = withDefaults(
  defineProps<{
    side?: 'top' | 'right' | 'bottom' | 'left'
    align?: 'start' | 'center' | 'end'
    openDelay?: number
    closeDelay?: number
    sideOffset?: number
    sideFlip?: boolean
    collisionPadding?: number
    enableTouch?: boolean
    class?: ClassValue
    contentClass?: ClassValue
  }>(),
  {
    side: 'right',
    align: 'start',
    openDelay: 200,
    closeDelay: 150,
    sideOffset: 8,
    collisionPadding: 16,
  },
)

const rootProps = useForwardProps(reactivePick(props, 'openDelay', 'closeDelay', 'enableTouch'))
const contentProps = useForwardProps(
  reactivePick(props, 'side', 'align', 'sideOffset', 'sideFlip', 'collisionPadding'),
)
const open = defineModel<boolean>('open', { default: false })
</script>

<template>
  <HoverCardRoot v-slot="{ open: currentOpen }" v-bind="rootProps" v-model:open="open">
    <HoverCardTrigger as-child>
      <slot name="trigger" :open="currentOpen" />
    </HoverCardTrigger>
    <HoverCardPortal>
      <HoverCardContent
        v-bind="contentProps"
        :class="
          cn(
            'z-60 origin-(--reka-hover-card-content-transform-origin) rounded-xl',
            'border border-border bg-popover text-popover-foreground shadow-2xl',
            contentClass,
            props.class,
          )
        "
        data-app-floating-content
        data-app-hover-card-content
      >
        <slot :open="currentOpen" />
      </HoverCardContent>
    </HoverCardPortal>
  </HoverCardRoot>
</template>
