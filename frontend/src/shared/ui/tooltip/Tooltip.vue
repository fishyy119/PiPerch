<script setup lang="ts">
import { reactivePick } from '@vueuse/core'
import {
  TooltipArrow,
  TooltipContent,
  type TooltipContentProps,
  TooltipPortal,
  TooltipRoot,
  TooltipTrigger,
  useForwardProps,
} from 'reka-ui'

import { type ClassValue, cn } from '../cn'

type ContentProps = Pick<TooltipContentProps, 'side' | 'align'>

const props = withDefaults(
  defineProps<
    ContentProps & {
      content?: string
      disabled?: boolean
      delay?: number | undefined
      class?: ClassValue
    }
  >(),
  { content: '', delay: undefined },
)
const rootProps = useForwardProps(() => ({ disabled: props.disabled }))
const contentProps = useForwardProps(reactivePick(props, 'side', 'align') as ContentProps)
</script>

<template>
  <TooltipRoot v-bind="delay === undefined ? rootProps : { ...rootProps, delayDuration: delay }">
    <TooltipTrigger as-child>
      <slot />
    </TooltipTrigger>
    <TooltipPortal>
      <TooltipContent
        v-bind="contentProps"
        :class="
          cn(
            'z-70 max-w-72 origin-(--reka-tooltip-content-transform-origin) rounded-lg',
            'bg-foreground px-2.5 py-1.5 text-xs text-background shadow-lg',
            props.class,
          )
        "
        data-app-floating-content
        :side-offset="6"
      >
        <slot name="content">{{ content }}</slot>
        <TooltipArrow class="fill-foreground" :width="8" :height="4" />
      </TooltipContent>
    </TooltipPortal>
  </TooltipRoot>
</template>
