<script setup lang="ts">
import { useDark } from '@vueuse/core'
import { ConfigProvider, TooltipProvider } from 'reka-ui'
import { RouterView } from 'vue-router'

import { ToastHost } from '@ui/toast'

useDark({ storageKey: null })
</script>

<template>
  <ConfigProvider>
    <TooltipProvider :delay-duration="400" :skip-delay-duration="150">
      <RouterView />
      <ToastHost />
    </TooltipProvider>
  </ConfigProvider>
</template>
