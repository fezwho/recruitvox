/** An S made of three transcript lines, with the evidence highlighted. */
export default function Logo() {
  return (
    <span className="logo">
      <svg viewBox="0 0 32 32" width="32" height="32" aria-hidden="true">
        <rect className="logo-tile" width="32" height="32" rx="8" />
        <rect x="12" y="7.5" width="13.5" height="4.5" rx="2.25" fill="#fff" />
        <rect x="6.5" y="13.75" width="19" height="4.5" rx="2.25" fill="#ffe14a" />
        <rect x="6.5" y="20" width="13.5" height="4.5" rx="2.25" fill="#fff" />
      </svg>
      The Scanner
    </span>
  )
}
