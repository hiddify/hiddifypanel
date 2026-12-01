<script setup lang="ts">
/**
 * The Changelog's living icon: a violet tile whose list writes itself, row after row (a dot pops in, its line is
 * drawn), holds, fades and starts again, while a small star twinkles in the corner, the tile's gradient drifts and a
 * soft sheen passes over it. Still (all rows written) when the system asks for less motion.
 */
withDefaults(defineProps<{ size?: string }>(), { size: '2rem' })
</script>

<template>
  <span class="clg" :style="{ width: size, height: size }" aria-hidden="true">
    <svg viewBox="0 0 24 24" class="clg__svg">
      <g v-for="(row, i) in [{ y: 7.5, x2: 18.5 }, { y: 12.5, x2: 17 }, { y: 17.5, x2: 14.5 }]" :key="i" class="clg__row" :style="{ '--d': `${i * 0.42}s` }">
        <circle class="clg__dot" cx="6.2" :cy="row.y" r="1.9" />
        <line class="clg__line" x1="10" :y1="row.y" :x2="row.x2" :y2="row.y" pathLength="10" />
      </g>
      <path class="clg__star" d="M19.4 1.6 L20.15 3.45 L22 4.2 L20.15 4.95 L19.4 6.8 L18.65 4.95 L16.8 4.2 L18.65 3.45 Z" />
    </svg>
  </span>
</template>

<style scoped>
.clg {
  position: relative;
  display: grid;
  place-items: center;
  flex: none;
  overflow: hidden;
  border-radius: 30%;
  color: #fff;
  background: linear-gradient(135deg, #c4b5fd, #8b5cf6 40%, #6d28d9 70%, #a78bfa);
  background-size: 220% 220%;
  box-shadow:
    0 5px 12px -5px rgb(124 58 237 / 0.75),
    inset 0 1px 0 rgb(255 255 255 / 0.35);
  animation: clg-drift 9s ease-in-out infinite;
}
/* a soft sheen that passes over the tile now and then */
.clg::after {
  content: '';
  position: absolute;
  inset: -40%;
  background: linear-gradient(115deg, transparent 40%, rgb(255 255 255 / 0.38) 50%, transparent 60%);
  transform: translateX(-70%);
  animation: clg-sheen 6s cubic-bezier(0.45, 0, 0.2, 1) infinite;
}
.clg__svg {
  position: relative;
  z-index: 1;
  width: 66%;
  height: 66%;
  overflow: visible;
}
.clg__dot {
  fill: currentColor;
  transform-box: fill-box;
  transform-origin: center;
  animation: clg-dot 6s cubic-bezier(0.34, 1.56, 0.64, 1) var(--d) infinite both;
}
.clg__line {
  stroke: currentColor;
  stroke-width: 2.1;
  stroke-linecap: round;
  stroke-dasharray: 10;
  opacity: 0.92;
  animation: clg-line 6s cubic-bezier(0.65, 0, 0.35, 1) var(--d) infinite both;
}
.clg__star {
  fill: #fef3c7;
  transform-box: fill-box;
  transform-origin: center;
  filter: drop-shadow(0 0 1.2px rgb(254 243 199 / 0.9));
  animation: clg-star 3s ease-in-out infinite;
}

@keyframes clg-drift {
  0%,
  100% {
    background-position: 0% 30%;
  }
  50% {
    background-position: 100% 70%;
  }
}
@keyframes clg-sheen {
  0%,
  55% {
    transform: translateX(-70%);
  }
  85%,
  100% {
    transform: translateX(70%);
  }
}
/* each row: the dot pops in, holds, fades with its line; then the row is empty again */
@keyframes clg-dot {
  0% {
    transform: scale(0);
    opacity: 0;
  }
  9% {
    transform: scale(1);
    opacity: 1;
  }
  74% {
    transform: scale(1);
    opacity: 1;
  }
  86%,
  100% {
    transform: scale(0.6);
    opacity: 0;
  }
}
/* its line is drawn from the dot outwards */
@keyframes clg-line {
  0%,
  4% {
    stroke-dashoffset: 10;
    opacity: 0.92;
  }
  20% {
    stroke-dashoffset: 0;
  }
  74% {
    stroke-dashoffset: 0;
    opacity: 0.92;
  }
  86%,
  100% {
    stroke-dashoffset: 0;
    opacity: 0;
  }
}
@keyframes clg-star {
  0%,
  100% {
    transform: scale(0.55) rotate(0deg);
    opacity: 0.55;
  }
  50% {
    transform: scale(1.1) rotate(90deg);
    opacity: 1;
  }
}

@media (prefers-reduced-motion: reduce) {
  .clg,
  .clg::after,
  .clg__dot,
  .clg__line,
  .clg__star {
    animation: none;
  }
  .clg::after {
    display: none;
  }
  .clg__line {
    stroke-dashoffset: 0;
  }
}
</style>
