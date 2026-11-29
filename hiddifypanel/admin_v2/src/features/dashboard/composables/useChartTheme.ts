import { computed } from 'vue'
import { useLayout } from '@/core/layout/sakai/composables/layout'

/** Series palette shared by every dashboard chart. */
export const SERIES = {
  usage: '#6366f1',
  usageAvg: '#f59e0b',
  users: '#8b5cf6',
  online: '#10b981',
  upload: '#f97316',
  download: '#06b6d4',
  cpu: '#6366f1',
  memory: '#ec4899',
  disk: '#0ea5e9',
  neutral: '#94a3b8',
} as const

/** Distinct colors for stacked per-node usage. */
export const NODE_COLORS = [
  '#6366f1',
  '#06b6d4',
  '#f59e0b',
  '#10b981',
  '#ec4899',
  '#8b5cf6',
  '#f97316',
  '#14b8a6',
  '#ef4444',
  '#84cc16',
] as const

function hslToHex(h: number, s: number, l: number): string {
  const a = s * Math.min(l, 1 - l)
  const channel = (n: number) => {
    const k = (n + h / 30) % 12
    const c = l - a * Math.max(-1, Math.min(k - 3, 9 - k, 1))
    return Math.round(c * 255)
      .toString(16)
      .padStart(2, '0')
  }
  return `#${channel(0)}${channel(8)}${channel(4)}`
}

/**
 * Stable color for a node's identity, keyed by its id (not array position) so
 * the same node gets the same color on every chart across the dashboard.
 * Ids past the curated palette get their own golden-angle hue instead of
 * wrapping around, so two nodes never share a color.
 */
export function nodeColor(id: number): string {
  const index = Math.abs(id)
  if (index < NODE_COLORS.length) return NODE_COLORS[index]!
  const hue = (index * 137.508) % 360
  return hslToHex(hue, 0.65, index % 2 ? 0.5 : 0.42)
}

interface TipChart {
  canvas: HTMLCanvasElement | null
  width: number
  height: number
  tooltip?: { setActiveElements: (active: [], at: { x: number; y: number }) => void }
  update: (mode?: string) => void
  /** Chart.js's last pointer event, replayed on every update */
  _lastEvent?: unknown
}

interface ExternalTooltipContext {
  chart: TipChart
  tooltip: {
    opacity: number
    caretX: number
    caretY: number
    title?: string[]
    body?: { lines: string[] }[]
    footer?: string[]
    labelColors?: { backgroundColor: string; borderColor: string }[]
  }
}

/**
 * Tooltip as real page text, drawn as a small card (_chart-tip.scss): the hovered point's label on top, then one row per
 * series (its colour, its name at the start, its value at the end) and the totals under a line. Canvas text mixes
 * Persian and Latin (server names, units) in the wrong order; the browser's own layout of a right-to-left element gets
 * it right, so it is used in every language.
 */
/** The chart whose card is open. A tapped chart keeps its card up (MetricChart ignores the "pointer left" a lifted
 *  finger sends); a finger put on another chart to scroll then opened a second one. One card at a time, and a scroll
 *  closes it. */
let openTipChart: TipChart | null = null
/** The open card itself: a live chart is made again when its data changes (the old one destroyed, its canvas gone), and
 * its card, found from the canvas, then stayed open: a scroll left it where it was, under the top bar */
let openTipEl: HTMLDivElement | null = null
let scrollWatched = false

function closeTip(chart: TipChart) {
  const tip = chart.canvas?.parentElement?.querySelector<HTMLDivElement>(':scope > .chart-tip')
  if (tip) tip.style.opacity = '0'
  if (openTipChart === chart) {
    openTipChart = null
    if (openTipEl) openTipEl.style.opacity = '0'
    openTipEl = null
  }
  if (!chart.canvas) return // destroyed
  // Chart.js replays the last pointer event on each update: a live chart (Node Health, every few seconds) opened the
  // closed card again where it was, after the page had scrolled it under the top bar
  chart._lastEvent = null
  chart.tooltip?.setActiveElements([], { x: 0, y: 0 })
  chart.update('none')
}

function watchScroll() {
  if (scrollWatched) return
  scrollWatched = true
  // Capture: the page may scroll inside a layout element, not the window
  document.addEventListener('scroll', () => openTipChart && closeTip(openTipChart), { capture: true, passive: true })
  // A tap anywhere but on the chart closes its card too (the menu button takes no focus and does not scroll)
  document.addEventListener(
    'pointerdown',
    (event) => {
      const holder = openTipChart?.canvas?.parentElement
      if (openTipChart && !holder?.contains(event.target as Node)) closeTip(openTipChart)
    },
    { capture: true, passive: true },
  )
}

function domTooltip(above = false) {
  return ({ chart, tooltip }: ExternalTooltipContext) => {
    const holder = chart.canvas?.parentElement
    if (!holder) return
    let el = holder.querySelector<HTMLDivElement>(':scope > .chart-tip')
    if (!el) {
      el = document.createElement('div')
      el.className = 'chart-tip'
      holder.appendChild(el)
    }
    if (tooltip.opacity === 0) {
      el.style.opacity = '0'
      if (openTipChart === chart) openTipChart = null
      if (openTipEl === el) openTipEl = null
      return
    }
    if (openTipChart && openTipChart !== chart) closeTip(openTipChart)
    if (openTipEl && openTipEl !== el) openTipEl.style.opacity = '0'
    openTipChart = chart
    openTipEl = el
    watchScroll()
    el.dir = document.documentElement.dir === 'rtl' ? 'rtl' : 'ltr'
    el.replaceChildren()
    const part = (tag: string, cls: string, text?: string) => {
      const node = document.createElement(tag)
      node.className = cls
      if (text !== undefined) node.textContent = text
      return node
    }
    /** "name: value" as two parts (the last ": " splits them); a line without one stays whole */
    const row = (line: string, cls: string, swatch?: string) => {
      const r = part('div', `chart-tip__row ${cls}`)
      const cut = line.lastIndexOf(': ')
      const name = r.appendChild(part('span', 'chart-tip__name'))
      if (swatch) {
        const dot = name.appendChild(part('span', 'chart-tip__dot'))
        dot.style.background = swatch
      }
      name.appendChild(part('bdi', '', cut > 0 ? line.slice(0, cut) : line))
      if (cut > 0) r.appendChild(part('bdi', 'chart-tip__value', line.slice(cut + 2)))
      el!.appendChild(r)
    }
    ;(tooltip.title ?? []).forEach((line) => el!.appendChild(part('div', 'chart-tip__title', line)))
    ;(tooltip.body ?? []).forEach((body, i) => body.lines.forEach((line) => row(line, '', tooltip.labelColors?.[i]?.backgroundColor ?? tooltip.labelColors?.[i]?.borderColor)))
    ;(tooltip.footer ?? []).forEach((line) => row(line, 'chart-tip__row--foot'))
    el.style.opacity = '1'
    const w = el.offsetWidth
    const h = el.offsetHeight
    const GAP = 14
    // Where the box can go: inside the chart (``above``: also over what is above it), and only on the part of the
    // page the person sees. The fixed top bar hides the top of a chart scrolled up under it: a box put above a point
    // there was under the bar, cut off and blurred by its glass.
    const box = chart.canvas.getBoundingClientRect()
    const barBottom = document.querySelector('.layout-topbar')?.getBoundingClientRect().bottom ?? 0
    const top = above ? barBottom - box.top : Math.max(0, barBottom - box.top)
    const bottom = Math.min(above ? Infinity : chart.height, window.innerHeight - box.top)
    let x = Math.max(0, Math.min(chart.width - w, tooltip.caretX - w / 2))
    let y = tooltip.caretY - h - GAP
    if (y < top) {
      // Below the point; a point itself under the bar (the top of a tall bar): just below the bar
      const below = Math.max(tooltip.caretY + GAP, top)
      if (below + h <= bottom) y = below
      else {
        // No room above or below the point (a tall box, a point halfway up): beside it, inside what is seen. Below
        // it, the box ran past the chart's bottom and the card cut its last rows off.
        y = Math.max(top, Math.min(bottom - h, tooltip.caretY - h / 2))
        const right = tooltip.caretX + GAP
        const left = tooltip.caretX - GAP - w
        const rtl = el.dir === 'rtl'
        if (rtl ? left >= 0 : right + w <= chart.width) x = rtl ? left : right
        else if (rtl ? right + w <= chart.width : left >= 0) x = rtl ? right : left
      }
    }
    el.style.left = `${x}px`
    el.style.top = `${y}px`
  }
}

export type ChartOptionsLike = Record<string, unknown>

interface TooltipItem {
  dataset: { label?: string }
  parsed: { x: number; y: number }
  label?: string
  dataIndex: number
  datasetIndex: number
  raw?: unknown
}

export interface BaseOptions {
  /** Formats axis ticks and tooltip values (bytes, percent, counts, …). */
  valueFormatter?: (value: number) => string
  legend?: boolean
  stacked?: boolean
  yMax?: number
  /** The page-text tooltip in every language, above the point even outside the chart (a canvas tooltip is cut off in a
   * short chart: a 48 px one showed the time and upload, not download) */
  pageTooltip?: boolean
  /** With ``yMax``, a fixed range below zero (a mirrored chart: -peak … +peak) */
  yMin?: number
  yTitle?: string
  hideXGrid?: boolean
  maxXTicks?: number
  /** Extra tooltip lines for the hovered index (online users, per-node rates, …). */
  tooltipExtra?: (index: number) => string[]
  /** Replaces a tooltip row's text (per dataset and hovered index); `formatted` is the default value text. */
  tooltipLabel?: (datasetIndex: number, dataIndex: number, formatted: string) => string | undefined
  stackTotalLabel?: string
  /** Lets the y-axis range below zero (e.g. upload above / download below a mirrored stacked area). */
  mirror?: boolean
  /** No grid lines (the style sheet's switch) */
  noGrid?: boolean
  /** The y axis follows the data's range instead of starting at zero (candles, baselines) */
  freeY?: boolean
  /** Names of a candle's four values in its tooltip */
  ohlcNames?: { open: string; high: string; low: string; close: string }
}

function cssVar(name: string, fallback: string): string {
  if (typeof window === 'undefined') return fallback
  const value = getComputedStyle(document.documentElement).getPropertyValue(name).trim()
  return value || fallback
}

/** Converts `#rrggbb` to `rgba()` so series can be used as translucent fills. */
export function alpha(color: string, opacity: number): string {
  const hex = color.replace('#', '')
  const int = Number.parseInt(hex.length === 3 ? hex.replace(/(.)/g, '$1$1') : hex, 16)
  const r = (int >> 16) & 255
  const g = (int >> 8) & 255
  const b = int & 255
  return `rgba(${r}, ${g}, ${b}, ${opacity})`
}

/**
 * Chart colors and option defaults that follow the active PrimeVue theme and
 * react to the dark mode toggle.
 */
export function useChartTheme() {
  const { isDarkTheme } = useLayout()

  const colors = computed(() => {
    const dark = isDarkTheme.value
    return {
      dark,
      text: cssVar('--p-text-color', dark ? '#e2e8f0' : '#334155'),
      muted: cssVar('--p-text-muted-color', dark ? '#94a3b8' : '#64748b'),
      grid: dark ? 'rgba(148, 163, 184, 0.16)' : 'rgba(100, 116, 139, 0.14)',
      surface: cssVar('--p-content-background', dark ? '#1f2937' : '#ffffff'),
      border: cssVar('--p-content-border-color', dark ? '#374151' : '#e2e8f0'),
    }
  })

  /** Vertical gradient fill for area charts, resolved lazily per render. */
  function areaFill(color: string) {
    return (context: { chart: { ctx: CanvasRenderingContext2D; chartArea?: { top: number; bottom: number } } }) => {
      const { ctx, chartArea } = context.chart
      if (!chartArea) return alpha(color, 0.15)
      const gradient = ctx.createLinearGradient(0, chartArea.top, 0, chartArea.bottom)
      gradient.addColorStop(0, alpha(color, 0.38))
      gradient.addColorStop(1, alpha(color, 0.02))
      return gradient
    }
  }

  function baseOptions(options: BaseOptions = {}): ChartOptionsLike {
    const { text, muted, grid, surface, border } = colors.value
    const format = options.valueFormatter ?? ((value: number) => String(value))
    const rtl = document.documentElement.dir === 'rtl'

    return {
      responsive: true,
      maintainAspectRatio: false,
      animation: { duration: 400 },
      interaction: { mode: 'index', intersect: false },
      plugins: {
        legend: {
          display: options.legend ?? true,
          position: 'top',
          align: 'end',
          rtl,
          labels: {
            // a candle's wick and a lollipop's stem have no entry of their own
            filter: (item: { datasetIndex: number }, data: { datasets: { noTip?: boolean }[] }) => !data.datasets[item.datasetIndex]?.noTip,
            color: muted,
            usePointStyle: true,
            pointStyle: 'circle',
            boxWidth: 8,
            boxHeight: 8,
            padding: 16,
            font: { size: 11, weight: '500' },
          },
        },
        tooltip: {
          // The page-text card (domTooltip), in every language
          enabled: false,
          external: domTooltip(!!options.pageTooltip),
          rtl,
          textDirection: rtl ? 'rtl' : 'ltr',
          backgroundColor: surface,
          titleColor: text,
          bodyColor: text,
          footerColor: muted,
          borderColor: border,
          borderWidth: 1,
          padding: 12,
          cornerRadius: 8,
          displayColors: true,
          usePointStyle: true,
          titleMarginBottom: 8,
          footerMarginTop: 8,
          // a candle's wick and a lollipop's stem repeat their body's value
          filter: (item: TooltipItem) => !(item.dataset as { noTip?: boolean }).noTip,
          callbacks: {
            title: (items: TooltipItem[]) => items[0]?.label ?? '',
            label: (item: TooltipItem) => {
              const candle = (item.dataset as { ohlc?: { o: number; h: number; l: number; c: number }[] }).ohlc?.[item.dataIndex]
              const names = options.ohlcNames
              if (candle && names)
                return [
                  `${names.open}: ${format(candle.o)}`,
                  `${names.high}: ${format(candle.h)}`,
                  `${names.low}: ${format(candle.l)}`,
                  `${names.close}: ${format(candle.c)}`,
                ]
              const formatted = format(item.parsed.y)
              const custom = options.tooltipLabel?.(item.datasetIndex, item.dataIndex, formatted)
              if (custom) return custom
              // Isolated parts keep a Latin name and a Persian value from scrambling each other in a right-to-left tooltip
              const iso = (text: string) => (rtl ? `\u2068${text}\u2069` : text)
              // The name is a right-to-left unit of its own: "test-srv2 ↑" keeps the arrow on the left, as after Persian text
              const name = (text: string) => (rtl ? `\u2067${text}\u2069` : text)
              return `${rtl ? '\u200F' : ''}${item.dataset.label ? `${name(String(item.dataset.label))}: ` : ''}${iso(formatted)}`
            },
            footer: (items: TooltipItem[]) => {
              if (!items.length) return []
              const lines: string[] = []
              if ((options.stacked ?? false) && items.length > 1 && options.stackTotalLabel) {
                const total = items.reduce((sum, item) => sum + (Number(item.parsed.y) || 0), 0)
                lines.push(`${options.stackTotalLabel ?? 'Total'}: ${format(total)}`)
              }
              lines.push(...(options.tooltipExtra?.(items[0]!.dataIndex) ?? []))
              return lines
            },
          },
        },
      },
      scales: {
        x: {
          stacked: options.stacked ?? false,
          grid: { display: !options.hideXGrid && !options.noGrid, color: grid, drawBorder: false },
          border: { display: false },
          ticks: {
            color: muted,
            font: { size: 11 },
            maxRotation: 0,
            autoSkip: true,
            // at least this much space between two labels: they are skipped rather than run into each other
            autoSkipPadding: 18,
            maxTicksLimit: options.maxXTicks ?? 8,
          },
        },
        y: {
          stacked: options.stacked ?? false,
          beginAtZero: !options.mirror && !options.freeY,
          max: options.yMax,
          min: options.yMin,
          grid: { display: !options.noGrid, color: grid, drawBorder: false },
          border: { display: false },
          title: options.yTitle ? { display: true, text: options.yTitle, color: muted } : undefined,
          ticks: {
            color: muted,
            font: { size: 11 },
            maxTicksLimit: 5,
            // Ticks that would read the same (0.5 and 1 both "1") show once
            callback: (value: number | string, index: number, ticks: { value: number }[]) => {
              const label = format(Number(value))
              const before = index > 0 ? format(Number(ticks[index - 1]?.value)) : undefined
              // Isolated left-to-right: in a right-to-left page the canvas would turn "5.00 Mb/s" into "Mb/s 5.00"
              return label === before ? '' : `\u2066${label}\u2069`
            },
          },
        },
      },
    }
  }

  return { colors, baseOptions, areaFill }
}
