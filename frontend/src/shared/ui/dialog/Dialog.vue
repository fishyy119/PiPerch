<script setup lang="ts">
import {
  DialogContent,
  DialogDescription,
  DialogOverlay,
  DialogPortal,
  DialogRoot,
  DialogTitle,
  DialogTrigger,
  useForwardProps,
} from 'reka-ui'

import { type ClassValue, cn } from '../cn'
import {
  type DialogContentVariants,
  dialogContentVariants,
  dialogOverlayVariants,
} from './variants'

const props = withDefaults(
  defineProps<{
    title?: string
    description?: string
    position?: NonNullable<DialogContentVariants['position']>
    modal?: boolean
    class?: ClassValue
    contentClass?: ClassValue
    overlayClass?: ClassValue
    titleClass?: ClassValue
  }>(),
  { title: '', description: '', position: 'center' },
)

const rootProps = useForwardProps(() => ({ modal: props.modal }))
const open = defineModel<boolean>('open', { default: false })

function close(): void {
  open.value = false
}
</script>

<template>
  <DialogRoot v-bind="rootProps" v-model:open="open">
    <DialogTrigger v-if="$slots.trigger" as-child>
      <slot name="trigger" />
    </DialogTrigger>
    <DialogPortal>
      <Transition
        enter-active-class="transition duration-150 ease-out"
        enter-from-class="opacity-0"
        enter-to-class="opacity-100"
        leave-active-class="transition duration-100 ease-in"
        leave-from-class="opacity-100"
        leave-to-class="opacity-0"
      >
        <DialogOverlay
          v-if="open"
          force-mount
          :class="cn(dialogOverlayVariants({ position }), overlayClass)"
        />
      </Transition>
      <Transition
        enter-active-class="transition duration-150 ease-out"
        enter-from-class="opacity-0"
        enter-to-class="opacity-100"
        leave-active-class="transition duration-100 ease-in"
        leave-from-class="opacity-100"
        leave-to-class="opacity-0"
      >
        <DialogContent
          v-if="open"
          force-mount
          :class="cn(dialogContentVariants({ position }), contentClass, props.class)"
        >
          <div
            v-if="title || $slots.title || $slots['header-actions']"
            :class="
              cn(
                $slots['header-actions']
                  ? 'flex shrink-0 items-center justify-between gap-3'
                  : 'contents',
              )
            "
          >
            <DialogTitle v-if="title || $slots.title" :class="cn('font-semibold', titleClass)">
              <slot name="title">{{ title }}</slot>
            </DialogTitle>
            <slot name="header-actions" />
          </div>
          <DialogDescription
            v-if="description || $slots.description"
            class="mt-2 text-sm leading-6 text-muted-foreground"
          >
            <slot name="description">{{ description }}</slot>
          </DialogDescription>
          <slot :close="close" />
        </DialogContent>
      </Transition>
    </DialogPortal>
  </DialogRoot>
</template>
