<template>
  <!-- an iOS "inset grouped" section: a small title, a card of rows with hairlines between them, a note under it -->
  <section class="pxs">
    <header v-if="title" class="pxs__head">
      <span v-if="icon" class="pxs__icon" :style="{ '--pxs-tint': tint }"><PxGlyph :name="icon" :size="14" /></span>
      <h3 class="pxs__title">{{ title }}</h3>
      <slot name="head-end" />
    </header>
    <div class="pxs__card">
      <slot />
    </div>
    <p v-if="footer" class="pxs__footer">{{ footer }}</p>
  </section>
</template>

<script setup lang="ts">
import PxGlyph from './PxGlyph.vue'

withDefaults(defineProps<{ title?: string; icon?: string; tint?: string; footer?: string }>(), {
  title: '',
  icon: '',
  tint: 'var(--p-primary-color)',
  footer: '',
})
</script>

<style scoped>
.pxs {
  display: flex;
  flex-direction: column;
  gap: 0.45rem;
  animation: pxs-in 0.35s cubic-bezier(0.2, 0.8, 0.2, 1) both;
}
.pxs__head {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  padding-inline: 0.35rem;
}
.pxs__icon {
  flex: none;
  display: grid;
  place-items: center;
  width: 1.45rem;
  height: 1.45rem;
  border-radius: 7px;
  color: #fff;
  background: linear-gradient(160deg, color-mix(in srgb, var(--pxs-tint) 75%, #fff), var(--pxs-tint) 75%);
  box-shadow: 0 2px 6px -2px color-mix(in srgb, var(--pxs-tint) 65%, transparent);
}
.pxs__title {
  flex: 1;
  margin: 0;
  font-size: 0.76rem;
  font-weight: 650;
  letter-spacing: 0.04em;
  text-transform: uppercase;
  color: var(--p-text-muted-color);
}
.pxs__card {
  /* the rows read the card's width (label beside the field on a wide card) */
  container-type: inline-size;
  border-radius: 16px;
  background: var(--p-content-background);
  border: 1px solid color-mix(in srgb, var(--p-content-border-color) 70%, transparent);
  box-shadow: 0 1px 2px rgb(0 0 0 / 4%);
  overflow: clip;
}
/* no hairline under the card's last row (rows may sit in a wrapper of their own) */
.pxs__card > :deep(.pxf:last-child),
.pxs__card > :deep(:last-child > .pxf:last-child) {
  border-bottom: 0;
}
.pxs__footer {
  margin: 0;
  padding-inline: 0.5rem;
  font-size: 0.76rem;
  line-height: 1.4;
  color: var(--p-text-muted-color);
}
@keyframes pxs-in {
  from {
    opacity: 0;
    transform: translateY(6px);
  }
}
@media (prefers-reduced-motion: reduce) {
  .pxs {
    animation: none;
  }
}
</style>
