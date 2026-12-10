import { describe, expect, it } from 'vitest'
import { ErrorCode } from '../api/generated'
import { resources } from '.'

type Tree = { [key: string]: string | Tree }

/** "a.b_one" -> "a.b": plural forms differ between languages (Russian has more). */
const PLURAL_SUFFIX = /_(zero|one|two|few|many|other)$/

function leaves(tree: Tree, prefix = ''): Map<string, string> {
  const result = new Map<string, string>()
  for (const [key, value] of Object.entries(tree)) {
    const path = prefix ? `${prefix}.${key}` : key
    if (typeof value === 'string') {
      result.set(path, value)
    } else {
      for (const [leaf, text] of leaves(value, path)) {
        result.set(leaf, text)
      }
    }
  }
  return result
}

const languages = Object.entries(resources).map(
  ([language, { translation }]) =>
    [language, leaves(translation as Tree)] as const,
)

function baseKeys(keys: Map<string, string>): string[] {
  return [
    ...new Set([...keys.keys()].map((k) => k.replace(PLURAL_SUFFIX, ''))),
  ].sort()
}

describe('translation files', () => {
  it('have the same keys in every language', () => {
    const [[, reference], ...others] = languages
    for (const [language, keys] of others) {
      expect(baseKeys(keys), language).toEqual(baseKeys(reference))
    }
  })

  it('have no empty texts', () => {
    for (const [language, keys] of languages) {
      for (const [key, text] of keys) {
        expect(text.trim(), `${language}: ${key}`).not.toBe('')
      }
    }
  })

  it('translate every error code the API can return', () => {
    for (const [language, keys] of languages) {
      for (const code of Object.values(ErrorCode)) {
        expect(keys.has(`errors.${code}`), `${language}: errors.${code}`).toBe(
          true,
        )
      }
    }
  })
})
