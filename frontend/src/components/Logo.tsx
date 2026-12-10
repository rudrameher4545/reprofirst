export function ReproFirstLogo({ size = 38 }: { size?: number }) {
  return (
    <svg
      width={size}
      height={size}
      viewBox="0 0 40 40"
      fill="none"
      xmlns="http://www.w3.org/2000/svg"
      className="shrink-0"
      aria-label="ReproFirst Logo"
    >
      <defs>
        <linearGradient id="rf-bg" x1="4" y1="2" x2="36" y2="38" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#1b1c24" />
          <stop offset="100%" stopColor="#0d0e13" />
        </linearGradient>
        <linearGradient id="rf-border" x1="2" y1="2" x2="38" y2="38" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#f43f5e" stopOpacity="0.6" />
          <stop offset="50%" stopColor="#3f3f46" stopOpacity="0.5" />
          <stop offset="100%" stopColor="#10b981" stopOpacity="0.7" />
        </linearGradient>
        <linearGradient id="rf-bridge" x1="12" y1="26" x2="29" y2="14" gradientUnits="userSpaceOnUse">
          <stop offset="0%" stopColor="#f43f5e" />
          <stop offset="50%" stopColor="#a1a1aa" />
          <stop offset="100%" stopColor="#34d399" />
        </linearGradient>
      </defs>

      {/* Outer precision squircle */}
      <rect
        x="1.5"
        y="1.5"
        width="37"
        height="37"
        rx="10.5"
        fill="url(#rf-bg)"
        stroke="url(#rf-border)"
        strokeWidth="1.5"
      />

      {/* Subtle inner grid crosshair */}
      <path
        d="M20 7.5V32.5M7.5 20H32.5"
        stroke="#ffffff"
        strokeOpacity="0.05"
        strokeWidth="1"
      />

      {/* Transition arc from RED node to GREEN verification check */}
      <path
        d="M12.5 25.5C15.5 25.5 16.5 18 20.5 16"
        stroke="url(#rf-bridge)"
        strokeWidth="2"
        strokeLinecap="round"
        strokeDasharray="2.5 2.5"
      />

      {/* RED failing test emblem (bottom-left crisp X in crimson ring) */}
      <circle
        cx="11.5"
        cy="26"
        r="5"
        fill="#f43f5e"
        fillOpacity="0.16"
        stroke="#fb7185"
        strokeWidth="1.5"
      />
      <path
        d="M9.6 24.1L13.4 27.9M13.4 24.1L9.6 27.9"
        stroke="#fda4af"
        strokeWidth="1.6"
        strokeLinecap="round"
      />

      {/* GREEN passing proof emblem (top-right crisp checkmark in emerald ring) */}
      <circle
        cx="26.5"
        cy="14.5"
        r="7"
        fill="#10b981"
        fillOpacity="0.18"
        stroke="#34d399"
        strokeWidth="1.6"
      />
      <path
        d="M23.3 14.7L25.5 16.9L29.9 12.1"
        stroke="#6ee7b7"
        strokeWidth="2"
        strokeLinecap="round"
        strokeLinejoin="round"
      />
    </svg>
  );
}
