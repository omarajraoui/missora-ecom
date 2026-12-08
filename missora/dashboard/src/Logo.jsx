// The name is live text rather than wordmark-*.svg: an SVG loaded through <img> cannot use the
// page's web fonts, and live text follows the light and dark themes on its own.
export function Logo({ size = 28 }) {
  return (
    <span className="logo">
      <img src="/brand/mark.svg" width={size} height={size} alt="" />
      <span className="logo-name" style={{ fontSize: Math.round(size * 0.72) }}>Missora</span>
    </span>
  )
}
