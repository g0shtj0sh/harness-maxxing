// Pins the phone's session layer to the visual viewport, right above the on-screen keyboard.
// iOS pans the visual viewport to show a focused field (visualViewport.offsetTop > 0), and some iOS 26 builds
// already move fixed elements with that pan: adding offsetTop on top of it left an empty band between the composer
// and the keyboard, and the floating ✓ bar of iOS 26 landed on the text. While a field has the focus the pan is
// undone (the document never scrolls in this app, and the field already sits right above the keyboard); if it
// cannot be, the layer still follows offsetTop as before. Android (interactive-widget=resizes-content) and desktops
// do not pan: nothing changes there.
const typing = () => document.documentElement.hasAttribute('data-kbd')

export function pinToVisualViewport(el: HTMLElement): () => void {
  const vv = window.visualViewport
  if (!vv) return () => {}
  let frame = 0
  let resets = 0 // pans undone since the last focus: a guard against a tug of war with iOS
  const write = () => {
    frame = 0
    if (typing() && (vv.offsetTop > 0.5 || window.scrollY > 0.5) && resets < 6) {
      resets++
      window.scrollTo(0, 0)
    }
    el.style.height = `${vv.height}px`
    el.style.transform = vv.offsetTop > 0.5 ? `translateY(${vv.offsetTop}px)` : ''
  }
  // at most one write per frame (the keyboard fires many resize / scroll events while it moves)
  const apply = () => {
    if (!frame) frame = requestAnimationFrame(write)
  }
  const onFocus = () => {
    resets = 0
    apply()
  }
  write()
  vv.addEventListener('resize', apply)
  vv.addEventListener('scroll', apply)
  window.addEventListener('scroll', apply, { passive: true })
  document.addEventListener('focusin', onFocus)
  document.addEventListener('focusout', apply)
  return () => {
    cancelAnimationFrame(frame)
    vv.removeEventListener('resize', apply)
    vv.removeEventListener('scroll', apply)
    window.removeEventListener('scroll', apply)
    document.removeEventListener('focusin', onFocus)
    document.removeEventListener('focusout', apply)
  }
}
