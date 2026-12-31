<template>
  <div ref="wrapper" class="layout-wrapper" :class="containerClass">
    <AppTopbar />
    <AppSidebar />
    <div class="layout-main-container">
      <div class="layout-main">
        <RouterView v-slot="{ Component, route }">
          <KeepAlive :include="keptViews">
            <component :is="Component" :key="route.name as string" />
          </KeepAlive>
        </RouterView>
      </div>
      <AppFooter />
    </div>
    <div class="layout-mask animate-fadein" @click="hideMobileMenu" />
    <!-- Phones and tablets: a small tab at the middle of the screen's edge opens the menu, rides with it as it slides in,
         and closes it again; it can also be dragged, the menu following the finger (useMenuSwipe) -->
    <button
      ref="menuTab"
      type="button"
      class="menu-tab"
      :class="{ 'menu-tab--open': layoutState.mobileMenuActive, 'menu-tab--bar-below': barBelow }"
      :aria-label="layoutState.mobileMenuActive ? t('menu.close') : t('menu.open')"
      :aria-expanded="layoutState.mobileMenuActive"
      @click="onTabClick"
      @pointerdown="onTabPointerDown"
      @pointermove="onTabPointerMove"
      @pointerup="onTabPointerUp"
      @pointercancel="onTabPointerUp"
    >
      <i class="pi pi-chevron-right" />
    </button>
  </div>
  <!-- top centre, like an iOS banner (styles: _toast.scss) -->
  <AppToast position="top-center" />
  <ConfirmDialog />
  <PasskeySuggest />
  <DonationDialog />
  <LegacyActionDialog />
  <!-- Offers to install the panel as an app, once per visit, until "do not show again" -->
  <PwaInstallDialog v-model:visible="pwaVisible" />
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useI18n } from 'vue-i18n'
import ConfirmDialog from 'primevue/confirmdialog'
import PasskeySuggest from '@/features/admins/components/PasskeySuggest.vue'
import DonationDialog from '@/shared/components/DonationDialog.vue'
import LegacyActionDialog from '@/shared/components/LegacyActionDialog.vue'
import PwaInstallDialog from '@/shared/components/PwaInstallDialog.vue'
import AppToast from '@/shared/components/AppToast.vue'
import AppFooter from './AppFooter.vue'
import AppSidebar from './AppSidebar.vue'
const pwaVisible = ref(false)
import AppTopbar from './AppTopbar.vue'
import { useLayout } from './composables/layout'
import { useBackOpensMenu } from './composables/useBackOpensMenu'
import { useMenuSwipe } from './composables/useMenuSwipe'

const { layoutConfig, layoutState, hideMobileMenu, toggleMenu } = useLayout()
const { t } = useI18n()

const wrapper = ref<HTMLElement | null>(null)
const { dragging, settling, swiped, onTabPointerDown, onTabPointerMove, onTabPointerUp, tabClickToggles } = useMenuSwipe({
  wrapper,
  isOpen: () => layoutState.mobileMenuActive,
  setOpen: (open) => (layoutState.mobileMenuActive = open),
})
useBackOpensMenu({ setOpen: (open) => (layoutState.mobileMenuActive = open) })
function onTabClick() {
  if (tabClickToggles()) toggleMenu()
}

/*
 * Phones: the menu and its dark layer are part of the page (absolute, _responsive.scss), not fixed to the screen, so
 * they reach under Safari's glass bottom bar (iOS 26 draws fixed layers only down to it, and paints the bar solid in
 * the colour of a fixed layer at its edge). The menu is placed at the current scroll position (--menu-scroll-y on the
 * menu), kept while it is open or sliding out (a page that scrolls then, e.g. after picking another page, must not
 * move it), and the page behind does not scroll while it is open.
 */
const phoneLayout = window.matchMedia('(max-width: 991px)')
let scrollFrame = 0
let frozenUntil = 0
const menuShown = () => layoutState.mobileMenuActive || dragging.value || settling.value || performance.now() < frozenUntil
function placeMenu(force = false) {
  if (!phoneLayout.matches || (!force && menuShown())) return
  document.querySelector<HTMLElement>('.layout-sidebar')?.style.setProperty('--menu-scroll-y', `${Math.max(0, Math.round(window.scrollY))}px`)
}
function trackScroll() {
  if (scrollFrame) return
  scrollFrame = requestAnimationFrame(() => {
    scrollFrame = 0
    placeMenu()
  })
}
/*
 * The menu's tab: `50%` follows the browser's bars as they fold away while scrolling, so half the height is measured
 * instead. The root's clientHeight is the page's height with the bars shown: it changes when the screen does (turned,
 * split, a resized window), but not with the bars or, unlike innerHeight on iOS, with a zoomed page.
 */
const menuTab = ref<HTMLElement | null>(null)
function placeTab() {
  if (!phoneLayout.matches) return
  menuTab.value?.style.setProperty('--menu-tab-y', `${Math.round(document.documentElement.clientHeight / 2)}px`)
}
/*
 * Android: the address bar can be at the top or at the bottom, and the tab is placed from the other edge, which stays
 * put. A touch tells which: its place on the screen less its place in the page is what is above the page. Only with
 * the bars shown and the window filling the screen; otherwise the last answer stays.
 */
const barBelow = ref(false)
function findBar(event: TouchEvent) {
  const touch = event.touches[0]
  const { innerHeight, outerHeight, screen } = window
  const barsShown = Math.abs(innerHeight - document.documentElement.clientHeight) <= 1
  if (!touch || !phoneLayout.matches || !barsShown || Math.abs(outerHeight - screen.height) > 1) return
  const above = touch.screenY - touch.clientY
  barBelow.value = screen.height - innerHeight - above > above
}
let lockedOverflow: string | null = null
function lockPage(lock: boolean) {
  const root = document.documentElement
  if (lock && lockedOverflow === null && phoneLayout.matches) {
    lockedOverflow = root.style.overflow
    root.style.overflow = 'hidden'
  } else if (!lock && lockedOverflow !== null) {
    root.style.overflow = lockedOverflow
    lockedOverflow = null
  }
}
let thawTimer = 0
watch(
  () => layoutState.mobileMenuActive,
  (open) => {
    // opened (a tap, or a drag let go): placed at the page's scroll position of now
    if (open && !dragging.value && !settling.value) placeMenu(true)
    lockPage(open)
    window.clearTimeout(thawTimer)
    if (!open) {
      // sliding out takes 0.4 s: the menu stays where it is meanwhile, then follows the page again
      frozenUntil = performance.now() + 450
      thawTimer = window.setTimeout(() => placeMenu(), 460)
    }
  },
)
// a drag from the edge or the tab starts: the menu comes in at the page's scroll position of now
watch(dragging, (now) => {
  if (now && !layoutState.mobileMenuActive) placeMenu(true)
})
onMounted(() => {
  placeMenu()
  placeTab()
  window.addEventListener('scroll', trackScroll, { passive: true })
  window.addEventListener('resize', placeTab)
  phoneLayout.addEventListener('change', placeTab)
  window.addEventListener('touchstart', findBar, { passive: true })
})
onBeforeUnmount(() => {
  window.removeEventListener('scroll', trackScroll)
  window.removeEventListener('resize', placeTab)
  phoneLayout.removeEventListener('change', placeTab)
  window.removeEventListener('touchstart', findBar)
  cancelAnimationFrame(scrollFrame)
  window.clearTimeout(thawTimer)
  lockPage(false)
})
/** Keep list filters/search when navigating to editor and back. */
const keptViews = ['CustomProxyListView']

const containerClass = computed(() => ({
  'layout-overlay': layoutConfig.menuMode === 'overlay',
  'layout-static': layoutConfig.menuMode === 'static',
  'layout-overlay-active': layoutState.overlayMenuActive,
  'layout-mobile-active': layoutState.mobileMenuActive,
  'layout-static-inactive': layoutState.staticMenuInactive,
  'layout-menu-dragging': dragging.value,
  'layout-menu-settling': settling.value,
  'layout-menu-swiped': swiped.value,
}))
</script>

<style scoped>
/* The mobile menu's tab: only below the desktop layout (the sidebar slides in there); on the screen's start edge, at
   half height, and at the sidebar's edge while it is open, sliding with it */
.menu-tab {
  display: none;
}
@media (max-width: 991px) {
  .menu-tab {
    position: fixed;
    inset-inline-start: 0;
    z-index: 1000;
    display: grid;
    place-items: center;
    width: 1.4rem;
    height: 3.6rem;
    padding: 0;
    border: 1px solid var(--p-content-border-color);
    border-inline-start: 0;
    border-start-end-radius: 12px;
    border-end-end-radius: 12px;
    color: var(--p-primary-color);
    background: var(--p-content-background);
    box-shadow: 2px 0 10px -4px rgb(15 23 42 / 30%);
    cursor: pointer;
    -webkit-tap-highlight-color: transparent;
    transition:
      inset-inline-start 0.4s cubic-bezier(0.05, 0.74, 0.2, 0.99),
      background-color 0.2s ease,
      width 0.2s ease;
  }
  /* --menu-tab-y: half the page's height (placeTab), from the edge that stays put while the browser's bars fold.
     Android, bar at the top: from the bottom; the strip over the navigation keys folds too, and the inset grows by the
     same amount. Bar at the bottom (findBar): from the top. */
  .menu-tab {
    bottom: calc(var(--menu-tab-y, 50%) + env(safe-area-inset-bottom, 0px));
    margin-bottom: -1.8rem;
  }
  /* The installed app: no bars fold, and the page reaches under the navigation keys (viewport-fit=cover, index.html):
     the inset is always there and would lift the tab off the middle */
  @media (display-mode: standalone) {
    .menu-tab {
      bottom: var(--menu-tab-y, 50%);
    }
  }
  .menu-tab--bar-below {
    top: var(--menu-tab-y, 50%);
    bottom: auto;
    margin-top: -1.8rem;
    margin-bottom: 0;
  }
  /* iOS: from the top */
  @supports (-webkit-touch-callout: none) {
    .menu-tab {
      top: var(--menu-tab-y, 50%);
      bottom: auto;
      margin-top: -1.8rem;
      margin-bottom: 0;
    }
    /* Safari's address bar at the top: folding it moves the page up by 16px, and only there the bottom inset goes from 0
       to 34px (measured on iOS 27) */
    @media (display-mode: browser) and (orientation: portrait) {
      .menu-tab {
        top: calc(var(--menu-tab-y, 50%) + env(safe-area-inset-bottom, 0px) * 16 / 34);
      }
    }
  }
  html.theme-glass .menu-tab {
    background: var(--p-surface-0);
  }
  html.theme-glass.app-dark .menu-tab {
    background: var(--p-surface-900);
  }
  .menu-tab {
    touch-action: none; /* a drag on the tab moves the menu, not the page */
  }
  .menu-tab:active {
    width: 1.6rem;
  }
  /* Dragged: at the menu's edge wherever the finger has it, without the slide */
  .layout-menu-dragging .menu-tab {
    transition: none;
    /* the floating menu's edge: its 0.6rem gap + its width; dragged, the menu moves by its width + both gaps */
    inset-inline-start: max(0px, calc(var(--menu-drag, 0) * (min(20rem, 100vw - 3.5rem) + 1.2rem) - 0.6rem));
  }
  .layout-menu-dragging .menu-tab i {
    transform: rotate(calc(var(--menu-drag, 0) * 180deg));
  }
  html[dir='rtl'] .layout-menu-dragging .menu-tab i {
    transform: scaleX(-1) rotate(calc(var(--menu-drag, 0) * 180deg));
  }
  .menu-tab i {
    font-size: 0.75rem;
    transition: transform 0.4s cubic-bezier(0.05, 0.74, 0.2, 0.99);
  }
  /* The arrow points the way the menu will go: inwards (towards the page) when closed, back when open */
  html[dir='rtl'] .menu-tab i {
    transform: scaleX(-1);
  }
  .menu-tab--open {
    inset-inline-start: calc(0.6rem + min(20rem, 100vw - 3.5rem));
  }
  .menu-tab--open i {
    transform: rotate(180deg);
  }
  html[dir='rtl'] .menu-tab--open i {
    transform: scaleX(-1) rotate(180deg);
  }
}
</style>
