<script setup lang="ts">
import { computed, ref, watch } from 'vue'

import type { ArtworkGroup } from '@/features/groups/groups-api'
import { Button } from '@ui/button'
import { Dialog } from '@ui/dialog'
import { Input } from '@ui/input'
import { Textarea } from '@ui/textarea'

const MAX_GROUP_DESCRIPTION_LENGTH = 200

const props = defineProps<{
  open: boolean
  group: Pick<ArtworkGroup, 'name' | 'description'> | null
  busy: boolean
}>()
const emit = defineEmits<{
  close: []
  save: [name: string, description: string | null]
}>()

const name = ref('')
const description = ref('')
const descriptionTooLong = computed(
  () => Array.from(description.value.trim()).length > MAX_GROUP_DESCRIPTION_LENGTH,
)

watch(
  () => props.open,
  (open) => {
    if (!open) return
    name.value = props.group?.name ?? ''
    description.value = props.group?.description ?? ''
  },
  { immediate: true },
)

function save() {
  const normalizedName = name.value.trim()
  if (props.busy || !normalizedName || descriptionTooLong.value) return
  emit('save', normalizedName, description.value.trim() || null)
}
</script>

<template>
  <Dialog
    :open="open"
    :title="group ? '编辑本地分组' : '新增本地分组'"
    description="分组独立于收藏状态，仅用于整理本地作品。"
    @update:open="!$event && emit('close')"
  >
    <form class="mt-5 space-y-4" @submit.prevent="save">
      <div class="space-y-2">
        <label for="local-group-name" class="block text-sm font-medium">分组名称</label>
        <Input id="local-group-name" v-model="name" maxlength="20" :disabled="busy" />
      </div>
      <div class="space-y-2">
        <label for="local-group-description" class="block text-sm font-medium">介绍（选填）</label>
        <Textarea id="local-group-description" v-model="description" :disabled="busy" />
        <p v-if="descriptionTooLong" class="text-sm text-destructive">
          介绍不能超过 {{ MAX_GROUP_DESCRIPTION_LENGTH }} 个字符。
        </p>
      </div>
      <div class="flex justify-end gap-2">
        <Button type="button" variant="secondary" :disabled="busy" @click="emit('close')">
          取消
        </Button>
        <Button type="submit" :disabled="busy || !name.trim() || descriptionTooLong">
          {{ busy ? '保存中…' : '保存' }}
        </Button>
      </div>
    </form>
  </Dialog>
</template>
