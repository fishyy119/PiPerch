<script setup lang="ts">
import { cn } from '@ui/cn'

defineProps<{ active: boolean }>()
</script>

<template>
  <button
    type="button"
    :class="
      cn(
        'inline-flex min-h-8 items-center gap-1.5 rounded-full border px-3 py-1',
        'cursor-pointer text-[0.8125rem] transition',
        active
          ? 'border-primary bg-primary/10 text-primary'
          : 'border-border bg-card hover:border-primary hover:text-primary',
      )
    "
  >
    <slot />
  </button>
</template>
