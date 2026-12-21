<script setup lang="ts">
import { reactivePick } from '@vueuse/core'
import {
  PopoverContent,
  type PopoverContentProps,
  PopoverPortal,
  PopoverRoot,
  PopoverTrigger,
  useForwardProps,
} from 'reka-ui'

import { type ClassValue, cn } from '../cn'

type ContentProps = Pick<PopoverContentProps, 'side' | 'align' | 'prioritizePosition'>

const props = defineProps<
  ContentProps & {
    modal?: boolean
    class?: ClassValue
    contentClass?: ClassValue
  }
>()

const rootProps = useForwardProps(() => ({ modal: props.modal }))
const contentProps = useForwardProps(
  reactivePick(props, 'side', 'align', 'prioritizePosition') as ContentProps,
)
const open = defineModel<boolean>('open', { default: false })
</script>

<template>
  <PopoverRoot v-bind="rootProps" v-model:open="open">
    <PopoverTrigger as-child>
      <slot name="trigger" />
    </PopoverTrigger>
    <PopoverPortal>
      <PopoverContent
        v-bind="contentProps"
        :class="
          cn(
            'z-50 w-72 origin-(--reka-popover-content-transform-origin) rounded-xl',
            'border border-border bg-popover p-4 text-popover-foreground shadow-xl',
            contentClass,
            props.class,
          )
        "
        data-app-floating-content
        :side-offset="6"
      >
        <slot :close="() => (open = false)" />
      </PopoverContent>
    </PopoverPortal>
  </PopoverRoot>
</template>
