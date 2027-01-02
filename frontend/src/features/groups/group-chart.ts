import { schemeTableau10 } from 'd3-scale-chromatic'

import type { GroupCombination } from '../statistics/statistics-api'
import type { ArtworkGroup } from './groups-api'

export interface GroupChartItem {
  id: number
  name: string
  value: number
  /** 以全部分组的收录数之和为分母，包含已隐藏的分组。 */
  ratio: number
  color: string
}

interface GroupPair {
  source: number
  target: number
  value: number
}

export interface GroupChordNode {
  id: string
  label: string
  color: string
}

export interface GroupChordLink {
  source: string
  target: string
  value: number
}

export interface GroupChordData {
  nodes: GroupChordNode[]
  links: GroupChordLink[]
}

/**
 * 生成饼图、弦图和图例共用的分组数据。
 *
 * @param groups 图例筛选前的全部分组。
 * @returns 按收录数降序排列的非空分组，收录数相同时保留输入顺序。
 */
export function groupChartItems(groups: ArtworkGroup[]): GroupChartItem[] {
  // 按各组实际收录数统计，共享作品在所属的每个分组中各计一次。
  const total = groups.reduce((sum, group) => sum + group.artworkCount, 0)
  const sortedGroups = groups
    .filter(({ artworkCount }) => artworkCount > 0)
    .sort((a, b) => b.artworkCount - a.artworkCount)

  return sortedGroups.map(({ groupId, name, artworkCount }, index) => {
    // 饼图首尾相接，最后一个扇区轮到首色时改用第二种颜色。
    const colorIndex = index % schemeTableau10.length
    const wrapsToFirst = index > 0 && index === sortedGroups.length - 1 && colorIndex === 0
    return {
      id: groupId,
      name,
      value: artworkCount,
      ratio: artworkCount / total,
      color: schemeTableau10[wrapsToFirst ? 1 : colorIndex] ?? 'var(--chart-1)',
    }
  })
}

/**
 * 从收录数最少的分组开始，依次隐藏占比低于 5% 的分组。
 * 每次隐藏前检查已隐藏分组的总占比，达到 10% 即停止，因此最终占比可能超过 10%。
 *
 * @param items 图例筛选前的全部分组统计项。
 * @returns 图表初始化时默认隐藏的分组 ID 集合。
 */
export function defaultHiddenGroupIds(items: GroupChartItem[]): Set<number> {
  const total = items.reduce((sum, item) => sum + item.value, 0)
  const ids = new Set<number>()
  let hidden = 0
  // 从最小的分组开始，每次隐藏前检查已隐藏的总占比。
  for (const { id, value, ratio } of [...items].sort((a, b) => a.value - b.value)) {
    if (ratio >= 0.05 || hidden / total >= 0.1) break
    ids.add(id)
    hidden += value
  }
  return ids
}

/**
 * 将每个组合中的分组两两配对，汇总每对分组共同收录的作品数。
 *
 * @param items 当前的全部分组统计项，包含图例中已隐藏的分组。
 * @param combinations 作品所属的完整分组集合及对应的作品数，含未知分组的组合会被整体忽略。
 * @returns 有共享作品的分组对及其共享作品数，每对仅出现一次。
 */
export function groupPairs(items: GroupChartItem[], combinations: GroupCombination[]): GroupPair[] {
  const ids = new Set(items.map(({ id }) => id))
  const pairs = new Map<string, GroupPair>()
  for (const { groupIds, artworkCount } of combinations) {
    // 列表与组合会分别刷新，统计时只使用同一批组合数据。
    if (groupIds.length < 2 || groupIds.some((id) => !ids.has(id))) continue

    // 每个组合为其中每对分组贡献一次作品数，跨组合的同一对分组共用一条弦。
    for (const source of groupIds) {
      for (const target of groupIds) {
        if (source >= target) continue
        const key = `${String(source)},${String(target)}`
        const pair = pairs.get(key)
        if (pair) pair.value += artworkCount
        else pairs.set(key, { source, target, value: artworkCount })
      }
    }
  }

  return [...pairs.values()]
}

/**
 * 根据图例的显隐状态生成弦图数据。
 *
 * @param visibleItems 当前可见的分组统计项。
 * @param pairs 由 {@link groupPairs} 汇总的全部分组对。
 * @returns 仅包含两端均可见的连接及其节点，连接权重为共享作品数。
 */
export function groupChord(visibleItems: GroupChartItem[], pairs: GroupPair[]): GroupChordData {
  // 按图例筛选已汇总的分组对，隐藏某一组不影响同一组合中其他组之间的共享数。
  const visible = new Set(visibleItems.map(({ id }) => id))
  const shared = new Set<number>()
  const links: GroupChordLink[] = []
  for (const { source, target, value } of pairs) {
    if (!visible.has(source) || !visible.has(target)) continue
    shared.add(source)
    shared.add(target)
    // Unovis 将数值端点视作数组下标，字符串端点才按分组 ID 匹配。
    links.push({ source: String(source), target: String(target), value })
  }

  const nodes: GroupChordNode[] = visibleItems
    .filter(({ id }) => shared.has(id))
    .map(({ id, name, color }) => ({ id: String(id), label: name, color }))
  return { nodes, links }
}
