/**
 * How a log line is laid out when lines wrap (TerminalView), so console output written for a wide terminal stays readable
 * on a narrow screen:
 *
 * - `rule`: a line of only dashes, equals signs… (a separator): one line, cut at the edge, never wrapped onto two.
 * - Columns: a line set out in columns by runs of spaces (`hiddify-xray      active`). Lines one after another with the
 *   same column starts are one table. A table that fits as it is stays untouched; one that does not has its padding
 *   closed up by the same amount on every line (the columns stay under each other, at least 2 spaces apart); one that
 *   still does not fit is drawn as ordinary lines. So a line never runs past the edge.
 * - Otherwise a long line wraps with its continuation under its own text (its indentation kept, up to 40% of the width).
 *
 * Widths are in terminal cells: a CJK character or an emoji takes 2, a combining mark 0, a tab runs to the next multiple
 * of 8. The spaces stay in the text (copying or finding a line gives what the server wrote); a closed-up gap is the same
 * spaces in a narrower box.
 */
import type { AnsiSpan } from '@/shared/utils/ansi'

/** A column of a line: where its text is (characters), and where it starts and how wide it is (cells). */
interface Cell {
  from: number
  to: number
  start: number
  width: number
}
/** A line, shaped once (its text does not change): reused for every width. */
export interface ShapedLine {
  key: string
  spans: AnsiSpan[]
  /** Its width (cells) and its indentation (cells). */
  width: number
  indent: number
  rule: boolean
  /** Its columns (2 or more), or null. */
  cells: Cell[] | null
}
/** A piece of a laid-out line: text spans, then (between columns) the gap after them, drawn `gap` cells wide. */
export interface Piece {
  spans: AnsiSpan[]
  gap?: { text: string; width: number }
}
export interface LaidLine {
  shaped: ShapedLine
  kind: 'plain' | 'rule' | 'cols'
  /** The hanging indent of a plain line (cells). */
  indent: number
  pieces: Piece[] | null
}

const RULE = /^\s*([-=_*~#.·─━═])\1{7,}\s*$/u
const MIN_GAP = 2
const COLUMN_GAP = 3
const TAB = 8

/** A character's width in terminal cells. */
function cells(ch: string): number {
  const cp = ch.codePointAt(0)!
  if (/\p{M}/u.test(ch) || cp === 0x200d || (cp >= 0xfe00 && cp <= 0xfe0f)) return 0
  if (/\p{Extended_Pictographic}/u.test(ch)) return 2
  if (
    (cp >= 0x1100 && cp <= 0x115f) ||
    (cp >= 0x2e80 && cp <= 0xa4cf) ||
    (cp >= 0xac00 && cp <= 0xd7a3) ||
    (cp >= 0xf900 && cp <= 0xfaff) ||
    (cp >= 0xfe30 && cp <= 0xfe4f) ||
    (cp >= 0xff00 && cp <= 0xff60) ||
    (cp >= 0xffe0 && cp <= 0xffe6) ||
    (cp >= 0x20000 && cp <= 0x3fffd)
  )
    return 2
  return 1
}

/** The line's spans with tabs turned into spaces (to the next multiple of 8), as a terminal shows them. */
function expandTabs(spans: AnsiSpan[]): AnsiSpan[] {
  if (!spans.some((s) => s.text.includes('\t'))) return spans
  let col = 0
  return spans.map((s) => {
    let out = ''
    for (const ch of s.text) {
      if (ch === '\t') {
        const n = TAB - (col % TAB)
        out += ' '.repeat(n)
        col += n
      } else {
        out += ch
        col += cells(ch)
      }
    }
    return { ...s, text: out }
  })
}

export function shapeLine(raw: AnsiSpan[]): ShapedLine {
  const spans = expandTabs(raw)
  const text = spans.map((s) => s.text).join('')
  const key = raw.map((s) => `${s.cls}\u0000${s.text}`).join('\u0001')
  const chars = [...text]
  // the cell where each character starts (and the line's width)
  const at: number[] = []
  let col = 0
  for (const ch of chars) {
    at.push(col)
    col += cells(ch)
  }
  const width = col
  const indent = /^ */.exec(text)![0].length
  if (RULE.test(text)) return { key, spans, width, indent, rule: true, cells: null }
  // columns: runs of 3+ spaces after the first text (leading indentation belongs to the first column)
  const found: Cell[] = []
  let from = 0
  let i = indent
  while (i < chars.length) {
    if (chars[i] === ' ') {
      let j = i
      while (j < chars.length && chars[j] === ' ') j++
      if (j - i >= COLUMN_GAP && j < chars.length) {
        found.push({ from, to: i, start: at[from] ?? 0, width: at[i]! - (at[from] ?? 0) })
        from = j
      }
      i = j
    } else i++
  }
  if (!found.length) return { key, spans, width, indent, rule: false, cells: null }
  found.push({ from, to: chars.length, start: at[from]!, width: width - at[from]! })
  return { key, spans, width, indent, rule: false, cells: found }
}

/** The spans between two character offsets of the line. */
function slice(spans: AnsiSpan[], from: number, to: number): AnsiSpan[] {
  const out: AnsiSpan[] = []
  let pos = 0
  for (const s of spans) {
    const chars = [...s.text]
    const a = Math.max(from, pos)
    const b = Math.min(to, pos + chars.length)
    if (a < b) out.push({ ...s, text: chars.slice(a - pos, b - pos).join('') })
    pos += chars.length
    if (pos >= to) break
  }
  return out
}
const textOf = (spans: AnsiSpan[], from: number, to: number) => [...spans.map((s) => s.text).join('')].slice(from, to).join('')

/**
 * Lays out every line for a box `columns` cells wide. Tables are found among consecutive column lines with the same
 * column starts; each is kept, closed up, or drawn as plain lines, as a whole.
 */
export function layoutLines(lines: ShapedLine[], columns: number): LaidLine[] {
  const cap = Math.max(0, Math.floor(columns * 0.4))
  const plain = (shaped: ShapedLine): LaidLine => ({ shaped, kind: shaped.rule ? 'rule' : 'plain', indent: Math.min(shaped.indent, cap), pieces: null })
  const out: LaidLine[] = []
  let i = 0
  while (i < lines.length) {
    const first = lines[i]!
    if (!first.cells) {
      out.push(plain(first))
      i++
      continue
    }
    // the table: the following lines with the same column starts
    const starts = first.cells.map((c) => c.start).join(',')
    let j = i + 1
    while (j < lines.length && lines[j]!.cells && lines[j]!.cells!.map((c) => c.start).join(',') === starts) j++
    const group = lines.slice(i, j)
    const n = first.cells.length
    const widest = (k: number) => Math.max(...group.map((l) => l.cells![k]!.width))
    const end = (s: number[]) => Math.max(...group.map((l) => s[n - 1]! + l.cells![n - 1]!.width))
    const original = first.cells.map((c) => c.start)
    let use: number[] | null = null
    if (end(original) <= columns) {
      // fits as written: drawn as it is
      group.forEach((l) => out.push(plain(l)))
      i = j
      continue
    }
    // closed up as far as needed: each start moves left by the overflow, but no closer than 2 cells after the widest text
    // of the column before it
    const over = end(original) - columns
    const tight: number[] = [original[0]!]
    for (let k = 1; k < n; k++) tight.push(Math.max(original[k]! - over, tight[k - 1]! + widest(k - 1) + MIN_GAP))
    if (end(tight) <= columns) use = tight
    if (!use) {
      group.forEach((l) => out.push(plain(l)))
      i = j
      continue
    }
    for (const l of group) {
      const pieces: Piece[] = l.cells!.map((c, k) => {
        const piece: Piece = { spans: slice(l.spans, c.from, c.to) }
        const next = l.cells![k + 1]
        if (next) piece.gap = { text: textOf(l.spans, c.to, next.from), width: use![k + 1]! - (use![k]! + c.width) }
        return piece
      })
      out.push({ shaped: l, kind: 'cols', indent: 0, pieces })
    }
    i = j
  }
  return out
}
