<script setup lang="ts">
import { Plus } from '@lucide/vue'
import { useQuery, useQueryClient } from '@tanstack/vue-query'
import { computed, ref } from 'vue'

import { createGroup as createArtworkGroup, listGroups } from '@/features/groups/groups-api'
import { groupQueryKeys, invalidateArtworkGroupData } from '@/features/library/library-query-cache'
import CreateGroupDialog from '@/shared/components/groups/CreateGroupDialog.vue'
import { errorMessage } from '@/shared/errors'
import { Button } from '@ui/button'
import { Card } from '@ui/card'
import { Checkbox } from '@ui/checkbox'
import { cn } from '@ui/cn'
import { Dialog } from '@ui/dialog'
import { toast } from '@ui/toast'

const props = defineProps<{
  initialStates: ReadonlyMap<number, MembershipState>
  busy?: boolean
}>()
const emit = defineEmits<{
  close: []
  save: [addGroupIds: number[], removeGroupIds: number[]]
}>()

type MembershipState = boolean | 'indeterminate'

const queryClient = useQueryClient()
const groupsQuery = useQuery({ queryKey: groupQueryKeys.list(), queryFn: listGroups })
const changes = ref(new Map<number, boolean>())
const createGroupOpen = ref(false)
const creatingGroup = ref(false)
const groupCards = computed(() =>
  (groupsQuery.data.value ?? []).map((group) => {
    const initialState = props.initialStates.get(group.groupId) ?? false
    const state = changes.value.get(group.groupId) ?? initialState
    return {
      ...group,
      initialState,
      state,
    }
  }),
)

function setMembership(groupId: number, initialState: MembershipState, checked: boolean) {
  if (props.busy) return
  if (checked === initialState) changes.value.delete(groupId)
  else changes.value.set(groupId, checked)
}

function save() {
  const addGroupIds: number[] = []
  const removeGroupIds: number[] = []
  for (const [groupId, checked] of changes.value) {
    if (checked) addGroupIds.push(groupId)
    else removeGroupIds.push(groupId)
  }
  emit('save', addGroupIds, removeGroupIds)
}

async function createGroup(name: string) {
  creatingGroup.value = true
  try {
    const group = await createArtworkGroup(name)
    changes.value.set(group.groupId, true)
    createGroupOpen.value = false
    await invalidateArtworkGroupData(queryClient)
    toast.success('本地分组已创建，并加入待添加分组')
  } catch (error) {
    toast.error('创建本地分组失败', { description: errorMessage(error) })
  } finally {
    creatingGroup.value = false
  }
}
</script>

<template>
  <Dialog
    open
    title="批量修改本地分组"
    content-class="flex max-h-[80vh] max-w-2xl flex-col"
    @update:open="!$event && emit('close')"
  >
    <template #header-actions>
      <Button
        variant="secondary"
        size="small"
        class="shrink-0 whitespace-nowrap"
        :disabled="busy || creatingGroup"
        @click="createGroupOpen = true"
      >
        <Plus :size="15" />添加到新分组
      </Button>
    </template>
    <div
      v-if="groupCards.length"
      class="mt-3 grid min-h-0 grid-cols-2 gap-2 overflow-y-auto overscroll-contain p-1 sm:grid-cols-3"
    >
      <Card
        v-for="group in groupCards"
        :key="group.groupId"
        :title="group.description ?? undefined"
        :class="
          cn(
            'flex min-h-10 items-center justify-between gap-2 px-2.5 py-1.5',
            busy ? 'cursor-not-allowed' : 'cursor-pointer',
          )
        "
        @click="setMembership(group.groupId, group.initialState, group.state !== true)"
      >
        <span class="min-w-0 flex-1 truncate text-sm font-medium">
          {{ group.name }}
        </span>
        <Checkbox
          as="span"
          :model-value="group.state"
          :disabled="busy"
          aria-hidden="true"
          class="pointer-events-none shrink-0"
        />
      </Card>
    </div>
    <p v-else-if="groupsQuery.error.value" class="mt-4 text-sm text-destructive">
      {{ errorMessage(groupsQuery.error.value) }}
    </p>
    <p v-else class="mt-4 text-sm text-muted-foreground">
      {{
        groupsQuery.isPending.value
          ? '正在读取本地分组…'
          : '还没有本地分组，可通过上方“添加到新分组”创建。'
      }}
    </p>
    <div class="mt-6 flex shrink-0 justify-end gap-2">
      <Button variant="secondary" :disabled="busy" @click="emit('close')">取消</Button>
      <Button :disabled="busy || !changes.size" @click="save">
        {{ busy ? '保存中…' : '应用修改' }}
      </Button>
    </div>
  </Dialog>

  <CreateGroupDialog
    :open="createGroupOpen"
    description="创建分组后会自动加入本次批量操作的待添加分组。"
    :busy="creatingGroup"
    @close="createGroupOpen = false"
    @save="createGroup"
  />
</template>
