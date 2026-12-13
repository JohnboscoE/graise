import { motion, useReducedMotion } from "framer-motion";

/**
 * The fine wave pattern printed on passports, after the owner's BackgroundPaths reference.
 * The pattern itself is still and always complete; a few strokes of ink travel along it.
 */
const LINES = Array.from({ length: 24 }, (_, i) => i);

function wave(i: number, side: 1 | -1): string {
  const y = side === 1 ? 40 + i * 13 : 370 - i * 13;
  const swing = side * (170 - i * 5);
  return `M-40 ${y} C 180 ${y - swing}, 330 ${y + swing}, 520 ${y} S 860 ${y - swing}, 1060 ${y} S 1400 ${y + swing}, 1520 ${y - swing / 3}`;
}

export function Guilloche() {
  const still = useReducedMotion();
  return (
    <svg
      aria-hidden
      className="pointer-events-none absolute inset-0 h-full w-full"
      viewBox="0 0 1440 400"
      preserveAspectRatio="xMidYMid slice"
      fill="none"
    >
      {([1, -1] as const).map((side) => (
        <g key={side} className={side === 1 ? "stroke-steel" : "stroke-rose"}>
          {LINES.map((i) => (
            <path key={i} d={wave(i, side)} strokeWidth={0.7} opacity={0.34} />
          ))}
          {!still &&
            LINES.filter((i) => i % 4 === 1).map((i) => (
              <motion.path
                key={i}
                d={wave(i, side)}
                strokeWidth={1.5}
                strokeLinecap="round"
                initial={{ pathLength: 0.22, pathOffset: -0.25 }}
                animate={{ pathOffset: 1.05 }}
                transition={{ duration: 15 + (i % 5) * 3, delay: i * 0.35, repeat: Infinity, ease: "linear" }}
              />
            ))}
        </g>
      ))}
    </svg>
  );
}
