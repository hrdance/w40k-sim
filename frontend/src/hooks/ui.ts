// Small React hooks for layout and input handling, shared by components.

import { useCallback, useEffect, useRef, useState, useSyncExternalStore } from 'react'
import type { TouchEvent } from 'react'

/** The screen width below which the app switches to its phone layout.
 *  Keep in step with the media query in index.css. */
export const PHONE_QUERY = '(max-width: 820px)'

/** Whether a CSS media query currently matches, updating when it changes. */
export function useMediaQuery(query: string): boolean {
  const subscribe = useCallback(
    (onChange: () => void) => {
      const list = window.matchMedia(query)
      list.addEventListener('change', onChange)
      return () => list.removeEventListener('change', onChange)
    },
    [query],
  )
  return useSyncExternalStore(subscribe, () => window.matchMedia(query).matches)
}

/** `value`, but only once it has stopped changing for `ms` milliseconds.
 *  Pass a primitive (such as a JSON string): a new object on every render
 *  would restart the timer each time. */
export function useDebounced<T extends string | number | null>(value: T, ms: number): T {
  const [settled, setSettled] = useState(value)
  useEffect(() => {
    const timer = setTimeout(() => setSettled(value), ms)
    return () => clearTimeout(timer)
  }, [value, ms])
  return settled
}

/** Touch handlers that call `action` on a vertical swipe of at least 30px
 *  in the given direction. */
export function useSwipe(direction: 'up' | 'down', action: () => void) {
  const startY = useRef<number | null>(null)
  return {
    onTouchStart: (e: TouchEvent) => {
      startY.current = e.touches[0].clientY
    },
    onTouchEnd: (e: TouchEvent) => {
      if (startY.current === null) return
      const dy = e.changedTouches[0].clientY - startY.current
      startY.current = null
      if (direction === 'up' ? dy < -30 : dy > 30) action()
    },
  }
}

/** Call `onEscape` when Escape is pressed, while `active` is true. */
export function useEscape(active: boolean, onEscape: () => void) {
  useEffect(() => {
    if (!active) return
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onEscape()
    }
    window.addEventListener('keydown', onKey)
    return () => window.removeEventListener('keydown', onKey)
  }, [active, onEscape])
}
