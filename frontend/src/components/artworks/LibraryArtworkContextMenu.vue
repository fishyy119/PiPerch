<script setup lang="ts">
import { useQueryClient } from '@tanstack/vue-query'
import { computed, ref, watch } from 'vue'

import { type ArtworkSummary, deleteArtworks } from '@/features/artworks/artworks-api'
import { notifyFavoriteUpdate } from '@/features/favorites/favorite-feedback'
import { replaceFavoriteState } from '@/features/favorites/favorites-api'
import { useGallerySelectionStore } from '@/features/gallery/gallery-selection'
import { createGroupAndAddArtwork } from '@/features/groups/group-actions'
import {
  type ArtworkGroup,
  bulkUpdateArtworkGroups,
  listGroups,
} from '@/features/groups/groups-api'
import {
  groupQueryKeys,
  invalidateArtworkData,
  invalidateArtworkGroupData,
  removeArtworkData,
} from '@/features/library/library-query-cache'
import { errorMessage } from '@/shared/errors'
import { ConfirmDialog } from '@ui/confirm-dialog'
import { ContextMenu, type ContextMenuOption } from '@ui/context-menu'
import { toast } from '@ui/toast'

import CreateGroupDialog from '../CreateGroupDialog.vue'

const props = defineProps<{ artwork: ArtworkSummary }>()
const open = defineModel<boolean>('open', { default: false })
const queryClient = useQueryClient()
const selection = useGallerySelectionStore()
const groups = ref<ArtworkGroup[]>([])
const createGroupOpen = ref(false)
const deleteOpen = ref(false)
const actionPending = ref(false)

const availableGroups = computed(() =>
  groups.value.filter((group) => !props.artwork.groupIds.includes(group.groupId)),
)
const currentGroups = computed(() =>
  groups.value.filter((group) => props.artwork.groupIds.includes(group.groupId)),
)
const contextItems = computed<ContextMenuOption[]>(() => [
  {
    value: 'favorite',
    label: props.artwork.isFavorite ? '取消收藏' : '收藏',
    disabled: actionPending.value,
  },
  {
    value: 'add-group',
    label: '添加到分组',
    children: [
      {
        value: 'add-group:new',
        label: '添加到新分组',
        disabled: actionPending.value,
      },
      ...availableGroups.value.map((group, index) => ({
        value: `add-group:${String(group.groupId)}`,
        label: group.name,
        title: group.description,
        disabled: actionPending.value,
        keepOpen: true,
        separatorBefore: index === 0,
      })),
    ],
  },
  ...(currentGroups.value.length === 0
    ? []
    : [
        {
          value: 'remove-group',
          label: '移除出分组',
          children: currentGroups.value.map((group) => ({
            value: `remove-group:${String(group.groupId)}`,
            label: group.name,
            title: group.description,
            disabled: actionPending.value,
            keepOpen: true,
          })),
        },
      ]),
  {
    value: 'delete',
    label: props.artwork.isFavorite ? '永久删除（请先取消收藏）' : '永久删除',
    disabled: actionPending.value || props.artwork.isFavorite,
    danger: true,
    separatorBefore: true,
  },
])

watch(open, (isOpen) => {
  if (!isOpen) return
  void loadGroups()
})

async function loadGroups(): Promise<void> {
  try {
    groups.value = await queryClient.query({
      queryKey: groupQueryKeys.list(),
      queryFn: listGroups,
    })
  } catch (error) {
    toast.error('读取本地分组失败', { description: errorMessage(error) })
  }
}

async function toggleFavorite(): Promise<void> {
  if (actionPending.value) return
  actionPending.value = true
  try {
    const favoriteState = await replaceFavoriteState(
      props.artwork.localArtworkId,
      !props.artwork.isFavorite,
    )
    await invalidateArtworkData(queryClient)
    notifyFavoriteUpdate(favoriteState, props.artwork.source)
  } catch (error) {
    toast.error('更新收藏失败', { description: errorMessage(error) })
  } finally {
    actionPending.value = false
  }
}

async function changeGroup(groupId: number, mode: 'add' | 'remove'): Promise<void> {
  if (actionPending.value) return
  actionPending.value = true
  try {
    await bulkUpdateArtworkGroups(
      [props.artwork.localArtworkId],
      mode === 'add' ? [groupId] : [],
      mode === 'remove' ? [groupId] : [],
    )
    await invalidateArtworkGroupData(queryClient)
    toast.success(mode === 'add' ? '已添加到本地分组' : '已从本地分组移除')
  } catch (error) {
    toast.error('修改本地分组失败', { description: errorMessage(error) })
  } finally {
    actionPending.value = false
  }
}

async function createAndAddGroup(name: string): Promise<void> {
  if (actionPending.value) return
  actionPending.value = true
  try {
    await createGroupAndAddArtwork({
      localArtworkId: props.artwork.localArtworkId,
      name,
    })
    createGroupOpen.value = false
    await invalidateArtworkGroupData(queryClient)
    toast.success('已创建本地分组并添加作品')
  } catch (error) {
    await invalidateArtworkGroupData(queryClient)
    toast.error('添加到新分组失败', { description: errorMessage(error) })
  } finally {
    actionPending.value = false
  }
}

async function deleteCurrentArtwork(): Promise<void> {
  if (actionPending.value) return
  const localArtworkId = props.artwork.localArtworkId
  actionPending.value = true
  try {
    await deleteArtworks({ mode: 'single', localArtworkId })
    deleteOpen.value = false
    selection.setSelected(
      selection.selectedIds.filter((selectedArtworkId) => selectedArtworkId !== localArtworkId),
    )
    removeArtworkData(queryClient, localArtworkId)
    await invalidateArtworkGroupData(queryClient)
    toast.success('作品已永久删除')
  } catch (error) {
    toast.error('永久删除作品失败', { description: errorMessage(error) })
  } finally {
    actionPending.value = false
  }
}

function handleAction(action: string): void {
  if (action === 'favorite') void toggleFavorite()
  else if (action === 'delete') deleteOpen.value = true
  else if (action === 'add-group:new') createGroupOpen.value = true
  else if (action.startsWith('add-group:')) {
    void changeGroup(Number(action.slice('add-group:'.length)), 'add')
  } else if (action.startsWith('remove-group:')) {
    void changeGroup(Number(action.slice('remove-group:'.length)), 'remove')
  }
}
</script>

<template>
  <ContextMenu v-model:open="open" :items="contextItems" @select="handleAction">
    <slot />
  </ContextMenu>

  <CreateGroupDialog
    v-if="createGroupOpen"
    :open="true"
    :description="`创建本地分组，并将“${artwork.title}”添加到该分组，不影响收藏状态。`"
    :busy="actionPending"
    @close="createGroupOpen = false"
    @save="createAndAddGroup"
  />

  <ConfirmDialog
    v-if="deleteOpen"
    :open="true"
    title="永久删除作品"
    :description="`将永久删除“${artwork.title}”的作品记录和本地文件。此操作无法撤销。`"
    confirm-text="永久删除"
    :busy="actionPending"
    @close="deleteOpen = false"
    @confirm="deleteCurrentArtwork"
  />
</template>
