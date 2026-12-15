<script setup lang="ts">
import { TabsContent, TabsList, TabsRoot, TabsTrigger } from 'reka-ui'

import { cn } from '@ui/cn'

export interface TabOption {
  value: string
  label: string
  disabled?: boolean
}

defineProps<{
  items: readonly TabOption[]
  teleportTo?: string
}>()
const model = defineModel<string>({ required: true })
</script>

<template>
  <TabsRoot v-model="model">
    <Teleport :to="teleportTo ?? 'body'" :disabled="teleportTo === undefined" defer>
      <TabsList
        :class="cn('inline-flex rounded-xl bg-muted p-1', { 'mr-auto': teleportTo !== undefined })"
      >
        <TabsTrigger
          v-for="item in items"
          :key="item.value"
          :value="item.value"
          :disabled="item.disabled === true"
          :class="
            cn(
              'min-h-8 cursor-pointer rounded-lg px-3',
              'text-sm font-medium text-muted-foreground transition',
              'data-[state=active]:bg-background data-[state=active]:text-foreground',
              'data-[state=inactive]:enabled:hover:bg-background/60 data-[state=inactive]:enabled:hover:text-foreground',
              'data-disabled:cursor-not-allowed data-disabled:opacity-50',
            )
          "
        >
          {{ item.label }}
        </TabsTrigger>
      </TabsList>
      <slot name="actions" />
    </Teleport>

    <TabsContent
      v-for="item in items"
      :key="item.value"
      :value="item.value"
      :class="cn({ 'mt-4': teleportTo === undefined })"
    >
      <slot :name="item.value" :item="item">
        <slot :item="item" />
      </slot>
    </TabsContent>
  </TabsRoot>
</template>
