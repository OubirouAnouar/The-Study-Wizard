export default function Logo({ size = 40 }) {
  return (
    <svg viewBox="0 0 64 64" width={size} height={size} role="img" aria-label="Wizard hat" className="logo">
      <path d="M32 5 Q38 8 36 14 L47 46 H17 Z" fill="#7a5af0" />
      <path d="M36 14 L47 46 H32 Z" fill="#6446d8" />
      <polygon points="20.8,37 43.2,37 45,43 19,43" fill="#ffd166" />
      <ellipse cx="32" cy="46.5" rx="27" ry="6.5" fill="#5a3bc4" />
      <ellipse cx="32" cy="45.5" rx="27" ry="5.5" fill="#7a5af0" />
      <text x="31" y="30" fontSize="11" textAnchor="middle" fill="#ffd166">★</text>
    </svg>
  );
}
