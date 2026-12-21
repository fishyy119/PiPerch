<script setup lang="ts">
import { type ClassValue, cn } from '../cn'

const props = defineProps<{ class?: ClassValue }>()
const model = defineModel<string>({ default: '' })
</script>

<template>
  <textarea
    v-model="model"
    :class="
      cn(
        'min-h-24 w-full rounded-xl border border-input bg-background',
        'px-3 py-2 text-foreground disabled:cursor-not-allowed disabled:opacity-50',
        props.class,
      )
    "
  />
</template>
