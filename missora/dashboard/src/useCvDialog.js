import { useEffect } from 'react'

export default function useCvDialog(ref, open, onClose) {
  useEffect(() => {
    if (!open) return
    const element = ref.current
    const previous = document.activeElement
    const overflow = document.body.style.overflow
    const backdrop = element.closest('.cv-modal-backdrop, .cv-sheet-backdrop')
    const siblings = [...document.body.children].filter(node => node !== backdrop && !node.inert)
    siblings.forEach(node => { node.inert = true })
    document.body.style.overflow = 'hidden'
    const focusable = () => [...element.querySelectorAll('button, input, textarea, select, summary, a[href], [tabindex="0"]')].filter(node => !node.disabled && node.getClientRects().length)
    ;(element.querySelector('[autofocus], textarea') || focusable()[0] || element).focus({ preventScroll: true })
    const keydown = event => {
      if (backdrop?.inert) return
      if (event.key === 'Escape') { event.preventDefault(); event.stopPropagation(); onClose(); return }
      if (event.key !== 'Tab') return
      const items = focusable()
      const first = items[0]
      const last = items.at(-1)
      if (!first) { event.preventDefault(); return }
      if (event.shiftKey && (document.activeElement === first || !element.contains(document.activeElement))) { event.preventDefault(); last.focus() }
      else if (!event.shiftKey && (document.activeElement === last || !element.contains(document.activeElement))) { event.preventDefault(); first.focus() }
    }
    document.addEventListener('keydown', keydown, true)
    return () => {
      document.body.style.overflow = overflow
      siblings.forEach(node => { node.inert = false })
      document.removeEventListener('keydown', keydown, true)
      if (previous?.isConnected) previous.focus({ preventScroll: true })
    }
  }, [ref, open, onClose])
}
