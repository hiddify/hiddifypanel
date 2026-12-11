import { loadMonaco, type Monaco } from '@/shared/monaco/monaco'

const JINJA_JSON = 'jinja-json'
let languageReady = false

/**
 * Monaco cancels its own pending work (tokenizing, a worker request) when an editor goes away mid-start, e.g. a
 * template sheet closed right after opening, by rejecting with an Error named "Canceled". Nothing waits for those
 * promises: keep them out of the console as uncaught errors. Every other rejection is left alone.
 */
let cancelsQuiet = false
function quietMonacoCancels() {
  if (cancelsQuiet) return
  cancelsQuiet = true
  window.addEventListener('unhandledrejection', (event) => {
    const reason = event.reason as { name?: string; message?: string } | undefined
    if (reason?.name === 'Canceled' && reason.message === 'Canceled') event.preventDefault()
  })
}

/** Loads Monaco (once) and registers the panel's `jinja-json` language (once). */
export async function ensureMonaco(): Promise<typeof Monaco> {
  quietMonacoCancels()
  const monaco = await loadMonaco()
  if (languageReady) return monaco
  languageReady = true

  monaco.languages.register({ id: JINJA_JSON })
  monaco.languages.setMonarchTokensProvider(JINJA_JSON, {
    defaultToken: 'source',
    tokenizer: {
      root: [
        [/\{%\s*(for|endfor|if|endif|else|elif|set|include|macro|endmacro)\b[^%]*%\}/, 'keyword'],
        [/\{%[\s\S]*?%\}/, 'keyword'],
        [/\{\{[\s\S]*?\}\}/, 'variable'],
        [/"([^"\\]|\\.)*$/, 'string.invalid'],
        [/"/, 'string', '@string'],
        [/\d*\.\d+([eE][-+]?\d+)?/, 'number.float'],
        [/\d+/, 'number'],
        [/[{}[\],:]/, 'delimiter'],
        [/\s+/, 'white'],
        [/[^\s{}[\],:"]+/, 'identifier'],
      ],
      string: [
        [/[^\\"]+/, 'string'],
        [/\\./, 'string.escape'],
        [/"/, 'string', '@pop'],
      ],
    },
  })
  return monaco
}

export const JINJA_JSON_LANGUAGE = JINJA_JSON
