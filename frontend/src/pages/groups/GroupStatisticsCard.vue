<script setup lang="ts">
import { useQuery } from '@tanstack/vue-query'
import type { BulletLegendItemInterface } from '@unovis/ts/components/bullet-legend/types'
import type { ChordRibbon } from '@unovis/ts/components/chord-diagram/types'
import type { NestedDonutSegment } from '@unovis/ts/components/nested-donut/types'
import VisChordDiagram, { VisChordDiagramSelectors } from '@unovis/vue/components/chord-diagram'
import VisNestedDonut, { VisNestedDonutSelectors } from '@unovis/vue/components/nested-donut'
import VisTooltip from '@unovis/vue/components/tooltip'
import VisBulletLegend from '@unovis/vue/html-components/bullet-legend'
import { computed, reactive } from 'vue'

import {
  defaultHiddenGroupIds,
  type GroupChartItem,
  groupChartItems,
  groupChord,
  type GroupChordLink,
  type GroupChordNode,
  groupPairs,
} from '@/features/groups/group-chart'
import type { ArtworkGroup } from '@/features/groups/groups-api'
import { statisticsQueryKeys } from '@/features/library/library-query-cache'
import { listGroupCombinations } from '@/features/statistics/statistics-api'
import { Card } from '@ui/card'
import { SingleChartContainer } from '@ui/chart'

interface GroupLegendItem extends GroupChartItem {
  inactive: boolean
  className: string
}

type GroupPieSegment = NestedDonutSegment<GroupChartItem>
type GroupChordRibbon = ChordRibbon<GroupChordNode, GroupChordLink>

const props = defineProps<{ groups: ArtworkGroup[] }>()
const combinations = useQuery({
  queryKey: statisticsQueryKeys.groupCombinations(),
  queryFn: listGroupCombinations,
})

const chartItems = computed(() => groupChartItems(props.groups))
const hiddenIds = reactive(defaultHiddenGroupIds(chartItems.value))
const legendItems = computed<GroupLegendItem[]>(() =>
  chartItems.value.map((item) => {
    const inactive = hiddenIds.has(item.id)
    return {
      ...item,
      inactive,
      className: inactive
        ? '[--vis-legend-label-color:var(--muted-foreground)]'
        : '[--vis-legend-label-color:var(--foreground)]',
    }
  }),
)
const visibleItems = computed(() => legendItems.value.filter((item) => !item.inactive))
const pairs = computed(() => groupPairs(chartItems.value, combinations.data.value ?? []))
const chordData = computed(() => groupChord(visibleItems.value, pairs.value))

function toggleLegendItem(_item: BulletLegendItemInterface, index: number) {
  const item = legendItems.value[index]
  if (!item) return
  if (item.inactive) hiddenIds.delete(item.id)
  else hiddenIds.add(item.id)
}
</script>

<template>
  <Card v-if="chartItems.length" class="@container space-y-5 p-4 md:p-6">
    <div v-if="visibleItems.length" class="grid gap-6 text-xs @2xl:grid-cols-2">
      <SingleChartContainer
        class="only:col-spans-2 [&:has([data-segment]:hover)_[data-segment]:not(:hover)_[data-arc]]:opacity-25!"
        :data="visibleItems"
        :margin="{ top: 40, right: 40, bottom: 40, left: 40 }"
      >
        <!-- 实心饼图的内圈弧长为零，按内圈判断溢出会隐藏所有径向标签。 -->
        <VisNestedDonut
          :layers="[(item: GroupChartItem) => item.name]"
          :layer-settings="{ width: '100%' }"
          :hide-overflowing-segment-labels="false"
          :value="(item: GroupChartItem) => item.value"
          :segment-color="({ data }: GroupPieSegment) => data.values[0]?.color"
          :attributes="{
            [VisNestedDonutSelectors.segment]: { 'data-segment': '' },
            [VisNestedDonutSelectors.segmentArc]: { 'data-arc': '' },
          }"
        />
        <VisTooltip
          :triggers="{
            [VisNestedDonutSelectors.segment]: ({ data }: GroupPieSegment) =>
              data.values[0]?.ratio.toLocaleString(undefined, {
                style: 'percent',
                maximumFractionDigits: 1,
              }),
          }"
        />
      </SingleChartContainer>
      <SingleChartContainer
        v-if="chordData.nodes.length"
        :data="chordData"
        :margin="{ top: 40, right: 40, bottom: 40, left: 40 }"
      >
        <VisChordDiagram
          node-label-alignment="perpendicular"
          :node-width="12"
          :link-color="(link: GroupChordRibbon['data']) => link.source.color"
          :pad-angle="Math.min(0.02, Math.PI / chordData.nodes.length)"
        />
        <VisTooltip
          :triggers="{
            [VisChordDiagramSelectors.link]: ({ data }: GroupChordRibbon) =>
              data.value.toLocaleString(),
          }"
        />
      </SingleChartContainer>
    </div>
    <VisBulletLegend
      class="text-center"
      :items="legendItems"
      :on-legend-item-click="toggleLegendItem"
    />
  </Card>
</template>
