<script setup lang="ts">
import { UserRound } from '@lucide/vue'
import { ref } from 'vue'

import type { AuthorSummary } from '@/features/authors/author-api'
import { cn } from '@ui/cn'
import { ManagedImage } from '@ui/image'

withDefaults(
  defineProps<{
    users: readonly AuthorSummary[]
    selectedUserId: number | null
    emptyMessage?: string
    showId?: boolean
  }>(),
  { emptyMessage: '当前账号没有已关注作者。', showId: false },
)

const emit = defineEmits<{
  select: [user: AuthorSummary]
}>()

const failedAvatars = ref(new Set<number>())
function markAvatarUnavailable(userId: number) {
  failedAvatars.value = new Set([...failedAvatars.value, userId])
}
</script>

<template>
  <div
    v-if="users.length"
    class="grid grid-cols-[repeat(auto-fit,minmax(min(100%,13rem),1fr))] gap-2.5"
  >
    <button
      v-for="user in users"
      :key="user.userId"
      type="button"
      :class="
        cn(
          'flex min-w-0 items-center gap-3 rounded-xl border p-2.5 text-left',
          'cursor-pointer transition hover:border-primary/50 hover:bg-accent',
          selectedUserId === user.userId ? 'border-primary bg-accent ring-1 ring-primary' : '',
        )
      "
      @click="emit('select', user)"
    >
      <span
        class="grid size-11 shrink-0 place-items-center overflow-hidden rounded-full bg-muted text-muted-foreground"
      >
        <ManagedImage
          v-if="user.avatarUrl && !failedAvatars.has(user.userId)"
          class="size-full object-cover"
          :src="user.avatarUrl"
          alt=""
          loading="lazy"
          @error="markAvatarUnavailable(user.userId)"
        />
        <UserRound v-else :size="20" />
      </span>
      <span class="min-w-0">
        <strong class="block truncate text-sm">{{ user.name }}</strong>
        <span v-if="showId" class="mt-0.5 block text-xs text-muted-foreground">{{
          user.userId
        }}</span>
      </span>
    </button>
  </div>
  <p v-else class="py-5 text-center text-sm text-muted-foreground">{{ emptyMessage }}</p>
</template>
