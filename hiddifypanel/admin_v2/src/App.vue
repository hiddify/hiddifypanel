<template>
  <RouterView />
  <!-- The iPhone app's "file is ready" prompt, for every download (shared/utils/save-file.ts) -->
  <FileReadyHost />
</template>

<script setup lang="ts">
import FileReadyHost from '@/shared/components/FileReadyHost.vue'
</script>
