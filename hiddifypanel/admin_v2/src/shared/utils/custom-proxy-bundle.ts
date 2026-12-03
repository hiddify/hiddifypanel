import type { CustomProxy, CustomProxyBundle } from '@/core/api/generated'
import { saveBlob } from '@/shared/utils/save-file'

export function downloadJson(data: unknown, filename: string) {
  void saveBlob(new Blob([JSON.stringify(data, null, 2)], { type: 'application/json' }), filename)
}

export function pickFile(accept = '.json,application/json'): Promise<File | null> {
  return new Promise((resolve) => {
    const input = document.createElement('input')
    input.type = 'file'
    input.accept = accept
    input.onchange = () => resolve(input.files?.[0] ?? null)
    input.click()
  })
}
