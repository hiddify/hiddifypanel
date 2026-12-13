<script setup lang="ts">
/**
 * The panel's Toast (AppLayout, QuickSetupView): PrimeVue's Toast with the time ring on the close button of a toast that
 * closes by itself (toast-pt.ts, ToastCloseRing). Its props (position...) go to the Toast.
 */
import Toast from 'primevue/toast'
import ToastCloseRing from '@/shared/components/ToastCloseRing.vue'
import { toastPt } from '@/shared/utils/toast-pt'
</script>

<template>
  <Toast :pt="toastPt">
    <template #closeicon="{ class: cls }"><ToastCloseRing :class="cls" /></template>
  </Toast>
</template>
