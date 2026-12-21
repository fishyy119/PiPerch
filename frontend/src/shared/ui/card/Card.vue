<script setup lang="ts">
import { type ClassValue, cn } from '../cn'

const props = withDefaults(
  defineProps<{
    as?: 'div' | 'section' | 'article' | 'aside' | 'form' | 'button'
    class?: ClassValue
  }>(),
  { as: 'div' },
)
</script>

<template>
  <component
    :is="as"
    :class="
      cn(
        'rounded-xl border border-border bg-card text-card-foreground',
        'shadow-sm shadow-foreground/8 dark:shadow-background/40',
        props.class,
      )
    "
  >
    <slot />
  </component>
</template>
