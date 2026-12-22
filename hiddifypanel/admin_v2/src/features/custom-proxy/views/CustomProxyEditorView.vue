<template>
  <div v-if="!embedded" class="flex flex-col gap-3 mb-5">
    <div class="flex flex-wrap justify-between items-center gap-3">
      <div class="flex items-center gap-2 flex-wrap">
        <Button
          icon="pi pi-arrow-left"
          text
          :label="t('common.back')"
          @click="router.push({ name: 'custom-proxy-list' })"
        />
        <h2 class="text-2xl font-semibold m-0">{{ isNew ? t('proxy.new') : form.name }}</h2>
        <SysBadge v-if="isBuiltin" :customized="isCustomizedBuiltin" />
        <Tag v-if="isCommonProxy" :value="t('proxy.commonProxyBadge')" severity="info" />
      </div>
      <div class="flex flex-wrap gap-2">
        <Button
          v-if="isBuiltin"
          icon="pi pi-copy"
          :label="t('common.duplicate')"
          severity="secondary"
          @click="duplicateBuiltin"
        />
        <Button v-if="!structureLocked || form.server_override || form.client_override" icon="pi pi-upload" :label="t('proxy.import')" severity="secondary" @click="runImport" />
        <Button icon="pi pi-download" :label="t('proxy.export')" severity="secondary" @click="exportDialogVisible = true" />
        <Button icon="pi pi-check-circle" :label="t('common.validate')" severity="secondary" @click="runValidate" />
        <Button icon="pi pi-play" :label="t('proxy.generateExample')" severity="secondary" :disabled="!recordId" @click="exampleDialogVisible = true" />
        <Button icon="pi pi-save" :label="t('common.save')" :loading="saving" @click="save" />
      </div>
    </div>
  </div>

  <EditorLoadFailed v-if="loadFailed" @retry="load" />
  <!-- until the proxy is here (and, in the sheet, its opening glide ended): a light placeholder of the same layout -->
  <div v-else-if="!loaded || !editorReady" class="pxe-skel" aria-busy="true">
    <span class="pxe-skel__tabs" />
    <div class="pxe-skel__card">
      <span v-for="n in 6" :key="n" class="pxe-skel__row" />
    </div>
  </div>
  <template v-else>
  <div class="pxe">
    <!-- the proxy at a glance: its mode's tile, name, slug, chips and the big on / off switch -->
    <div class="pxe-hero" :style="{ '--pxe-accent': heroColor }">
      <span class="pxe-hero__tile"><PxGlyph :name="modeGlyph(form.mode)" :size="26" /></span>
      <div class="pxe-hero__text">
        <span class="pxe-hero__name">{{ form.name || t('proxy.new') }}</span>
        <code v-if="form.slug" class="pxe-hero__slug" dir="ltr">{{ form.slug }}</code>
        <span class="pxe-hero__chips">
          <span v-if="form.proto && !isNoInbound" class="pxe-chip" :style="{ '--pxe-chip': protoColor(form.proto) }">{{ protocolName(form.proto) }}</span>
          <span v-if="transportName(form.transport)" class="pxe-chip" :style="{ '--pxe-chip': categoryColor(form.transport) }">{{ transportName(form.transport) }}</span>
          <span v-if="form.tls_layer && showTlsLayer" class="pxe-chip pxe-chip--plain">{{ tlsShort(form.tls_layer) }}</span>
          <span class="pxe-chip pxe-chip--plain">{{ isBuiltin ? t('proxy.builtinBadge') : t('proxy.customBadge') }}</span>
        </span>
      </div>
      <ToggleSwitch
        :key="enableSwitchEpoch"
        id="proxy-enable"
        class="pxe-switch pxe-hero__switch"
        :model-value="displayedEnable"
        :aria-label="t('common.enabled')"
        @update:model-value="onEnableToggle"
      />
    </div>

    <div v-if="isBuiltin" class="pxe-note">
      <PxGlyph name="lock" :size="15" />
      <span>{{ t('proxy.builtinDefaultHint') }}</span>
    </div>
    <div v-if="blockedParent.length" class="pxe-note pxe-note--warn">
      <span>{{ t('proxy.needGlobalEnable', { names: blockedParent.map((item) => item.label).join(', ') }) }}</span>
      <button v-if="meta?.parent_enable_settings_url" type="button" class="pxe-note__btn" @click="openParentSettings">{{ t('proxy.goToSettings') }}</button>
    </div>

    <ValidationPanel :result="validation" />

    <!-- General / Server / Client: an iOS segmented control with a sliding thumb -->
    <div ref="tabsEl" class="pxe-tabs" role="tablist">
      <span class="pxe-tabs__thumb" :style="tabThumbStyle" aria-hidden="true" />
      <button
        v-for="tab in editorTabs"
        :key="tab.value"
        type="button"
        role="tab"
        class="pxe-tabs__opt"
        :class="{ 'is-active': activeTab === tab.value }"
        :aria-selected="activeTab === tab.value"
        :data-tab="tab.value"
        @click="activeTab = tab.value"
      >
        <PxGlyph :name="tab.icon" :size="15" />
        <span>{{ tab.label }}</span>
      </button>
    </div>

    <div class="pxe-layout">
      <div class="pxe-main">
        <Transition :name="`pxe-tab-${tabDir}`" mode="out-in">
          <!-- ---------- General ---------- -->
          <div v-if="activeTab === '0'" key="general" class="pxe-panel">
            <PxSection :title="t('proxy.sectionIdentity')" icon="tag" tint="#0a84ff">
              <PxField
                v-if="!isNew && showCommonProxy"
                :label="t('proxy.isCommonProxy')"
                input-id="proxy-common"
                :hint="t('proxy.isCommonProxyHint')"
                inline
              >
                <ToggleSwitch id="proxy-common" class="pxe-switch" :model-value="Boolean(form.is_common_proxy)" disabled />
              </PxField>
              <PxField
                :label="t('proxy.name')"
                input-id="proxy-name"
                :hint="nameHint"
                :overridable="isBuiltin"
                :overridden="isFieldOverridden('name')"
                @update:overridden="setFieldOverride('name', $event)"
              >
                <InputText id="proxy-name" :model-value="form.name" class="w-full" @update:model-value="onNameInput" @blur="onNameBlur" />
              </PxField>
              <PxField
                v-if="showCustomPath"
                :label="t('proxy.customPath')"
                input-id="proxy-path"
                :hint="t('proxy.customPathAuto')"
                :overridable="isBuiltin"
                :overridden="isFieldOverridden('custom_path')"
                @update:overridden="setFieldOverride('custom_path', $event)"
              >
                <div class="pxe-inline">
                  <InputText id="proxy-path" :model-value="form.custom_path" class="flex-1 min-w-0" dir="ltr" @update:model-value="onCustomPathInput" />
                  <button type="button" class="pxe-icon-btn" :aria-label="t('proxy.regeneratePath')" :title="t('proxy.regeneratePath')" @click="regeneratePath">
                    <PxGlyph name="refresh" :size="17" />
                  </button>
                </div>
              </PxField>
              <PxField :label="t('proxy.slug')" input-id="proxy-slug">
                <InputText id="proxy-slug" v-model="form.slug" class="w-full" dir="ltr" :readonly="structureLocked" />
              </PxField>
              <PxField :label="t('proxy.categories')" input-id="proxy-categories" :hint="t('proxy.categoriesHint')">
                <ProxyCategoriesMultiSelect
                  id="proxy-categories"
                  v-model="form.categories!"
                  :suggested-categories="meta?.suggested_categories ?? []"
                />
              </PxField>
            </PxSection>

            <PxSection :title="t('proxy.sectionConnection')" icon="link" tint="#30b0c7">
              <div class="pxe-rows" :class="{ 'builtin-locked': structureLocked }">
                <PxField v-if="!isNoInbound" :label="t('proxy.protocol')" input-id="proxy-proto" :hint="isNew ? starterNote : undefined">
                  <Select id="proxy-proto" v-model="form.proto" :options="protoOptions" option-label="label" option-value="value" class="w-full" @change="onLinkSettingsChange(); applyStarter('any')" />
                </PxField>
                <PxField v-if="!isNoInbound" :label="t('proxy.transport')" input-id="proxy-transport">
                  <Select id="proxy-transport" v-model="form.transport" :options="transportOptions" option-label="label" option-value="value" class="w-full" @change="onLinkSettingsChange(); applyStarter('tls')" />
                </PxField>
              </div>
              <PxField
                v-if="showTlsLayer"
                :label="t('proxy.tlsLayer')"
                input-id="proxy-tls-layer"
                :overridable="isBuiltin"
                :overridden="isFieldOverridden('tls_layer')"
                @update:overridden="setFieldOverride('tls_layer', $event)"
              >
                <Select
                  id="proxy-tls-layer"
                  v-model="form.tls_layer"
                  :options="tlsLayerOptions"
                  option-label="label"
                  option-value="value"
                  class="w-full"
                  :disabled="isBuiltin && !isFieldOverridden('tls_layer')"
                  @change="onTlsLayerChange(); applyStarter('')"
                />
              </PxField>
              <PxField
                v-if="showTlsLayer && showXhttpDownloadSettings"
                :label="t('proxy.downloadTlsLayer')"
                input-id="proxy-download-tls-layer"
                :overridable="isBuiltin"
                :overridden="isFieldOverridden('download_tls_layer')"
                @update:overridden="setFieldOverride('download_tls_layer', $event)"
              >
                <Select
                  id="proxy-download-tls-layer"
                  v-model="form.download_tls_layer"
                  :options="tlsLayerOptions"
                  option-label="label"
                  option-value="value"
                  class="w-full"
                  :disabled="isBuiltin && !isFieldOverridden('download_tls_layer')"
                  @change="onDownloadTlsLayerChange"
                />
              </PxField>
            </PxSection>

            <PxSection :title="t('proxy.sectionRouting')" icon="route" tint="#5e5ce6" :footer="t('proxy.routingFooter')">
              <div class="pxe-rows" :class="{ 'builtin-locked': structureLocked }">
                <PxField :label="t('proxy.mode')" input-id="proxy-mode">
                  <Select id="proxy-mode" v-model="form.mode" :options="modeOptions" option-label="label" option-value="value" class="w-full" @change="onModeChange" />
                </PxField>
                <PxField v-if="showL7Proto" :label="t('proxy.l7ReverseProto')" input-id="proxy-l7-reverse-proto">
                  <Select id="proxy-l7-reverse-proto" v-model="form.l7_reverse_proto" :options="l7ReverseProtoOptions" option-label="label" option-value="value" class="w-full" @change="onL7ReverseProtoChange" />
                </PxField>
              </div>
              <PxField
                v-if="showStaticPorts"
                :label="t('proxy.inboundTcpPorts')"
                input-id="proxy-tcp-ports"
                :hint="t('proxy.inboundTcpPortsHint')"
                :overridable="isBuiltin"
                :overridden="isFieldOverridden('server_inbound_tcp_ports')"
                @update:overridden="setFieldOverride('server_inbound_tcp_ports', $event)"
              >
                <InputText id="proxy-tcp-ports" v-model="tcpPortsText" class="w-full" dir="ltr" placeholder="2080,2081" :disabled="portFieldLocked('server_inbound_tcp_ports')" />
              </PxField>
              <PxField
                v-if="showStaticPorts"
                :label="t('proxy.inboundUdpPorts')"
                input-id="proxy-udp-ports"
                :hint="t('proxy.inboundUdpPortsHint')"
                :overridable="isBuiltin"
                :overridden="isFieldOverridden('server_inbound_udp_ports')"
                @update:overridden="setFieldOverride('server_inbound_udp_ports', $event)"
              >
                <InputText id="proxy-udp-ports" v-model="udpPortsText" class="w-full" dir="ltr" placeholder="2080,2081" :disabled="portFieldLocked('server_inbound_udp_ports')" />
              </PxField>
              <PxField v-if="showAutoPortsHint" :label="t('proxy.inboundPort')" input-id="proxy-auto-ports">
                <p class="pxe-auto">{{ t('proxy.inboundPortAutoCalculated') }}</p>
              </PxField>
              <PxField v-if="showTcpUdp" :label="showXhttpDownloadSettings ? t('proxy.uploadTcpUdp') : t('proxy.tcpUdp')" input-id="proxy-tcp-udp" :hint="t('proxy.tcpUdpHint')">
                <Select id="proxy-tcp-udp" v-model="form.server_config!.tcp_udp" :options="tcpUdpOptions" option-label="label" option-value="value" class="w-full" :disabled="isBuiltin" />
              </PxField>
              <PxField v-if="showTcpUdp && showXhttpDownloadSettings" :label="t('proxy.downloadTcpUdp')" input-id="proxy-download-tcp-udp" :hint="t('proxy.tcpUdpHint')">
                <Select id="proxy-download-tcp-udp" v-model="form.server_config!.download_tcp_udp" :options="tcpUdpOptions" option-label="label" option-value="value" class="w-full" :disabled="isBuiltin" />
              </PxField>
              <PxField
                v-if="showDomains && showDomainModes"
                :label="t('proxy.domainModes')"
                input-id="proxy-modes"
                :overridable="isBuiltin"
                :overridden="isFieldOverridden('domain_modes')"
                @update:overridden="setFieldOverride('domain_modes', $event)"
              >
                <MultiSelect
                  id="proxy-modes"
                  v-model="form.domain_modes"
                  :options="domainModeSelectOptions"
                  option-label="label"
                  option-value="value"
                  display="chip"
                  class="w-full"
                  :disabled="isBuiltin && !isFieldOverridden('domain_modes')"
                />
              </PxField>
              <PxField
                v-if="showXhttpDownloadSettings"
                :label="t('proxy.downloadDomainModes')"
                input-id="proxy-download-domain-modes"
                :overridable="isBuiltin"
                :overridden="isFieldOverridden('download_domain_modes')"
                @update:overridden="setFieldOverride('download_domain_modes', $event)"
              >
                <MultiSelect
                  id="proxy-download-domain-modes"
                  v-model="form.download_domain_modes"
                  :options="downloadDomainModeSelectOptions"
                  option-label="label"
                  option-value="value"
                  display="chip"
                  class="w-full"
                  :disabled="isBuiltin && !isFieldOverridden('download_domain_modes')"
                />
              </PxField>
            </PxSection>
          </div>

          <!-- ---------- Server ---------- -->
          <div v-else-if="activeTab === '1' && !isNoInbound" key="server" class="pxe-panel">
            <PxSection :title="t('proxy.sectionServer')" icon="server" tint="#34c759">
              <div class="pxe-rows" :class="{ 'builtin-locked': serverLocked }">
                <PxField :label="t('proxy.serverCore')" input-id="server-core">
                  <!-- each core with its colour dot, as on the client core pills -->
                  <Select id="server-core" v-model="form.server_config!.core" :options="meta?.server_cores ?? []" :option-label="coreName" class="w-full" @change="applyStarter('')">
                    <template #value="{ value, placeholder }">
                      <span v-if="value" class="pxe-core-opt"><span class="pxe-core-opt__dot" :style="{ background: protoColor(value) }" aria-hidden="true" />{{ coreName(value) }}</span>
                      <span v-else>{{ placeholder }}</span>
                    </template>
                    <template #option="{ option }">
                      <span class="pxe-core-opt"><span class="pxe-core-opt__dot" :style="{ background: protoColor(option) }" aria-hidden="true" />{{ coreName(option) }}</span>
                    </template>
                  </Select>
                </PxField>
                <PxField v-if="showDirectPortAccess" :label="t('proxy.directPortAccess')" input-id="server-direct-port" :hint="t('proxy.directPortAccessHint')" inline>
                  <ToggleSwitch id="server-direct-port" v-model="form.server_config!.direct_port_access" class="pxe-switch" />
                </PxField>
              </div>
            </PxSection>
            <PxSection :title="t('proxy.inboundTemplate')" icon="code" tint="#ff9f0a">
              <div class="pxe-editor">
                <TemplatedEditor
                  :ref="(el) => setSublinkEditorRef('server-inbound', el)"
                  v-model="form.server_config!.inbound_template!"
                  :variant="usesJsonTemplate(form.server_config!.core) ? 'json' : 'plain'"
                  :height="usesJsonTemplate(form.server_config!.core) ? '360px' : undefined"
                  :rows="16"
                  :core="form.server_config!.core"
                  category="server_inbound"
                  :explicit-slugs="serverTemplateSlugs()"
                  :read-only="serverLocked"
                  :show-override="isBuiltin"
                  :overridden="isFieldOverridden('server_config')"
                  override-field="server-config"
                  show-preview
                  :ua-presets="meta?.example_user_agents ?? []"
                  @focus="onServerEditorFocus"
                  @insert-template="onInsertTemplate"
                  @update:overridden="setFieldOverride('server_config', $event)"
                  @reset="setFieldOverride('server_config', false)"
                  @preview="onServerPreview"
                />
              </div>
            </PxSection>
          </div>

          <!-- ---------- Client ---------- -->
          <div v-else key="client" class="pxe-panel">
            <PxSection :title="t('proxy.sectionClients')" icon="client" tint="#ff375f">
              <template #head-end>
                <button v-if="canEditClientStructure" type="button" class="pxe-pill-btn" @click="openAddClientDialog">
                  <PxGlyph name="plus" :size="14" />
                  <span>{{ t('proxy.addClient') }}</span>
                </button>
              </template>
              <div v-if="clientCoreTabs.length" class="pxe-clients">
                <!-- the client cores: pills -->
                <div class="pxe-cores" role="tablist">
                  <button
                    v-for="core in clientCoreTabs"
                    :key="core"
                    type="button"
                    role="tab"
                    class="pxe-core"
                    :class="{ 'is-active': activeClientCoreTab === core }"
                    :aria-selected="activeClientCoreTab === core"
                    :style="{ '--pxe-chip': protoColor(core) }"
                    @click="activeClientCoreTab = core"
                  >
                    <span class="pxe-core__dot" aria-hidden="true" />
                    <span>{{ coreName(core) }}</span>
                    <span class="pxe-core__count">{{ clientConfigsForCore(core).length }}</span>
                  </button>
                </div>
                <!-- the configs of the chosen core: cards that open and close smoothly -->
                <div class="pxe-configs">
                  <div
                    v-for="item in clientConfigsForCore(activeClientCoreTab)"
                    :key="item.globalIndex"
                    class="pxe-config"
                    :class="{ 'is-open': expandedClientPanel === String(item.globalIndex) && pendingClose !== String(item.globalIndex) }"
                    :data-config="item.globalIndex"
                  >
                    <button
                      type="button"
                      class="pxe-config__head"
                      :aria-expanded="expandedClientPanel === String(item.globalIndex)"
                      @click="toggleClientConfig(String(item.globalIndex))"
                    >
                      <span class="pxe-config__tile" :style="{ '--pxe-chip': protoColor(item.config.core) }"><PxGlyph name="client" :size="16" /></span>
                      <span class="pxe-config__title">{{ clientConfigLabel(item.globalIndex) }}</span>
                      <span v-if="item.config.version" class="pxe-chip pxe-chip--plain" dir="ltr">≥ {{ item.config.version }}</span>
                      <span v-if="isBuiltin && clientCoreOverridden(item.config.core)" class="pxe-chip" style="--pxe-chip: #ff9f0a">{{ t('proxy.fieldOverride') }}</span>
                      <PxGlyph name="down" :size="16" class="pxe-config__chev" />
                    </button>
                    <div class="pxe-config__body" @transitionend.self="onConfigBodyTransitionEnd(String(item.globalIndex), $event)">
                      <div class="pxe-config__inner">
                        <div v-if="expandedClientPanel === String(item.globalIndex) || closingConfigs.has(String(item.globalIndex))" class="pxe-config__content">
                          <div class="pxe-rows" :class="{ 'builtin-locked': clientLocked }">
                            <PxField :label="t('proxy.core')" :input-id="`cc-core-${item.globalIndex}`">
                              <Select :id="`cc-core-${item.globalIndex}`" v-model="item.config.core" :options="clientCoreOptions" :option-label="coreName" class="w-full" @update:model-value="onClientCoreChange(item.globalIndex, $event)">
                              <template #value="{ value, placeholder }">
                                <span v-if="value" class="pxe-core-opt"><span class="pxe-core-opt__dot" :style="{ background: protoColor(value) }" aria-hidden="true" />{{ coreName(value) }}</span>
                                <span v-else>{{ placeholder }}</span>
                              </template>
                              <template #option="{ option }">
                                <span class="pxe-core-opt"><span class="pxe-core-opt__dot" :style="{ background: protoColor(option) }" aria-hidden="true" />{{ coreName(option) }}</span>
                              </template>
                              </Select>
                            </PxField>
                            <PxField :label="t('proxy.version')" :input-id="`cc-ver-${item.globalIndex}`">
                              <InputText :id="`cc-ver-${item.globalIndex}`" v-model="item.config.version" class="w-full" dir="ltr" placeholder="1.10.20" />
                            </PxField>
                          </div>
                          <PxField :label="outboundsTemplateLabel(item.config.core)" stacked>
                            <TemplatedEditor
                              :ref="(el) => setSublinkEditorRef(sublinkEditorKey(item.globalIndex, 'outbound'), el)"
                              v-model="item.config.outbounds_template!"
                              :variant="isSublinkCore(item.config.core) ? 'plain' : (usesJsonTemplate(item.config.core) ? 'json' : 'plain')"
                              :height="!isSublinkCore(item.config.core) && usesJsonTemplate(item.config.core) ? '240px' : undefined"
                              :rows="isSublinkCore(item.config.core) ? 8 : 12"
                              :core="item.config.core"
                              category="client_outbound"
                              :explicit-slugs="clientTemplateSlugs(item.globalIndex)"
                              :show-include="false"
                              :read-only="isBuiltin && !clientCoreOverridden(item.config.core)"
                              :show-override="isBuiltin"
                              :overridden="clientCoreOverridden(item.config.core)"
                              :override-field="`client-${item.config.core}-${item.globalIndex}`"
                              show-preview
                              require-preview-user
                              :ua-presets="meta?.example_user_agents ?? []"
                              @focus="onSublinkEditorFocus(item.globalIndex, 'outbound')"
                              @insert-template="onInsertTemplate"
                              @update:overridden="setFieldOverride(clientFieldKey(item.config.core), $event)"
                              @reset="setFieldOverride(clientFieldKey(item.config.core), false)"
                              @preview="onClientPreview(item.globalIndex, item.config.core, $event)"
                            />
                          </PxField>
                          <div
                            v-if="canEditClientStructure && !item.config.is_builtin && (form.client_config!.core_configs?.length ?? 0) > 1"
                            class="pxe-config__foot"
                          >
                            <button type="button" class="pxe-pill-btn pxe-pill-btn--danger" @click="removeCore(item.globalIndex)">
                              <PxGlyph name="trash" :size="14" />
                              <span>{{ t('common.delete') }}</span>
                            </button>
                          </div>
                        </div>
                      </div>
                    </div>
                  </div>
                </div>
                <button v-if="canEditClientStructure" type="button" class="pxe-add" @click="addClientConfigForCore(activeClientCoreTab)">
                  <PxGlyph name="plus" :size="15" />
                  <span>{{ t('proxy.addClientConfig') }}</span>
                </button>
              </div>
              <p v-else class="pxe-auto pxe-empty">{{ t('proxy.noClientConfigs') }}</p>
            </PxSection>
          </div>
        </Transition>
      </div>

      <TemplateSidePanel
        v-if="showTemplatePanel"
        class="pxe-side"
        :core="templatePanelCore"
        :category="templatePanelCategory"
        :template-text="templatePanelText"
        :explicit-slugs="templatePanelSlugs"
        :section-label="templatePanelSectionLabel"
        :allow-create="templatePanelAllowCreate"
        :read-only="templatePanelReadOnly"
        @insert="onInsertTemplate"
        @cloned="onTemplateCloned"
      />
    </div>
  </div>
  </template>

  <BundleExportDialog v-model:visible="exportDialogVisible" @confirm="runExport" />
  <GenerateExampleDialog
    v-if="recordId"
    v-model:visible="exampleDialogVisible"
    :proxy-id="Number(recordId)"
    :meta="meta"
  />
  <TemplatePreviewDialog
    v-model:visible="previewDialogVisible"
    :loading="previewLoading"
    :result="previewResult"
  />

  <Dialog
    v-model:visible="addClientDialogVisible"
    modal
    :header="t('proxy.addClient')"
    class="w-full max-w-md"
  >
    <HorizontalField :label="t('proxy.core')" input-id="add-client-core">
      <Select
        id="add-client-core"
        v-model="addClientSelectedCore"
        :options="addClientCoreOptions"
        option-label="label"
        option-value="value"
        class="w-full"
      >
        <template #value="{ value, placeholder }">
          <span v-if="value" class="pxe-core-opt"><span class="pxe-core-opt__dot" :style="{ background: protoColor(value) }" aria-hidden="true" />{{ coreName(value) }}</span>
          <span v-else>{{ placeholder }}</span>
        </template>
        <template #option="{ option }">
          <span class="pxe-core-opt"><span class="pxe-core-opt__dot" :style="{ background: protoColor(option.value) }" aria-hidden="true" />{{ option.label }}</span>
        </template>
      </Select>
    </HorizontalField>
    <!-- In the content, stuck to the bottom (as in the user form), not the dialog's footer -->
    <div class="dialog-actions flex flex-wrap items-center justify-end gap-2">
      <Button :label="t('common.cancel')" severity="secondary" text @click="addClientDialogVisible = false" />
      <Button :label="t('common.add')" icon="pi pi-plus" @click="confirmAddClient" />
    </div>
  </Dialog>
  <!-- in the sheet the list behind already has it (one prompt for the app: two would open together) -->
  <ParentEnableDialog v-if="!embedded" />
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, reactive, ref, watch } from 'vue'
import { useDiscardConfirm } from '@/shared/composables/useDiscardConfirm'
import EditorLoadFailed from '@/shared/components/EditorLoadFailed.vue'
import PxSection from '../components/PxSection.vue'
import PxField from '../components/PxField.vue'
import PxGlyph from '../components/PxGlyph.vue'
import { modeGlyph, useProxyLabels } from '../proxy-labels'
import { categoryColor, protoColor } from '@/shared/utils/proto-color'
import { proxyDetail, proxyMeta } from '../proxy-cache'
import { coreName, protocolName } from '@/shared/utils/protocols'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useToast } from 'primevue/usetoast'
import ParentEnableDialog from '@/features/custom-proxy/components/ParentEnableDialog.vue'
import { blockedParentEnables, isBlockedByParent, isEffectivelyEnabled, useParentEnablePrompt } from '@/features/custom-proxy/parent-enable'
import Dialog from 'primevue/dialog'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import InputNumber from 'primevue/inputnumber'
import Select from 'primevue/select'
import MultiSelect from 'primevue/multiselect'
import ToggleSwitch from 'primevue/toggleswitch'
import SysBadge from '@/shared/components/SysBadge.vue'
import HorizontalField from '@/shared/components/HorizontalField.vue'
import TemplatedEditor from '@/shared/components/TemplatedEditor.vue'
import ValidationPanel from '@/shared/components/ValidationPanel.vue'
import { validationToastDetail } from '@/shared/utils/validation-toast'
import ProxyCategoriesMultiSelect from '@/shared/components/ProxyCategoriesMultiSelect.vue'
import TemplateSidePanel from '@/shared/components/TemplateSidePanel.vue'
import BundleExportDialog from '@/shared/components/BundleExportDialog.vue'
import GenerateExampleDialog from '@/features/custom-proxy/components/GenerateExampleDialog.vue'
import TemplatePreviewDialog from '@/shared/components/TemplatePreviewDialog.vue'
import { generateCustomPath } from '@/shared/utils/custom-path'
import {
  buildIncludeSnippet,
  asTemplateSlugList,
  parseReferencedTemplateSlugs,
} from '@/shared/utils/template-slug'
import { SUBLINK_CORE, isSublinkCore, usesJsonTemplate } from '@/shared/utils/core-template'
import { downloadJson, pickFile } from '@/shared/utils/custom-proxy-bundle'
import {
  customProxiesApi,
  type ClientCoreConfig,
  type CustomProxy,
  type CustomProxyMeta,
  type CustomProxyStarterResult,
  type ProxyTemplate,
  type ProxyTransport,
  type TlsLayer,
  type TemplatePreviewResult,
  type ValidationResult,
} from '@/core/api/generated'
import { apiErrorMessage } from '@/core/api/client'

/**
 * A proxy's editor: its own page (`/custom-proxies/<id>`), or `embedded` in the sheet over the Proxies list
 * (ProxyEditorSheet: no page header, no route changes; it asks the sheet to show another proxy with `open`).
 */
const props = withDefaults(
  defineProps<{
    /** A proxy's id, or undefined / "new" for a new one. */
    id?: string
    embedded?: boolean
    /** False while the sheet still glides in: the heavy form waits (a placeholder stands in). */
    editorReady?: boolean
  }>(),
  { id: undefined, embedded: false, editorReady: true },
)
const emit = defineEmits<{
  /** Show another proxy here (replace: instead of the current one in the history). */
  open: [id: number, replace: boolean]
  /** A proxy was created, changed or duplicated (the list behind should reload). */
  changed: []
}>()
/** The proxy's id as a string, undefined for a new one ("new" in the sheet's URL). */
const recordId = computed(() => (props.id && props.id !== 'new' ? props.id : undefined))
const { t } = useI18n()
const route = useRoute()
const router = useRouter()
const toast = useToast()
const { promptParentEnable } = useParentEnablePrompt()
const enableSwitchEpoch = ref(0)

const isNew = computed(() => (!props.embedded && route.name === 'custom-proxy-new') || !recordId.value)
const isBuiltin = computed(() => Boolean(form.is_builtin) && !isNew.value)
const isCommonProxy = computed(() => Boolean(form.is_common_proxy) && !isNew.value && showCommonProxy.value)
const isCustomizedBuiltin = computed(
  () =>
    Boolean(form.server_override || form.client_override)
    || Object.values(form.builtin_overrides ?? {}).some(Boolean),
)
const structureLocked = computed(() => isBuiltin.value)
const serverLocked = computed(() => isBuiltin.value && !isFieldOverridden('server_config'))
const meta = ref<CustomProxyMeta | null>(null)
const saving = ref(false)
const exportDialogVisible = ref(false)
const exampleDialogVisible = ref(false)
const previewDialogVisible = ref(false)
const previewLoading = ref(false)
const previewResult = ref<TemplatePreviewResult | null>(null)
const validation = ref<ValidationResult | null>(null)
const activeTab = ref('0')
const activeClientIndex = ref(0)
const activeClientCoreTab = ref('')
const clientLocked = computed(() => isBuiltin.value && !clientCoreOverridden(activeClientCoreTab.value))
const expandedClientPanel = ref<string | null>(null)
const addClientDialogVisible = ref(false)
const addClientSelectedCore = ref<string | null>(null)

const canEditClientStructure = computed(() => !structureLocked.value || Boolean(form.client_override))

const clientCoreTabs = computed(() => {
  const cores = new Set<string>()
  for (const cc of form.client_config?.core_configs ?? []) {
    if (cc.core) cores.add(cc.core)
  }
  const order = meta.value?.client_cores ?? []
  return [...cores].sort((a, b) => {
    const ai = order.indexOf(a)
    const bi = order.indexOf(b)
    return (ai === -1 ? 999 : ai) - (bi === -1 ? 999 : bi)
  })
})

const addClientCoreOptions = computed(() =>
  (meta.value?.client_cores ?? []).map((core) => ({ label: coreName(core), value: core })),
)

function clientConfigsForCore(core: string) {
  const items: Array<{ config: ClientCoreConfig; globalIndex: number }> = []
  for (const [idx, cc] of (form.client_config?.core_configs ?? []).entries()) {
    if (cc.core === core) items.push({ config: cc, globalIndex: idx })
  }
  return items
}

function syncActiveClientCoreTab() {
  const tabs = clientCoreTabs.value
  if (!tabs.length) {
    activeClientCoreTab.value = ''
    return
  }
  if (!tabs.includes(activeClientCoreTab.value)) {
    activeClientCoreTab.value = tabs[0]!
  }
}

function outboundsTemplateLabel(core: string) {
  if (core === 'wireguard') return t('proxy.wireguardTemplate')
  return isSublinkCore(core) ? t('proxy.linkTemplate') : t('proxy.outboundsTemplate')
}

function defaultSublinkCore(): ClientCoreConfig {
  return {
    core: SUBLINK_CORE,
    version: '',
    slug: 'client-sublink',
    outbounds_template: meta.value?.default_sublink_link ?? '',
  }
}

function applyDefaultSublinkFromMeta() {
  ensureClientCores()
  const sub = form.client_config!.core_configs!.find((c) => isSublinkCore(c.core))
  if (!sub) return
  if (!sub.outbounds_template?.trim() && meta.value?.default_sublink_link) {
    sub.outbounds_template = meta.value.default_sublink_link
  }
}

type ActiveInsertTarget = {
  insertText: (text: string) => void
  ensureSlug?: (slug: string) => void
}

const sublinkEditorRefs = new Map<string, InstanceType<typeof TemplatedEditor>>()
const activeInsertTarget = ref<ActiveInsertTarget | null>(null)

function setSublinkEditorRef(key: string, el: unknown) {
  if (el) {
    sublinkEditorRefs.set(key, el as InstanceType<typeof TemplatedEditor>)
  } else {
    sublinkEditorRefs.delete(key)
  }
}

function sublinkEditorKey(globalIndex: number, field: string) {
  return `${globalIndex}:${field}`
}

function bindActiveEditor(key: string, ensureSlug?: (slug: string) => void) {
  const editor = sublinkEditorRefs.get(key)
  if (!editor) return
  activeInsertTarget.value = {
    insertText: (text) => editor.insertText(text),
    ensureSlug,
  }
}

function onSublinkEditorFocus(globalIndex: number, field: string) {
  activeClientIndex.value = globalIndex
  bindActiveEditor(sublinkEditorKey(globalIndex, field), (slug) => ensureClientTemplateSlug(globalIndex, slug))
}

function onServerEditorFocus() {
  bindActiveEditor('server-inbound', (slug) => ensureTemplateSlug(slug))
}

function inferTransportFromCategories(categories: string[]): ProxyTransport | '' {
  const lower = categories.map((category) => String(category).toLowerCase())
  if (lower.some((tag) => tag.includes('xhttp'))) return 'xhttp'
  if (lower.some((tag) => tag.includes('grpc'))) return 'grpc'
  if (lower.some((tag) => tag.includes('httpupgrade'))) return 'httpupgrade'
  if (lower.some((tag) => tag.includes('ws'))) return 'ws'
  if (lower.some((tag) => tag.includes('tcp'))) return 'tcp'
  if (lower.some((tag) => tag === 'http')) return 'http'
  return ''
}

function effectiveTransport(): ProxyTransport {
  return (form.transport?.trim() || inferTransportFromCategories(form.categories ?? []) || 'tcp') as ProxyTransport
}

function clientFieldKey(core: string) {
  return `client:${core}`
}

function ensureBuiltinState() {
  form.builtin_overrides ??= {}
  form.builtin ??= {}
}

function isFieldOverridden(key: string): boolean {
  return Boolean(form.builtin_overrides?.[key])
}

function clientCoreOverridden(core: string): boolean {
  return isFieldOverridden(clientFieldKey(core))
}

function snapshotBuiltinField(key: string) {
  ensureBuiltinState()
  if (form.builtin![key] !== undefined) return
  if (key === 'server_config') {
    form.builtin![key] = form.server_config?.inbound_template ?? form.builtin_server_config ?? ''
  } else if (key === 'name') {
    form.builtin![key] = form.name ?? ''
  } else if (key === 'custom_path') {
    form.builtin![key] = form.custom_path ?? ''
  } else if (key === 'domain_modes') {
    form.builtin![key] = [...(form.domain_modes ?? [])]
  } else if (key === 'tls_layer') {
    form.builtin![key] = form.tls_layer ?? null
  } else if (key === 'download_tls_layer') {
    form.builtin![key] = form.download_tls_layer ?? null
  } else if (key === 'download_domain_modes') {
    form.builtin![key] = [...(form.download_domain_modes ?? [])]
  } else if (key === 'l7_reverse_proto') {
    form.builtin![key] = form.l7_reverse_proto ?? null
  } else if (key === 'server_inbound_tcp_ports') {
    form.builtin![key] = [...(form.server_config?.inbound_tcp_ports ?? [])]
  } else if (key === 'server_inbound_udp_ports') {
    form.builtin![key] = [...(form.server_config?.inbound_udp_ports ?? [])]
  } else if (key.startsWith('client:')) {
    const core = key.split(':', 2)[1]
    const cc = form.client_config?.core_configs?.find((row) => row.core === core)
    const builtinCc = form.builtin_client_config?.core_configs?.find((row) => row.core === core)
    form.builtin![key] = cc?.outbounds_template ?? builtinCc?.outbounds_template ?? ''
  }
}

function resetFieldFromBuiltin(key: string) {
  const builtin = form.builtin?.[key]
  if (key === 'server_config') {
    const template = String(builtin ?? form.builtin_server_config ?? '')
    if (form.server_config) form.server_config.inbound_template = template
    form.server_override = false
  } else if (key === 'name') {
    form.name = String(builtin ?? form.name ?? '')
  } else if (key === 'custom_path') {
    form.custom_path = String(builtin ?? '')
  } else if (key === 'domain_modes' && Array.isArray(builtin)) {
    form.domain_modes = [...builtin]
  } else if (key === 'tls_layer') {
    form.tls_layer = (builtin as CustomProxy['tls_layer']) ?? form.tls_layer
  } else if (key === 'download_tls_layer') {
    form.download_tls_layer = (builtin as CustomProxy['download_tls_layer']) ?? form.download_tls_layer
  } else if (key === 'download_domain_modes' && Array.isArray(builtin)) {
    form.download_domain_modes = [...builtin]
  } else if (key === 'l7_reverse_proto') {
    form.l7_reverse_proto = (builtin as CustomProxy['l7_reverse_proto']) ?? form.l7_reverse_proto
  } else if (key === 'server_inbound_tcp_ports' && form.server_config) {
    form.server_config.inbound_tcp_ports = portList(builtin)
  } else if (key === 'server_inbound_udp_ports' && form.server_config) {
    form.server_config.inbound_udp_ports = portList(builtin)
  } else if (key.startsWith('client:')) {
    const core = key.split(':', 2)[1]
    const cc = form.client_config?.core_configs?.find((row) => row.core === core)
    if (cc) cc.outbounds_template = String(builtin ?? '')
    form.client_override = false
  }
}

function setFieldOverride(key: string, enabled: boolean) {
  ensureBuiltinState()
  if (enabled) {
    snapshotBuiltinField(key)
    form.builtin_overrides![key] = true
    if (key === 'server_config') form.server_override = true
    if (key.startsWith('client:')) form.client_override = true
  } else {
    resetFieldFromBuiltin(key)
    delete form.builtin_overrides![key]
    if (key === 'server_config') form.server_override = false
    if (key.startsWith('client:')) {
      form.client_override = Object.keys(form.builtin_overrides ?? {}).some((k) => k.startsWith('client:'))
    }
  }
}

const defaultForm = (): CustomProxy => ({
  name: '',
  slug: '',
  enable: true,
  mode: 'domains_l7_gateway',
  // a combination the built-in proxies have (applyStarter fills its templates in): VLESS over TCP + TLS is only a
  // REALITY one, served by another proxy's inbound
  proto: 'vless',
  transport: 'ws',
  tls_layer: 'tls_h1',
  l7_reverse_proto: 'h1',
  download_tls_layer: null,
  download_domain_modes: [],
  categories: [],
  domain_modes: ['direct-valid'],
  custom_path: generateCustomPath(),
  domain_ids: [],
  server_override: false,
  client_override: false,
  builtin: {},
  builtin_overrides: {},
  server_config: {
    core: 'xray',
    inbound_tcp_ports: [],
    inbound_udp_ports: [],
    tcp_udp: 'both',
    download_tcp_udp: 'tcp',
    tag: '',
    direct_port_access: false,
    inbound_template:
      '{\n  "listen": "127.0.0.1",\n  "listen_port": {{ ctx.proxy.port }},\n  "tag": "{{ ctx.proxy.tag }}"\n}',
  },
  client_config: {
    core_configs: [defaultSublinkCore()],
  },
})

const clientCoreOptions = computed(() => meta.value?.client_cores ?? [])

function ensureClientCores() {
  if (!form.client_config!.core_configs?.length) {
    form.client_config!.core_configs = [defaultSublinkCore()]
  }
  for (const cc of form.client_config!.core_configs ?? []) {
    if (!cc.slug) cc.slug = `client-${cc.core}`
    if (isSublinkCore(cc.core)) {
      if (cc.outbounds_template === undefined) cc.outbounds_template = ''
      if (!cc.outbounds_template?.trim() && meta.value?.default_sublink_link) {
        cc.outbounds_template = meta.value.default_sublink_link
      }
    } else if (!cc.outbounds_template) {
      cc.outbounds_template = '[]'
    }
  }
}

const form = reactive<CustomProxy>(defaultForm())

const blockedParent = computed(() => blockedParentEnables(form))
const displayedEnable = computed(() => isEffectivelyEnabled(form))

function onEnableToggle(value: boolean) {
  if (value) {
    if (isBlockedByParent(form)) {
      enableSwitchEpoch.value += 1
      promptParentEnable(blockedParent.value, meta.value?.parent_enable_settings_url, () => {
        // The settings are saved; the proxy turns on when this form is saved.
        Object.assign(form, { enable: true, blocked_by: [] })
      })
      return
    }
    form.enable = true
    return
  }
  form.enable = false
}

function openParentSettings() {
  const url = meta.value?.parent_enable_settings_url
  if (url) window.open(url, '_blank', 'noopener,noreferrer')
}

const ALL_DOMAIN_MODES = [
  'direct-valid',
  'direct-fake',
  'direct-reality',
  'direct-dns',
  'relay-valid',
  'relay-fake',
  'relay-reality',
  'cdn',
] as const
const CDN_CAPABLE_TRANSPORTS = new Set(['xhttp', 'grpc', 'ws', 'httpupgrade'])

function isCdnCapableTransport(transport: string | undefined | null): boolean {
  return CDN_CAPABLE_TRANSPORTS.has(String(transport || '').toLowerCase())
}

const domainModeOptions = computed(() => {
  let modes = [...(meta.value?.domain_modes?.length ? meta.value.domain_modes : ALL_DOMAIN_MODES)]
  if (!isCdnCapableTransport(form.transport)) {
    modes = modes.filter((mode) => mode !== 'cdn')
  }
  if (!transportTlsSupportsReality(form.transport, form.tls_layer) || xhttpUploadIsQuic(form.categories ?? [])) {
    modes = modes.filter((mode) => !isRealityDomainMode(mode))
  }
  return withSelected(modes, form.domain_modes)
})

const downloadDomainModeOptions = computed(() => {
  let modes = [...(meta.value?.domain_modes?.length ? meta.value.domain_modes : ALL_DOMAIN_MODES)]
  if (!isCdnCapableTransport(form.transport)) {
    modes = modes.filter((mode) => mode !== 'cdn')
  }
  if (!transportTlsSupportsReality('xhttp', form.download_tls_layer) || xhttpDownloadIsQuic(form.categories ?? [])) {
    modes = modes.filter((mode) => !isRealityDomainMode(mode))
  }
  return withSelected(modes, form.download_domain_modes)
})

const domainModeSelectOptions = computed(() =>
  domainModeOptions.value.map((value) => ({
    value,
    label: t(`proxy.domainModeLabels.${value}`, value),
  })),
)

const downloadDomainModeSelectOptions = computed(() =>
  downloadDomainModeOptions.value.map((value) => ({
    value,
    label: t(`proxy.domainModeLabels.${value}`, value),
  })),
)

function isRealityDomainMode(mode: string): boolean {
  return mode === 'reality' || mode === 'special' || mode.endsWith('-reality')
}

/** Same rule as the server (proxy_v3/domain_mode_filter.py: transport_tls_supports_reality). */
function transportTlsSupportsReality(transport: string | undefined | null, layer: string | undefined | null): boolean {
  const t = String(transport || '').toLowerCase()
  const l = String(layer || '').toLowerCase()
  // raw HTTP ("rawhttp") also rides REALITY over TLS-h1.
  if (t === 'http') return l === 'tls' || l === 'tls_h2' || l === 'tls_h1'
  if (!t || l === 'http' || l === 'tls_h1' || l === 'quic_tls' || l === 'quic_tcp_tls') return false
  // raw TCP: VLESS served by the REALITY termination inbound.
  if (t === 'grpc' || t === 'tcp') return l === 'tls' || l === 'tls_h2'
  if (t === 'xhttp') return l === 'tls_h2'
  return false
}

/**
 * A built-in proxy's domain modes are the server's (read-only until overridden): never prune
 * them client-side, only modes the admin edits.
 */
function domainModesEditable(key: 'domain_modes' | 'download_domain_modes'): boolean {
  return !isBuiltin.value || isFieldOverridden(key)
}

/** Options always include the selected modes, so a saved value never shows as unselected. */
function withSelected(options: string[], selected: string[] | undefined | null): string[] {
  const extra = (selected ?? []).filter((mode) => !options.includes(mode))
  return extra.length ? [...options, ...extra] : options
}

function xhttpUploadIsQuic(categories: string[]): boolean {
  return categories.some((category) => String(category).toLowerCase() === 'up:quic')
}

function xhttpDownloadIsQuic(categories: string[]): boolean {
  return categories.some((category) => String(category).toLowerCase() === 'down:quic')
}

const showDomains = computed(() => !isIpBased.value && !isNoInbound.value)

const isL7Gateway = computed(() => form.mode === 'domains_l7_gateway')
const isSniGateway = computed(() => form.mode === 'domains_sni_gateway')
const isDnsGateway = computed(() => form.mode === 'domains_dns_gateway')
const isMultiDomainAuto = computed(() => form.mode === 'domains_auto_public_ports')
const isMultiDomainStatic = computed(() => form.mode === 'domains_single_public_port')
const isIpBased = computed(() => form.mode === 'ip')
const isNoInbound = computed(() => form.mode === 'no_inbound')
const COMMON_PROXY_CORES = new Set(['hiddify-core', 'xray'])
const showCommonProxy = computed(
  () => isNoInbound.value || COMMON_PROXY_CORES.has(form.server_config?.core ?? ''),
)
const showTlsLayer = computed(
  () => isL7Gateway.value || isMultiDomainAuto.value || isMultiDomainStatic.value,
)
const showStaticPorts = computed(() => isMultiDomainStatic.value || isIpBased.value)
const showTcpUdp = computed(() => !isL7Gateway.value && !isNoInbound.value)
const showAutoPortsHint = computed(
  () => isMultiDomainAuto.value || isL7Gateway.value || isSniGateway.value || isDnsGateway.value,
)
const showDirectPortAccess = computed(() => !isL7Gateway.value && !isSniGateway.value && !isDnsGateway.value && !isNoInbound.value)
const showL7Proto = computed(() => isL7Gateway.value)
const isXhttpTransport = computed(() => effectiveTransport() === 'xhttp')
const showXhttpDownloadSettings = computed(
  () => isL7Gateway.value && isXhttpTransport.value && form.l7_reverse_proto === 'h2',
)


function onDownloadTlsLayerChange() {
  if (domainModesEditable('download_domain_modes') && !transportTlsSupportsReality('xhttp', form.download_tls_layer)) {
    const next = withoutReality(form.download_domain_modes)
    if (!sameModes(form.download_domain_modes, next)) form.download_domain_modes = next
  }
}

const tcpUdpOptions = computed(() =>
  (meta.value?.tcp_udp_options ?? ['tcp', 'udp', 'both']).map((value) => ({
    value,
    label: t(`proxy.tcpUdpLabels.${value}`, value.toUpperCase()),
  })),
)

function defaultTlsLayerForProxy(): TlsLayer {
  return 'tls'
}

const tlsLayerOptions = computed(() =>
  (meta.value?.tls_layers ?? ['http', 'tls_h1', 'tls_h2', 'tls', 'quic_tls', 'quic_tcp_tls'])
    .filter((layer) => form.proto !== 'naive' || layer !== 'http')
    .map((layer) => ({
      value: layer,
      label: layer === 'http' ? '-' : t(`proxy.tlsLayerLabels.${layer}`, layer.toUpperCase()),
    })),
)

const l7ReverseProtoOptions = computed(() =>
  (meta.value?.l7_reverse_protos ?? ['h1', 'h2', 'h3']).map((p) => ({
    value: p,
    label: p.toUpperCase(),
  })),
)

function portFieldLocked(key: string): boolean {
  return isBuiltin.value && !isFieldOverridden(key)
}

function portList(value: unknown): number[] {
  return Array.isArray(value) ? value.map((port) => Number(port)).filter((port) => Number.isInteger(port) && port > 0) : []
}

function parsePortList(text: string): number[] {
  return text
    .split(/[,;\s]+/)
    .map((part) => Number(part.trim()))
    .filter((port) => Number.isInteger(port) && port > 0)
}

function formatPortList(ports?: number[] | null): string {
  return (ports ?? []).filter((port) => port > 0).join(', ')
}

const tcpPortsText = computed({
  get: () => formatPortList(form.server_config?.inbound_tcp_ports),
  set: (value: string) => {
    if (!form.server_config) return
    form.server_config.inbound_tcp_ports = parsePortList(value)
  },
})

const udpPortsText = computed({
  get: () => formatPortList(form.server_config?.inbound_udp_ports),
  set: (value: string) => {
    if (!form.server_config) return
    const ports = parsePortList(value)
    form.server_config.inbound_udp_ports = ports.length ? ports : [...(form.server_config.inbound_tcp_ports ?? [])]
  },
})

const showCustomPath = computed(() => isL7Gateway.value)

const showDomainModes = computed(
  () =>
    showDomains.value &&
    (isL7Gateway.value || isMultiDomainAuto.value || isMultiDomainStatic.value),
)

const modeOptions = computed(() =>
  (meta.value?.modes ?? []).map((m) => ({
    value: m,
    label: t(`proxy.modeLabels.${m}`, m),
  })),
)

const protoOptions = computed(() =>
  (meta.value?.protos ?? []).map((p) => ({
    value: p,
    label: protocolName(p),
  })),
)

const transportOptions = computed(() =>
  (meta.value?.transports ?? ['tcp', 'http', 'ws', 'httpupgrade', 'grpc', 'xhttp', 'other']).map((tr) => ({
    value: tr,
    label: t(`proxy.transportLabels.${tr}`, tr),
  })),
)

const showClientTemplatePanel = computed(() => {
  if (activeTab.value !== '2') return false
  if (!expandedClientPanel.value) return false
  const idx = Number(expandedClientPanel.value)
  if (Number.isNaN(idx)) return false
  const cc = form.client_config?.core_configs?.[idx]
  return cc?.core === activeClientCoreTab.value
})

const showTemplatePanel = computed(() => activeTab.value === '1' || showClientTemplatePanel.value)

const templatePanelReadOnly = computed(() => {
  if (!isBuiltin.value) return false
  if (activeTab.value === '1') return !form.server_override
  const core = clientCoreAt(activeClientIndex.value).core
  return core ? !clientCoreOverridden(core) : !form.client_override
})

const templatePanelAllowCreate = computed(() => !templatePanelReadOnly.value)

function builtinServerConfig() {
  return form.server_config as NonNullable<CustomProxy['server_config']>
}

function builtinClientConfigs(): ClientCoreConfig[] {
  const client = form.builtin_client_config as { core_configs?: ClientCoreConfig[] } | undefined
  return client?.core_configs ?? []
}

function builtinClientCore(index: number, core?: string): ClientCoreConfig | undefined {
  const configs = builtinClientConfigs()
  if (!configs.length) return undefined
  const cc = clientCoreAt(index)
  const exact = configs.find(
    (c) => c.core === cc.core && (c.version || '') === (cc.version || ''),
  )
  if (exact) return exact
  if (core) {
    const sameCore = configs.filter((c) => c.core === core)
    const local = clientConfigsForCore(core).findIndex((item) => item.globalIndex === index)
    if (local >= 0 && sameCore[local]) return sameCore[local]
    const match = configs.find((c) => c.core === core)
    if (match) return match
  }
  return configs[index]
}

function serverTemplateSlugs(): string[] {
  const slugs = asTemplateSlugList(form.server_config?.template_slugs)
  if (isBuiltin.value && !form.server_override) {
    const builtin = asTemplateSlugList(builtinServerConfig().template_slugs)
    return builtin.length ? builtin : slugs
  }
  return slugs
}

function clientTemplateSlugs(index: number): string[] {
  const cc = clientCoreAt(index)
  const text = cc.outbounds_template ?? ''
  if (isBuiltin.value && !clientCoreOverridden(cc.core)) {
    const builtinText = builtinClientCore(index, cc.core)?.outbounds_template ?? ''
    return parseReferencedTemplateSlugs(builtinText || text, [])
  }
  return parseReferencedTemplateSlugs(text, [])
}

function clientCoreAt(index: number): ClientCoreConfig {
  return form.client_config?.core_configs?.[index] ?? { core: SUBLINK_CORE }
}

function formatVersionLabel(version?: string | null): string {
  const ver = version?.trim()
  if (!ver) return ''
  const normalized = ver.replace(/^v/i, '').replace(/^[≥<]=\s*/, '').trim()
  return normalized ? ` ≥ ${normalized}` : ''
}

function clientCoreTitle(index: number) {
  const cc = clientCoreAt(index)
  const core = cc.core ?? ''
  return `${coreName(core)}${formatVersionLabel(cc.version)}`
}

function clientConfigLabel(index: number) {
  const cc = clientCoreAt(index)
  const ver = cc.version?.trim()
  // the core by its name (SubLink, XRay, SingBox, Hiddify Core, Clash), not its key
  if (ver) return `${coreName(cc.core)} ≥ ${ver.replace(/^v/i, '')}`
  const sameCore = clientConfigsForCore(cc.core)
  if (sameCore.length > 1) {
    const pos = sameCore.findIndex((item) => item.globalIndex === index) + 1
    return `${coreName(cc.core)} #${pos}`
  }
  return coreName(cc.core) || t('proxy.clientConfigDefault')
}

function defaultVersionForCore(core: string): string {
  ensureClientCores()
  const existing = (form.client_config!.core_configs ?? []).filter((c) => c.core === core)
  if (!existing.some((c) => !c.version?.trim())) return ''
  let n = 1
  while (existing.some((c) => c.version === String(n))) n += 1
  return String(n)
}

function defaultConfigForCore(core: string): ClientCoreConfig {
  if (isSublinkCore(core)) {
    const sub = defaultSublinkCore()
    sub.core = core
    sub.version = defaultVersionForCore(core)
    return sub
  }
  return {
    core,
    version: defaultVersionForCore(core),
    slug: `client-${core}`,
    outbounds_template: usesJsonTemplate(core) ? '[]' : '',
  }
}

function focusClientConfig(globalIndex: number) {
  const cc = clientCoreAt(globalIndex)
  activeClientCoreTab.value = cc.core
  expandedClientPanel.value = String(globalIndex)
  activeClientIndex.value = globalIndex
}

function onClientAccordionChange(value: string | string[] | null | undefined) {
  const id = Array.isArray(value) ? value[0] : value
  expandedClientPanel.value = id ?? null
  if (id != null && id !== '') {
    const idx = Number(id)
    if (!Number.isNaN(idx)) activeClientIndex.value = idx
  }
}

function onClientCoreChange(globalIndex: number, core: string) {
  const cc = clientCoreAt(globalIndex)
  const prevCore = cc.core
  cc.core = core
  if (isSublinkCore(core) && !cc.outbounds_template) {
    const defaults = defaultSublinkCore()
    cc.outbounds_template = defaults.outbounds_template
    cc.slug = defaults.slug
  } else if (!isSublinkCore(core) && !cc.outbounds_template) {
    cc.outbounds_template = usesJsonTemplate(core) ? '[]' : ''
  }
  activeClientCoreTab.value = core
  expandedClientPanel.value = String(globalIndex)
  activeClientIndex.value = globalIndex
  if (prevCore !== core) syncActiveClientCoreTab()
}

function openAddClientDialog() {
  addClientSelectedCore.value = addClientCoreOptions.value[0]?.value ?? null
  addClientDialogVisible.value = true
}

function confirmAddClient() {
  const core = addClientSelectedCore.value
  if (!core) return
  addClientCore(core)
  addClientDialogVisible.value = false
}

function addClientCore(core: string) {
  ensureClientCores()
  const cfg = defaultConfigForCore(core)
  form.client_config!.core_configs!.push(cfg)
  focusClientConfig(form.client_config!.core_configs!.length - 1)
  syncActiveClientCoreTab()
}

function addClientConfigForCore(core: string) {
  ensureClientCores()
  const cfg = defaultConfigForCore(core)
  cfg.core = core
  form.client_config!.core_configs!.push(cfg)
  focusClientConfig(form.client_config!.core_configs!.length - 1)
}

const templatePanelCore = computed(() => {
  if (activeTab.value === '1') return form.server_config?.core
  return clientCoreAt(activeClientIndex.value).core
})

const templatePanelCategory = computed(() =>
  activeTab.value === '1' ? 'server_inbound' : 'client_outbound',
)

const templatePanelText = computed(() => {
  if (activeTab.value === '1') {
    const tpl = form.server_config?.inbound_template ?? ''
    if (isBuiltin.value && !form.server_override) {
      return builtinServerConfig().inbound_template ?? tpl
    }
    return tpl
  }
  const cc = clientCoreAt(activeClientIndex.value)
  const tpl = cc.outbounds_template ?? ''
  if (isBuiltin.value && !form.client_override) {
    const builtin = builtinClientCore(activeClientIndex.value, cc.core)
    if (builtin) {
      return builtin.outbounds_template ?? tpl
    }
  }
  return tpl
})

const templatePanelSlugs = computed(() => {
  if (activeTab.value === '1') return serverTemplateSlugs()
  return clientTemplateSlugs(activeClientIndex.value)
})

const templatePanelSectionLabel = computed(() => {
  if (activeTab.value === '1') return coreName(form.server_config?.core ?? '')
  return clientCoreTitle(activeClientIndex.value)
})

function slugifyName(name: string): string {
  return name
    .trim()
    .toLowerCase()
    .replace(/[^a-z0-9_-]+/g, '-')
    .replace(/^-+|-+$/g, '')
}

// Built-in proxies keep the catalog tag in builtin.name; typing a different tag opts in to the override.
const builtinName = computed(() => (isBuiltin.value ? String(form.builtin?.name ?? '') : ''))
const nameHint = computed(() =>
  isBuiltin.value && isFieldOverridden('name') && builtinName.value
    ? t('proxy.defaultTagName', { name: builtinName.value })
    : undefined,
)

function onNameInput(value: string | undefined) {
  if (isBuiltin.value && !isFieldOverridden('name')) snapshotBuiltinField('name')
  form.name = value ?? ''
  if (!isBuiltin.value) return
  const differs = form.name.trim() !== builtinName.value
  if (differs && !isFieldOverridden('name')) form.builtin_overrides!['name'] = true
  else if (!differs && isFieldOverridden('name')) delete form.builtin_overrides!['name']
}

function onNameBlur() {
  if (!form.slug?.trim() && form.name.trim()) {
    form.slug = slugifyName(form.name)
  }
}

// Built-in proxies only save custom_path when it is overridden; editing it opts in.
function markCustomPathOverridden() {
  if (isBuiltin.value && !isFieldOverridden('custom_path')) setFieldOverride('custom_path', true)
}

function onCustomPathInput(value: string | undefined) {
  markCustomPathOverridden()
  form.custom_path = value ?? ''
}

function regeneratePath() {
  markCustomPathOverridden()
  form.custom_path = generateCustomPath()
}

function onLinkSettingsChange() {
  if (!form.tls_layer && showTlsLayer.value) {
    form.tls_layer = defaultTlsLayerForProxy()
  }
  if (form.proto === 'naive' && form.tls_layer === 'http') {
    form.tls_layer = defaultTlsLayerForProxy()
  }
}

/*
 * A new proxy takes its templates and link settings from the built-in proxy with the same protocol, transport and TLS
 * (the form's own defaults are a VLESS + TCP + TLS link and a server inbound without a protocol, whatever is picked).
 * Templates the admin changed since they were filled in are replaced only after asking.
 */
/** What the last fill-in set (starterState): the admin changed it when it differs, and is asked before a new one. */
let starterApplied = ''
/** The combination the current templates are for (starterCombo), '' when the form's own defaults are left. */
let starterAppliedCombo = ''
/** The templates the last fill-in set (templatesState): still those when equal. */
let starterAppliedTemplates = ''
let starterSeq = 0
let starterPending: Promise<void> | null = null
const starterNote = ref('')
/** Server cores the built-in proxies have templates for (the others take a proxy's template as it is). */
const STARTER_CORES = ['xray', 'hiddify-core']

function templatesState(): string {
  return JSON.stringify([form.server_config?.inbound_template ?? '', (form.client_config?.core_configs ?? []).map((c) => [c.core, c.outbounds_template ?? ''])])
}

/*
 * What the admin may have set since the last fill-in. Not the mode (it is part of the combination, starterCombo) nor
 * the domain modes as such: the form drops the ones a transport or TLS cannot use by itself (watchers), which is no
 * change of the admin's; one the admin added is (domainModesAdded).
 */
function starterState(): string {
  const sc = form.server_config
  return JSON.stringify([
    templatesState(),
    domainModesAdded(),
    form.categories ?? [],
    form.l7_reverse_proto ?? null,
    sc?.inbound_tcp_ports ?? [],
    sc?.inbound_udp_ports ?? [],
  ])
}

function domainModesAdded(): string[] {
  return (form.domain_modes ?? []).filter((m) => !autoDomainModes.includes(m))
}

function starterCombo(): string {
  return [form.proto, form.transport ?? '', form.tls_layer ?? '', form.server_config?.core ?? '', form.mode ?? ''].join(' / ')
}

/** ``loose``: what the admin just changed may pull the rest along ('any': the protocol; 'tls': the transport). */
function applyStarter(loose: '' | 'tls' | 'any'): Promise<void> {
  const run = fillFromStarter(loose)
  const pending: Promise<void> = run.finally(() => {
    if (starterPending === pending) starterPending = null
  })
  starterPending = pending
  return run
}

async function fillFromStarter(loose: '' | 'tls' | 'any') {
  // first: an answer still on its way is for an older pick, also when this one asks for nothing (e.g. HAProxy picked)
  const seq = ++starterSeq
  if (!isNew.value || isNoInbound.value || !form.proto) return
  if (!STARTER_CORES.includes(form.server_config?.core ?? '')) {
    starterNote.value = ''
    return
  }
  const formSeq = loadSeq
  let res: CustomProxyStarterResult
  try {
    // a mode without the TLS field (ip, SNI gateway) takes the built-in's TLS: the one left in the form cannot be changed
    const tlsLayer = showTlsLayer.value ? form.tls_layer : null
    res = await customProxiesApi.starter({ proto: form.proto, transport: form.transport, tls_layer: tlsLayer, server_core: form.server_config?.core, mode: form.mode, loose })
  } catch {
    return // nothing filled in: the form keeps what it has
  }
  // an answer for a form that is gone (another proxy opened, or this one saved meanwhile) changes nothing
  // nor for a mode without inbound picked meanwhile (it has no templates to take)
  if (seq !== starterSeq || formSeq !== loadSeq || !isNew.value || isNoInbound.value) return
  if (!res.found || !res.fields) {
    starterNote.value = t('proxy.starterNone')
    return
  }
  const name = res.source_name ?? ''
  if (starterApplied !== starterState() && !window.confirm(t('proxy.starterReplace', { name }))) return
  const f = res.fields
  const modeChanged = (f.mode ?? form.mode) !== form.mode
  form.mode = f.mode ?? form.mode
  form.proto = f.proto ?? form.proto
  form.transport = f.transport ?? undefined
  form.tls_layer = f.tls_layer ?? null
  form.l7_reverse_proto = f.l7_reverse_proto ?? null
  form.download_tls_layer = f.download_tls_layer ?? null
  form.download_domain_modes = [...(f.download_domain_modes ?? [])]
  form.categories = [...(f.categories ?? [])]
  form.domain_modes = [...(f.domain_modes ?? [])]
  // the proxy's own tag stays: the built-in one already uses its own
  form.server_config = { ...form.server_config!, ...f.server_config, tag: form.server_config?.tag ?? '', direct_port_access: form.server_config?.direct_port_access ?? false }
  form.client_config = { ...form.client_config, core_configs: (f.client_config?.core_configs ?? []).map((c) => ({ ...c })) }
  if (form.mode === 'domains_l7_gateway') {
    if (!form.custom_path?.trim() || form.custom_path === '/random_auto') form.custom_path = generateCustomPath()
  } else {
    form.custom_path = ''
  }
  if (modeChanged && !['domains_l7_gateway', 'domains_auto_public_ports', 'domains_single_public_port'].includes(form.mode ?? '')) form.domain_ids = []
  ensureClientCores()
  syncActiveClientCoreTab()
  ensureXhttpDownloadDefaults()
  const record = () => {
    modeBefore = form.mode
    autoDomainModes = [...(form.domain_modes ?? [])]
    starterApplied = starterState()
    starterAppliedCombo = starterCombo()
    starterAppliedTemplates = templatesState()
  }
  record()
  await nextTick() // the form's own watchers adjust what was filled in: that is the filled-in state too
  if (seq !== starterSeq || formSeq !== loadSeq) return // a newer fill-in or another form: its own note
  record()
  starterNote.value = res.exact ? t('proxy.starterFrom', { name }) : t('proxy.starterNear', { name })
}

function onTlsLayerChange() {
  if (domainModesEditable('domain_modes') && !transportTlsSupportsReality(form.transport, form.tls_layer)) {
    const next = withoutReality(form.domain_modes)
    if (!sameModes(form.domain_modes, next)) form.domain_modes = next
  }
  if (form.proto === 'naive' && form.tls_layer === 'http') {
    form.tls_layer = defaultTlsLayerForProxy()
  }
}

function withoutReality(modes: string[] | undefined | null): string[] {
  return (modes ?? []).filter((mode) => !isRealityDomainMode(mode))
}

function sameModes(left: string[] | undefined | null, right: string[]): boolean {
  const current = left ?? []
  return current.length === right.length && current.every((mode, index) => mode === right[index])
}

function ensureXhttpDownloadDefaults() {
  if (!showXhttpDownloadSettings.value) {
    if (form.download_tls_layer != null) form.download_tls_layer = null
    if (form.download_domain_modes?.length) form.download_domain_modes = []
    if (form.server_config?.download_tcp_udp != null) {
      form.server_config.download_tcp_udp = undefined
    }
    return
  }
  if (!form.download_tls_layer) {
    form.download_tls_layer = 'tls'
  }
  if (!form.download_domain_modes?.length) {
    form.download_domain_modes = [...(form.domain_modes ?? ['direct-valid'])]
  }
  if (!form.server_config!.tcp_udp) {
    form.server_config!.tcp_udp = 'tcp'
  }
  if (!form.server_config!.download_tcp_udp) {
    form.server_config!.download_tcp_udp = 'tcp'
  }
  if (domainModesEditable('domain_modes') && xhttpUploadIsQuic(form.categories ?? [])) {
    const next = withoutReality(form.domain_modes)
    if (!sameModes(form.domain_modes, next)) form.domain_modes = next
  }
  if (domainModesEditable('download_domain_modes') && xhttpDownloadIsQuic(form.categories ?? [])) {
    const next = withoutReality(form.download_domain_modes)
    if (!sameModes(form.download_domain_modes, next)) form.download_domain_modes = next
  }
}

function onL7ReverseProtoChange() {
  ensureXhttpDownloadDefaults()
}

/** Each mode's default domain modes: kept when the admin had not changed them (a new form starts with the L7 ones). */
const MODE_DEFAULT_DOMAIN_MODES: Record<string, string[]> = {
  domains_l7_gateway: ['direct-valid'],
  domains_sni_gateway: ['direct-valid', 'relay-valid'],
  domains_dns_gateway: ['direct-dns'],
  ip: ['direct-valid'],
  domains_auto_public_ports: ['direct-valid', 'relay-valid'],
  domains_single_public_port: ['direct-valid', 'relay-valid'],
}
/** The mode before the current change (onModeChange). */
let modeBefore: string | undefined
/** The domain modes the form set by itself last (a mode's defaults, a built-in's): not changed by the admin. */
let autoDomainModes: string[] = []

function onModeChange() {
  const previous = modeBefore
  modeBefore = form.mode
  // what this function changes by itself (path, L7 protocol, TLS, ports) is no change of the admin's
  const untouchedByAdmin = isNew.value && starterApplied === starterState()
  // domain modes the admin did not change take the new mode's: on a new proxy (none, the previous mode's defaults,
  // what the form set); on a saved one only across DNS gateway, whose domain modes no other mode can use
  const previousDefaults = sameModes(form.domain_modes, MODE_DEFAULT_DOMAIN_MODES[previous ?? ''] ?? [])
  const dnsSwitch = (previous === 'domains_dns_gateway') !== (form.mode === 'domains_dns_gateway')
  const untouched = isNew.value
    ? !form.domain_modes?.length || sameModes(form.domain_modes, autoDomainModes) || previousDefaults
    : dnsSwitch && previousDefaults
  if (untouched && form.mode && MODE_DEFAULT_DOMAIN_MODES[form.mode]) {
    form.domain_modes = [...MODE_DEFAULT_DOMAIN_MODES[form.mode]]
    autoDomainModes = [...form.domain_modes]
  }
  // DNS gateway set TLS to "http" (none): another mode takes the TLS of a proxy again
  if (previous === 'domains_dns_gateway' && form.mode !== 'domains_dns_gateway' && form.tls_layer === 'http') form.tls_layer = defaultTlsLayerForProxy()
  if (form.mode === 'domains_l7_gateway') {
    if (!form.custom_path?.trim() || form.custom_path === '/random_auto') {
      form.custom_path = generateCustomPath()
    }
    if (!form.l7_reverse_proto) {
      form.l7_reverse_proto = 'h2'
    }
    if (!form.tls_layer) {
      form.tls_layer = defaultTlsLayerForProxy()
    }
  } else if (form.mode === 'domains_sni_gateway') {
    if (!form.domain_modes?.length) {
      form.domain_modes = ['direct-valid', 'relay-valid']
    }
    form.custom_path = ''
    form.l7_reverse_proto = null
    form.tls_layer = 'tls'
    form.domain_ids = []
  } else if (form.mode === 'domains_dns_gateway') {
    if (!form.domain_modes?.length) {
      form.domain_modes = ['direct-dns']
    }
    form.custom_path = ''
    form.l7_reverse_proto = null
    form.tls_layer = 'http'
    form.domain_ids = []
    form.server_config!.inbound_tcp_ports = []
    form.server_config!.inbound_udp_ports = []
  } else if (form.mode === 'ip') {
    form.custom_path = ''
    form.l7_reverse_proto = null
    form.domain_ids = []
    if (!form.domain_modes?.length) {
      form.domain_modes = ['direct-valid']
    }
  } else if (form.mode === 'domains_auto_public_ports') {
    form.custom_path = ''
    form.l7_reverse_proto = null
    if (!form.tls_layer) {
      form.tls_layer = defaultTlsLayerForProxy()
    }
    if (!form.domain_modes?.length) {
      form.domain_modes = ['direct-valid', 'relay-valid']
    }
    form.server_config!.inbound_tcp_ports = []
    form.server_config!.inbound_udp_ports = []
  } else if (form.mode === 'domains_single_public_port') {
    form.custom_path = ''
    form.l7_reverse_proto = null
    if (!form.tls_layer) {
      form.tls_layer = defaultTlsLayerForProxy()
    }
    if (!form.domain_modes?.length) {
      form.domain_modes = ['direct-valid', 'relay-valid']
    }
  } else if (form.mode === 'no_inbound') {
    form.custom_path = ''
    form.l7_reverse_proto = null
    form.domain_ids = []
    form.domain_modes = []
    form.server_config!.inbound_tcp_ports = []
    form.server_config!.inbound_udp_ports = []
  } else if (isL7Gateway.value || isSniGateway.value) {
    form.server_config!.inbound_tcp_ports = []
    form.server_config!.inbound_udp_ports = []
  }
  ensureXhttpDownloadDefaults()
  if (untouchedByAdmin) starterApplied = starterState()
  // a mode's templates differ (behind the L7 gateway the server has no TLS): a new proxy takes this mode's
  if (isNew.value) void applyStarter('')
}

function ensureTemplateSlug(slug: string) {
  const slugs = form.server_config!.template_slugs ?? []
  if (!slugs.includes(slug)) {
    form.server_config!.template_slugs = [...slugs, slug]
  }
}

function ensureClientTemplateSlug(_idx: number, _slug: string) {
  // Slugs are inferred from template includes.
}

function appendInclude(target: 'server' | 'client', slug: string, coreIdx?: number) {
  const snippet = buildIncludeSnippet(slug)
  if (target === 'server') {
    ensureTemplateSlug(slug)
    const tpl = form.server_config!.inbound_template ?? ''
    if (!tpl.includes(snippet)) {
      form.server_config!.inbound_template = (tpl.trim() ? `${tpl}\n` : '') + snippet
    }
    return
  }
  const idx = coreIdx ?? activeClientIndex.value
  const cc = form.client_config!.core_configs?.[idx]
  if (!cc) return
  ensureClientTemplateSlug(idx, slug)
  const tpl = cc.outbounds_template ?? ''
  if (!tpl.includes(snippet)) {
    cc.outbounds_template = (tpl.trim() ? `${tpl}\n` : '') + snippet
  }
}

function onInsertTemplate(tpl: ProxyTemplate) {
  const snippet = buildIncludeSnippet(tpl.slug)
  if (activeInsertTarget.value) {
    activeInsertTarget.value.ensureSlug?.(tpl.slug)
    activeInsertTarget.value.insertText(snippet)
    return
  }
  if (activeTab.value === '1') {
    appendInclude('server', tpl.slug)
  } else {
    appendInclude('client', tpl.slug, activeClientIndex.value)
  }
}

function onTemplateCloned() {
  // side panel reloads via TemplateSidePanel
}

async function runExport(excludeBuiltin: boolean) {
  ensureClientCores()
  try {
    const bundle = await customProxiesApi.exportBundle({
      ...form,
      id: recordId.value ? Number(recordId.value) : undefined,
      exclude_builtin_templates: excludeBuiltin,
    })
    const name = (form.slug || form.name || 'custom-proxy').replace(/[^a-z0-9_-]+/gi, '-')
    downloadJson(bundle, `${name}.json`)
  } catch {
    toast.add({ severity: 'error', summary: t('proxy.exportFailed'), life: 4000 })
  }
}

async function runImport() {
  // the file's content replaces this form's: unsaved changes here would be lost, so ask first
  if (dirty.value && !(await discardConfirm(t('proxy.discardMessage')))) return
  const file = await pickFile()
  if (!file) return
  try {
    const bundle = JSON.parse(await file.text())
    const result = await customProxiesApi.importBundle(bundle)
    const proxy = result.proxy
    Object.assign(form, proxy)
    form.server_config = { ...defaultForm().server_config, ...proxy.server_config }
    if (!form.transport) {
      form.transport = (inferTransportFromCategories(form.categories ?? []) || 'tcp') as ProxyTransport
    }
    if (!form.tls_layer && showTlsLayer.value) {
      form.tls_layer = defaultTlsLayerForProxy()
    }
    form.client_config = {
      core_configs: proxy.client_config?.core_configs?.length
        ? proxy.client_config.core_configs
        : [defaultSublinkCore()],
    }
    ensureClientCores()
    syncActiveClientCoreTab()
    if (clientCoreTabs.value.length) {
      focusClientConfig(0)
    }
    toast.add({
      severity: 'success',
      summary: t('proxy.importSuccess', { count: result.templates_imported }),
      life: 4000,
    })
  } catch {
    toast.add({ severity: 'error', summary: t('proxy.importFailed'), life: 4000 })
  }
}

function removeCore(idx: number) {
  if ((form.client_config!.core_configs?.length ?? 0) <= 1) return
  const cc = clientCoreAt(idx)
  if (cc.is_builtin) return
  const removedCore = cc.core
  form.client_config!.core_configs?.splice(idx, 1)
  ensureClientCores()
  syncActiveClientCoreTab()
  const remaining = clientConfigsForCore(removedCore)
  if (remaining.length) {
    focusClientConfig(remaining[0]!.globalIndex)
  } else if (form.client_config!.core_configs!.length) {
    focusClientConfig(0)
  } else {
    expandedClientPanel.value = null
  }
}

/* --- the redesigned layout: the hero card, the tabs control, the direction a tab change slides --- */
const { transportName, tlsShort } = useProxyLabels()
const heroColor = computed(() => (form.mode === 'no_inbound' ? '#8e8e93' : protoColor(form.proto || form.mode || '')))
const editorTabs = computed(() => [
  { value: '0', label: t('proxy.tabGeneral'), icon: 'tag' },
  ...(isNoInbound.value ? [] : [{ value: '1', label: t('proxy.tabServer'), icon: 'server' }]),
  { value: '2', label: t('proxy.tabClient'), icon: 'client' },
])
const tabsEl = ref<HTMLElement | null>(null)
const tabThumb = ref({ x: 0, w: 0 })
function placeTabThumb() {
  const el = tabsEl.value?.querySelector<HTMLElement>('.pxe-tabs__opt.is-active')
  if (el) tabThumb.value = { x: el.offsetLeft, w: el.offsetWidth }
}
const tabThumbStyle = computed(() => ({ width: `${tabThumb.value.w}px`, transform: `translateX(${tabThumb.value.x}px)`, opacity: tabThumb.value.w ? 1 : 0 }))
let tabsObserver: ResizeObserver | undefined
watch(tabsEl, (el) => {
  tabsObserver?.disconnect()
  if (!el) return
  tabsObserver = new ResizeObserver(() => placeTabThumb())
  tabsObserver.observe(el)
  void nextTick(placeTabThumb)
})
/*
 * A client config's card opens and closes smoothly: its height goes from what it is to what it will be (measured),
 * then back to "auto". When it closes, its content stays until the card has folded, so the fold is seen.
 */
const closingConfigs = ref(new Set<string>())
/** A card folding shut whose "closed" state is applied once the fold is over (that state change re-renders the side
 * panel: done before the fold, it held the fold back a few hundred milliseconds) */
const pendingClose = ref<string | null>(null)
const configBody = (key: string) => document.querySelector<HTMLElement>(`.pxe-config[data-config="${key}"] .pxe-config__body`)
function foldShut(key: string, el: HTMLElement) {
  el.style.height = `${el.getBoundingClientRect().height}px`
  closingConfigs.value = new Set([...closingConfigs.value, key])
  void el.offsetHeight
  el.style.height = '0px'
  settleAfterFold(key)
}
/** The fold's end, should its transitionend not come: one timer per card, a newer fold of it replaces the older one
 * (an older timer fired mid-fold and cut it short) */
const foldTimers = new Map<string, number>()
function settleAfterFold(key: string) {
  window.clearTimeout(foldTimers.get(key))
  foldTimers.set(
    key,
    window.setTimeout(() => {
      foldTimers.delete(key)
      onConfigBodyTransitionEnd(key)
    }, 600),
  )
}
async function toggleClientConfig(key: string) {
  const reduce = window.matchMedia('(prefers-reduced-motion: reduce)').matches
  const open = expandedClientPanel.value
  const openEl = open ? configBody(open) : null
  if (reduce) {
    onClientAccordionChange(open === key ? null : key)
    return
  }
  if (open === key) {
    // a tap on the open card: it folds first, then it is closed
    if (pendingClose.value === key) return
    if (openEl) {
      pendingClose.value = key
      foldShut(key, openEl)
    } else onClientAccordionChange(null)
    return
  }
  // another card: the open one folds while the new one opens from 0 to its content's height
  pendingClose.value = null
  if (open && openEl) foldShut(open, openEl)
  onClientAccordionChange(key)
  await nextTick()
  const el = configBody(key)
  if (el) {
    el.style.height = '0px'
    void el.offsetHeight
    el.style.height = `${el.scrollHeight}px`
    settleAfterFold(key)
  }
}
function onConfigBodyTransitionEnd(key: string, event?: TransitionEvent) {
  if (event && event.propertyName !== 'height') return
  const el = configBody(key)
  if (pendingClose.value === key) {
    // the fold of the open card is over: now it is closed
    pendingClose.value = null
    onClientAccordionChange(null)
  }
  if (expandedClientPanel.value === key) {
    // opened: back to its own height (the content can grow, e.g. the code editor)
    if (el) el.style.height = ''
    return
  }
  if (el) el.style.height = ''
  if (!closingConfigs.value.has(key)) return
  const next = new Set(closingConfigs.value)
  next.delete(key)
  closingConfigs.value = next
}

/** A tab further right slides in from the right (from the left in RTL), one further left from the left */
const tabDir = ref<'fwd' | 'back'>('fwd')
watch(activeTab, (now, before) => {
  tabDir.value = Number(now) >= Number(before) ? 'fwd' : 'back'
  void nextTick(placeTabThumb)
})
watch(() => editorTabs.value.length, () => nextTick(placeTabThumb))

/* --- loading state and unsaved changes --- */
const loaded = ref(false)
/** The proxy could not be loaded (deleted, no network): a notice with Try Again instead of the placeholder. */
const loadFailed = ref(false)
const duplicating = ref(false)
const discardConfirm = useDiscardConfirm()
/**
 * Unsaved changes: on at the first change (closing right after a key still asks); the exact comparison with the state
 * as last loaded or saved (the form holds whole config templates) runs a moment after the typing stops, and turns it
 * off again when the change was undone.
 */
let snapshot = ''
const savedState = () => JSON.stringify(form)
const dirty = ref(false)
let dirtyTimer = 0
function checkDirty() {
  window.clearTimeout(dirtyTimer)
  dirty.value = loaded.value && savedState() !== snapshot
}
watch(
  form,
  () => {
    if (!loaded.value) return
    dirty.value = true
    window.clearTimeout(dirtyTimer)
    dirtyTimer = window.setTimeout(checkDirty, 250)
  },
  { deep: true },
)
/** The form as it is now is the saved state (after the watchers that fill in defaults have run). */
async function markClean() {
  await nextTick()
  await nextTick()
  modeBefore = form.mode // the loaded or saved state: what a mode change starts from
  autoDomainModes = isNew.value ? [...(form.domain_modes ?? [])] : []
  snapshot = savedState()
  checkDirty()
}
/*
 * A field shown for the first time can normalize its value (a select, a tab built lazily): that is not the user's
 * change. While nothing was changed yet, the state after the form (or a tab) is built is the saved state too.
 */
async function settleIfClean() {
  if (!loaded.value) return
  // what the user changed before this stays unsaved
  checkDirty()
  if (dirty.value) return
  await markClean()
}
watch(
  () => loaded.value && props.editorReady,
  (shown) => {
    if (shown) void settleIfClean()
  },
)
/** Set by a first save: the next load (the new id) refreshes the form in place, no placeholder, editors kept */
let quietReload = false
let loadSeq = 0

/** A proxy from the server into the form, with the defaults the form needs filled in (older or partial records) */
function applyLoaded(data: CustomProxy) {
  Object.assign(form, data)
  form.server_config = { ...defaultForm().server_config, ...data.server_config }
  if (!form.server_config.inbound_tcp_ports?.length && data.server_config?.inbound_port) {
    form.server_config.inbound_tcp_ports = [data.server_config.inbound_port]
  }
  if (!form.server_config.inbound_udp_ports?.length && form.server_config.inbound_tcp_ports?.length) {
    form.server_config.inbound_udp_ports = [...form.server_config.inbound_tcp_ports]
  }
  if (!form.server_config.tcp_udp) {
    form.server_config.tcp_udp = 'both'
  }
  if (showXhttpDownloadSettings.value) {
    if (!form.server_config.download_tcp_udp) {
      form.server_config.download_tcp_udp = 'tcp'
    }
  }
  if (!form.categories) form.categories = []
  if (!form.transport) {
    form.transport = (inferTransportFromCategories(form.categories) || 'tcp') as ProxyTransport
  }
  if (!form.tls_layer && showTlsLayer.value) {
    form.tls_layer = defaultTlsLayerForProxy()
  }
  form.client_config = {
    core_configs: data.client_config?.core_configs?.length
      ? data.client_config.core_configs
      : [defaultSublinkCore()],
  }
  if (form.custom_path === '/random_auto') {
    form.custom_path = generateCustomPath()
  }
}

async function load() {
  const seq = ++loadSeq
  starterSeq++ // a fill-in answer still on its way is for the form that was here
  // the code editor focused for "insert template" goes with the form being reloaded
  activeInsertTarget.value = null
  if (quietReload && loaded.value) {
    quietReload = false
    try {
      const data = await proxyDetail(Number(recordId.value))
      if (seq !== loadSeq) return
      // the same fill-in as a full load (else the saved state differs from what a later open shows)
      applyLoaded(data)
      ensureClientCores()
      ensureXhttpDownloadDefaults()
      await markClean()
    } catch {
      // the saved proxy is already in the form; a failed refresh changes nothing
    }
    return
  }
  quietReload = false
  loaded.value = false
  loadFailed.value = false
  validation.value = null
  if (props.embedded) {
    // another proxy in the same sheet: nothing of the previous one stays (fields the empty form does not have too)
    const empty = defaultForm()
    for (const key of Object.keys(form)) if (!(key in empty)) delete (form as Record<string, unknown>)[key]
    Object.assign(form, empty)
  }
  try {
    // the lists (cached a few minutes) and the proxy (prefetched when its row was touched), together
    const [metaRes, fetched] = await Promise.all([proxyMeta(), !isNew.value && recordId.value ? proxyDetail(Number(recordId.value)) : Promise.resolve(null)])
    if (seq !== loadSeq) return
    meta.value = metaRes
    if (fetched) {
      applyLoaded(fetched)
      ensureClientCores()
      syncActiveClientCoreTab()
      if (clientCoreTabs.value.length) {
        focusClientConfig(0)
      }
      ensureXhttpDownloadDefaults()
    } else {
      applyDefaultSublinkFromMeta()
      ensureClientCores()
      autoDomainModes = [...(form.domain_modes ?? [])] // the form's own defaults: not the admin's
      starterApplied = starterState()
      starterAppliedCombo = ''
      starterNote.value = ''
      // the default combination's own templates, not a server inbound without a protocol
      await applyStarter('')
      if (seq !== loadSeq) return
      syncActiveClientCoreTab()
      if (clientCoreTabs.value.length) {
        focusClientConfig(0)
      }
    }
  } catch {
    if (seq === loadSeq) loadFailed.value = true
    return
  }
  if (seq !== loadSeq) return
  await markClean()
  loaded.value = true
}

async function runValidate() {
  const payload = { ...form, id: recordId.value ? Number(recordId.value) : undefined }
  validation.value = recordId.value
    ? await customProxiesApi.validateById(Number(recordId.value), payload)
    : await customProxiesApi.validate(payload)
  if (validation.value && !validation.value.ok) {
    toast.add({
      severity: 'error',
      summary: t('common.validationFailed'),
      detail: validationToastDetail(validation.value),
      life: 8000,
    })
  } else if (validation.value?.warnings?.length) {
    toast.add({
      severity: 'warn',
      summary: t('validation.warnings'),
      detail: validationToastDetail(validation.value),
      life: 8000,
    })
  }
}

function effectiveServerInboundTemplate(): string {
  const tpl = form.server_config?.inbound_template ?? ''
  if (isBuiltin.value && !form.server_override) {
    return builtinServerConfig().inbound_template ?? tpl
  }
  return tpl
}

function effectiveClientOutboundTemplate(globalIndex: number, core: string): string {
  const cc = clientCoreAt(globalIndex)
  const tpl = cc.outbounds_template ?? ''
  if (isBuiltin.value && !clientCoreOverridden(core)) {
    const builtin = builtinClientCore(globalIndex, core)
    return builtin?.outbounds_template ?? tpl
  }
  return tpl
}

async function runProxyPreview(
  side: 'server' | 'client',
  core: string,
  template: string,
  requireUser: boolean,
  params: Record<string, unknown>,
) {
  previewDialogVisible.value = true
  previewLoading.value = true
  previewResult.value = null
  try {
    previewResult.value = await customProxiesApi.preview({
      ...params,
      proxy: { ...form, id: recordId.value ? Number(recordId.value) : undefined },
      proxy_id: recordId.value ? Number(recordId.value) : undefined,
      side,
      core,
      template,
      require_user: requireUser,
    })
  } catch {
    previewResult.value = {
      ok: false,
      rendered: '',
      error: t('editor.previewFailed'),
    }
  } finally {
    previewLoading.value = false
  }
}

function onServerPreview(params: Record<string, unknown>) {
  void runProxyPreview(
    'server',
    form.server_config?.core ?? '',
    effectiveServerInboundTemplate(),
    false,
    params,
  )
}

function onClientPreview(globalIndex: number, core: string, params: Record<string, unknown>) {
  void runProxyPreview(
    'client',
    core,
    effectiveClientOutboundTemplate(globalIndex, core),
    true,
    params,
  )
}

function resetServerFromBuiltin() {
  if (form.builtin_server_config) {
    form.server_config = {
      ...form.server_config,
      inbound_template: form.builtin_server_config,
    }
  }
}

function resetClientFromBuiltin() {
  const client = form.builtin_client_config as { core_configs?: ClientCoreConfig[] } | undefined
  if (client && typeof client === 'object') {
    form.client_config = {
      core_configs: client.core_configs?.length ? client.core_configs : [defaultSublinkCore()],
    }
    ensureClientCores()
    syncActiveClientCoreTab()
    if (clientCoreTabs.value.length) {
      focusClientConfig(0)
    }
  }
}

function onServerOverrideToggle(value: boolean) {
  if (!value) resetServerFromBuiltin()
  else if (!form.server_config?.inbound_template?.trim()) resetServerFromBuiltin()
  form.server_override = value
}

function onClientOverrideToggle(value: boolean) {
  if (!value) resetClientFromBuiltin()
  else if (!form.client_config?.core_configs?.length) resetClientFromBuiltin()
  form.client_override = value
}

function buildBuiltinPatch(): Partial<CustomProxy> {
  ensureBuiltinState()
  const patch: Partial<CustomProxy> = {
    name: form.name,
    enable: form.enable,
    categories: form.categories,
    // Full map so cleared overrides are sent as absent and cleared server-side.
    builtin_overrides: { ...(form.builtin_overrides ?? {}) },
    server_override: isFieldOverridden('server_config'),
  }
  if (isFieldOverridden('custom_path')) patch.custom_path = form.custom_path
  if (isFieldOverridden('domain_modes')) patch.domain_modes = form.domain_modes
  if (isFieldOverridden('download_domain_modes')) patch.download_domain_modes = form.download_domain_modes
  if (isFieldOverridden('tls_layer')) patch.tls_layer = form.tls_layer
  if (isFieldOverridden('download_tls_layer')) patch.download_tls_layer = form.download_tls_layer
  if (isFieldOverridden('l7_reverse_proto')) patch.l7_reverse_proto = form.l7_reverse_proto
  if (isFieldOverridden('server_config')) {
    patch.server_config = form.server_config
  } else if (isFieldOverridden('server_inbound_tcp_ports') || isFieldOverridden('server_inbound_udp_ports')) {
    patch.server_config = {
      inbound_tcp_ports: [...(form.server_config?.inbound_tcp_ports ?? [])],
      inbound_udp_ports: [...(form.server_config?.inbound_udp_ports ?? [])],
    }
  }
  // Always send client cores with explicit override flags so revert clears the badge.
  const clientConfigs = (form.client_config?.core_configs ?? []).map((cc) => ({
    ...cc,
    override: clientCoreOverridden(cc.core),
  }))
  patch.client_config = { core_configs: clientConfigs }
  patch.client_override = clientConfigs.some((cc) => cc.override)
  return patch
}

async function duplicateBuiltin() {
  if (!recordId.value || duplicating.value) return
  // the copy is made of the saved proxy: unsaved changes here would be lost, so ask first
  if (dirty.value && !(await discardConfirm(t('proxy.discardMessage')))) return
  duplicating.value = true
  let copy
  try {
    copy = await customProxiesApi.duplicate(Number(recordId.value))
  } catch (err) {
    toast.add({ severity: 'error', summary: t('common.saveFailed'), detail: apiErrorMessage(err), life: 6000 })
    return
  } finally {
    duplicating.value = false
  }
  toast.add({ severity: 'success', summary: t('common.duplicate'), life: 3000 })
  emit('changed')
  if (props.embedded) emit('open', Number(copy.id), false)
  else await router.push({ name: 'custom-proxy-edit', params: { id: String(copy.id) } })
}

async function save() {
  if (saving.value || !loaded.value) return
  // The name is the label of every link of this proxy: a nameless one makes a link that says nothing
  if (!isBuiltin.value && !form.name?.trim()) {
    toast.add({ severity: 'warn', summary: t('proxy.nameRequired'), life: 5000 })
    return
  }
  // busy from the first moment (the check included): a second Save or Ctrl+S waits
  saving.value = true
  try {
    await saveNow()
  } finally {
    saving.value = false
  }
}
async function saveNow() {
  // a fill-in still on its way first (saving the old templates with the new protocol was the bug), then none after
  if (starterPending) await starterPending
  // not for a no-inbound proxy: it has no protocol, transport or server core fields, only client templates of its own
  if (isNew.value && !isNoInbound.value && STARTER_CORES.includes(form.server_config?.core ?? '') && starterAppliedCombo && starterAppliedCombo !== starterCombo() && starterAppliedTemplates === templatesState()) {
    // the templates are another combination's (none for the one picked): they would show as that one
    if (!window.confirm(t('proxy.starterMismatch', { combo: starterAppliedCombo, picked: starterCombo() }))) return
  }
  // A tag-only override does not touch the rendered body.
  const needsBodyValidation =
    !isBuiltin.value
    || Object.entries(form.builtin_overrides ?? {}).some(([key, on]) => on && key !== 'name')
  if (needsBodyValidation) {
    ensureClientCores()
    try {
      await runValidate()
    } catch (err) {
      // the check itself failed: no result to show (an older one would read as this one's)
      validation.value = null
      toast.add({ severity: 'error', summary: t('common.validationFailed'), detail: apiErrorMessage(err), life: 6000 })
      return
    }
    if (validation.value && !validation.value.ok) {
      return
    }
  }
  try {
    const payload = isBuiltin.value ? buildBuiltinPatch() : { ...form }
    if (isBlockedByParent(form)) {
      payload.enable = false
    }
    if (isNew.value) {
      const created = await customProxiesApi.create(payload as CustomProxy)
      toast.add({ severity: 'success', summary: t('common.saved'), life: 3000 })
      await markClean()
      emit('changed')
      // the new id reloads the form: in place (the same proxy, now saved)
      quietReload = true
      if (props.embedded) emit('open', Number(created.id), true)
      else await router.replace({ name: 'custom-proxy-edit', params: { id: created.id } })
    } else {
      const updated = await customProxiesApi.update(Number(recordId.value), payload)
      Object.assign(form, updated)
      await markClean()
      toast.add({ severity: 'success', summary: t('common.saved'), life: 3000 })
      emit('changed')
    }
  } catch (err) {
    // e.g. a custom path or port already used by another proxy (HTTP 400)
    toast.add({ severity: 'error', summary: t('common.saveFailed'), detail: apiErrorMessage(err), life: 6000 })
  }
}

watch(
  () => form.categories,
  () => {
    ensureXhttpDownloadDefaults()
  },
  { deep: true },
)

watch(
  () => form.download_domain_modes,
  (modes) => {
    if (domainModesEditable('download_domain_modes') && !transportTlsSupportsReality('xhttp', form.download_tls_layer) && (modes ?? []).some((m) => isRealityDomainMode(m))) {
      form.download_domain_modes = withoutReality(modes)
    }
  },
  { deep: true },
)

watch(
  () => [form.transport, form.categories, form.l7_reverse_proto] as const,
  () => {
    if (!isCdnCapableTransport(form.transport)) {
      if (domainModesEditable('domain_modes') && form.domain_modes?.includes('cdn')) {
        form.domain_modes = form.domain_modes.filter((mode) => mode !== 'cdn')
      }
      if (domainModesEditable('download_domain_modes') && form.download_domain_modes?.includes('cdn')) {
        form.download_domain_modes = form.download_domain_modes.filter((mode) => mode !== 'cdn')
      }
    }
    if (domainModesEditable('domain_modes') && !transportTlsSupportsReality(form.transport, form.tls_layer)) {
      const next = withoutReality(form.domain_modes)
      if (!sameModes(form.domain_modes, next)) form.domain_modes = next
    }
    ensureXhttpDownloadDefaults()
  },
  { deep: true },
)

watch(
  () => form.domain_modes,
  (modes) => {
    if (domainModesEditable('domain_modes') && !transportTlsSupportsReality(form.transport, form.tls_layer) && (modes ?? []).some((m) => isRealityDomainMode(m))) {
      form.domain_modes = withoutReality(modes)
    }
    ensureXhttpDownloadDefaults()
  },
  { deep: true },
)

watch(
  () => form.client_config?.core_configs?.length ?? 0,
  (count) => {
    syncActiveClientCoreTab()
    if (count > 0 && activeClientIndex.value >= count) {
      activeClientIndex.value = count - 1
    }
  },
)

watch(clientCoreTabs, () => {
  syncActiveClientCoreTab()
})

watch(activeClientCoreTab, (core) => {
  activeInsertTarget.value = null
  void settleIfClean()
  if (!core || !expandedClientPanel.value) return
  const idx = Number(expandedClientPanel.value)
  if (Number.isNaN(idx)) return
  const cc = form.client_config?.core_configs?.[idx]
  if (cc?.core !== core) {
    const items = clientConfigsForCore(core)
    expandedClientPanel.value = items.length ? String(items[0]!.globalIndex) : null
    if (items.length) activeClientIndex.value = items[0]!.globalIndex
  }
})

watch(isNoInbound, (noInbound) => {
  if (noInbound && activeTab.value === '1') activeTab.value = '0'
})

watch(activeTab, (tab) => {
  // the tabs are lazy: the code editor that was focused is gone with its tab; a template picked now goes to the
  // shown tab's own fields (onInsertTemplate's fallback) until an editor there is focused
  activeInsertTarget.value = null
  // a tab built now may normalize its fields: not the user's change
  void settleIfClean()
  if (tab === '2') {
    syncActiveClientCoreTab()
    if (expandedClientPanel.value == null && clientCoreTabs.value.length) {
      focusClientConfig(Math.min(activeClientIndex.value, (form.client_config?.core_configs?.length ?? 1) - 1))
    }
  }
})

watch(
  () => props.id,
  () => {
    void load()
  },
  { immediate: true },
)

defineExpose({
  form,
  isNew,
  isBuiltin,
  isCommonProxy,
  isCustomizedBuiltin,
  loaded,
  saving,
  duplicating,
  dirty,
  recordId,
  canImport: computed(() => !structureLocked.value || Boolean(form.server_override || form.client_override)),
  save,
  duplicate: duplicateBuiltin,
  runValidate: () => runValidate().catch((err) => toast.add({ severity: 'error', summary: t('common.validationFailed'), detail: apiErrorMessage(err), life: 6000 })),
  runImport,
  openExport: () => (exportDialogVisible.value = true),
  openExample: () => (exampleDialogVisible.value = true),
})

onMounted(() => {
  ensureClientCores()
})
onBeforeUnmount(() => {
  window.clearTimeout(dirtyTimer)
  for (const timer of foldTimers.values()) window.clearTimeout(timer)
  tabsObserver?.disconnect()
})
</script>

<style scoped>
/* ====================== the redesigned editor (iOS Settings style) ====================== */
.pxe {
  --pxe-ease: cubic-bezier(0.2, 0.8, 0.2, 1);
  container-type: inline-size;
  display: flex;
  flex-direction: column;
  gap: 1rem;
}
/* the hero card */
.pxe-hero {
  --pxe-accent: var(--p-primary-color);
  display: flex;
  align-items: center;
  gap: 0.9rem;
  padding: 1rem 1.05rem;
  border-radius: 20px;
  background:
    radial-gradient(120% 140% at 0% 0%, color-mix(in srgb, var(--pxe-accent) 16%, transparent), transparent 60%),
    var(--p-content-background);
  border: 1px solid color-mix(in srgb, var(--p-content-border-color) 70%, transparent);
  box-shadow: 0 6px 22px -14px color-mix(in srgb, var(--pxe-accent) 70%, transparent);
  animation: pxe-rise 0.4s var(--pxe-ease) both;
}
.pxe-hero__tile {
  flex: none;
  display: grid;
  place-items: center;
  width: 3.1rem;
  height: 3.1rem;
  border-radius: 14px;
  color: #fff;
  background: linear-gradient(160deg, color-mix(in srgb, var(--pxe-accent) 75%, #fff), var(--pxe-accent) 72%);
  box-shadow:
    inset 0 0.5px 0 rgb(255 255 255 / 35%),
    0 6px 14px -6px color-mix(in srgb, var(--pxe-accent) 75%, transparent);
}
.pxe-hero__text {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 0.2rem;
}
.pxe-hero__name {
  font-size: 1.12rem;
  font-weight: 700;
  letter-spacing: -0.015em;
  color: var(--p-text-color);
  overflow-wrap: anywhere;
}
.pxe-hero__slug {
  align-self: flex-start;
  max-width: 100%;
  font-family: ui-monospace, 'SF Mono', SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 0.76rem;
  color: var(--p-text-muted-color);
  overflow-wrap: anywhere;
  unicode-bidi: isolate;
}
.pxe-hero__chips {
  display: flex;
  flex-wrap: wrap;
  gap: 0.3rem;
  margin-top: 0.2rem;
}
.pxe-hero__switch {
  flex: none;
  align-self: center;
}
.pxe-chip {
  --pxe-chip: var(--p-primary-color);
  display: inline-flex;
  align-items: center;
  height: 1.35rem;
  padding-inline: 0.55rem;
  border-radius: 999px;
  font-size: 0.72rem;
  font-weight: 600;
  white-space: nowrap;
  color: color-mix(in srgb, var(--pxe-chip) 82%, var(--p-text-color));
  background: color-mix(in srgb, var(--pxe-chip) 14%, transparent);
}
.pxe-chip--plain {
  --pxe-chip: var(--p-text-muted-color);
}

/* the notes under it */
.pxe-note {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.55rem;
  padding: 0.7rem 0.9rem;
  border-radius: 14px;
  font-size: 0.84rem;
  line-height: 1.4;
  color: color-mix(in srgb, var(--p-primary-color) 75%, var(--p-text-color));
  background: color-mix(in srgb, var(--p-primary-color) 9%, transparent);
}
.pxe-note > span {
  flex: 1;
  min-width: 12rem;
}
.pxe-note--warn {
  color: color-mix(in srgb, #ff9f0a 60%, var(--p-text-color));
  background: color-mix(in srgb, #ff9f0a 12%, transparent);
}
.pxe-note__btn {
  height: 2rem;
  padding-inline: 0.85rem;
  border: 0;
  border-radius: 999px;
  font: inherit;
  font-size: 0.82rem;
  font-weight: 600;
  color: #fff;
  background: #ff9f0a;
  cursor: pointer;
}

/* the tabs: an iOS segmented control */
.pxe-tabs {
  position: relative;
  display: flex;
  padding: 3px;
  border-radius: 13px;
  background: color-mix(in srgb, var(--p-text-color) 7%, transparent);
}
.pxe-tabs__thumb {
  position: absolute;
  top: 3px;
  bottom: 3px;
  left: 0;
  border-radius: 10px;
  background: var(--p-content-background);
  box-shadow:
    0 3px 8px rgb(0 0 0 / 12%),
    0 0 0 0.5px rgb(0 0 0 / 4%);
  transition:
    transform 0.4s cubic-bezier(0.3, 1.25, 0.45, 1),
    width 0.4s cubic-bezier(0.3, 1.25, 0.45, 1),
    opacity 0.2s ease;
}
.pxe-tabs__opt {
  position: relative;
  flex: 1;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 0.4rem;
  height: 2.3rem;
  border: 0;
  border-radius: 10px;
  font: inherit;
  font-size: 0.9rem;
  font-weight: 600;
  color: var(--p-text-muted-color);
  background: transparent;
  cursor: pointer;
  transition: color 0.25s ease;
}
.pxe-tabs__opt.is-active {
  color: var(--p-text-color);
}
.pxe-tabs__opt:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: -2px;
}

/* the panels and the side panel */
.pxe-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 1rem;
  align-items: start;
}
@container (min-width: 1000px) {
  .pxe-layout {
    grid-template-columns: minmax(0, 1fr) 19rem;
  }
}
.pxe-main {
  min-width: 0;
  overflow-x: clip;
}
.pxe-panel {
  display: flex;
  flex-direction: column;
  gap: 1.25rem;
}
.pxe-rows {
  display: contents;
}
.pxe-rows.builtin-locked {
  display: block;
}
.pxe-inline {
  display: flex;
  align-items: center;
  gap: 0.45rem;
}
.pxe-icon-btn {
  flex: none;
  display: grid;
  place-items: center;
  width: 2.5rem;
  height: 2.5rem;
  border: 0;
  border-radius: 12px;
  color: var(--p-primary-color);
  background: color-mix(in srgb, var(--p-primary-color) 10%, transparent);
  cursor: pointer;
  transition: transform 0.3s cubic-bezier(0.34, 1.56, 0.64, 1);
}
.pxe-icon-btn:active {
  transform: rotate(-90deg) scale(0.92);
}
.pxe-auto {
  margin: 0;
  font-size: 0.84rem;
  color: var(--p-text-muted-color);
}
.pxe-empty {
  padding: 1rem;
}
.pxe-editor {
  padding: 0.75rem;
}

/* pill buttons (add a client, delete a config) */
.pxe-pill-btn {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  height: 1.9rem;
  padding-inline: 0.7rem 0.8rem;
  border: 0;
  border-radius: 999px;
  font: inherit;
  font-size: 0.8rem;
  font-weight: 600;
  color: var(--p-primary-color);
  background: color-mix(in srgb, var(--p-primary-color) 10%, transparent);
  cursor: pointer;
  transition: transform 0.25s cubic-bezier(0.34, 1.56, 0.64, 1);
}
.pxe-pill-btn:active {
  transform: scale(0.95);
}
.pxe-pill-btn--danger {
  color: #ff3b30;
  background: color-mix(in srgb, #ff3b30 10%, transparent);
}

/* the client cores and their configs */
.pxe-clients {
  display: flex;
  flex-direction: column;
}
.pxe-cores {
  display: flex;
  gap: 0.4rem;
  padding: 0.75rem 0.8rem;
  overflow-x: auto;
  scrollbar-width: none;
  border-bottom: 1px solid color-mix(in srgb, var(--p-content-border-color) 65%, transparent);
}
.pxe-cores::-webkit-scrollbar {
  display: none;
}
.pxe-core {
  --pxe-chip: var(--p-primary-color);
  flex: none;
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  height: 2rem;
  padding-inline: 0.7rem;
  border: 0;
  border-radius: 999px;
  font: inherit;
  font-size: 0.82rem;
  font-weight: 600;
  color: var(--p-text-color);
  background: color-mix(in srgb, var(--p-text-color) 6%, transparent);
  cursor: pointer;
  transition:
    background-color 0.25s ease,
    color 0.25s ease;
}
.pxe-core__dot {
  width: 0.55rem;
  height: 0.55rem;
  border-radius: 50%;
  background: var(--pxe-chip);
}
.pxe-core__count {
  font-size: 0.72rem;
  font-variant-numeric: tabular-nums;
  opacity: 0.7;
}
.pxe-core.is-active {
  color: color-mix(in srgb, var(--pxe-chip) 85%, var(--p-text-color));
  background: color-mix(in srgb, var(--pxe-chip) 15%, transparent);
  box-shadow: inset 0 0 0 1px color-mix(in srgb, var(--pxe-chip) 35%, transparent);
}
.pxe-configs {
  display: flex;
  flex-direction: column;
}
.pxe-config + .pxe-config {
  border-top: 1px solid color-mix(in srgb, var(--p-content-border-color) 65%, transparent);
}
.pxe-config__head {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  width: 100%;
  padding: 0.8rem 0.95rem;
  border: 0;
  font: inherit;
  text-align: start;
  color: var(--p-text-color);
  background: transparent;
  cursor: pointer;
}
.pxe-config__head:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: -3px;
}
.pxe-config__tile {
  flex: none;
  display: grid;
  place-items: center;
  width: 1.9rem;
  height: 1.9rem;
  border-radius: 9px;
  color: #fff;
  background: linear-gradient(160deg, color-mix(in srgb, var(--pxe-chip) 75%, #fff), var(--pxe-chip) 72%);
}
.pxe-config__title {
  flex: 1;
  min-width: 0;
  font-weight: 600;
  overflow-wrap: anywhere;
}
.pxe-config__chev {
  flex: none;
  color: var(--p-text-muted-color);
  transition: transform 0.35s var(--pxe-ease);
}
.pxe-config.is-open .pxe-config__chev {
  transform: rotate(180deg);
}
/* opens and closes smoothly: its height animates (toggleClientConfig measures it) */
.pxe-config__body {
  height: 0;
  overflow: hidden;
  transition: height 0.38s var(--pxe-ease);
}
.pxe-config.is-open .pxe-config__body {
  height: auto;
}
.pxe-config__content {
  border-top: 1px solid color-mix(in srgb, var(--p-content-border-color) 65%, transparent);
  animation: pxe-fade 0.3s ease both;
}
.pxe-config__foot {
  display: flex;
  justify-content: flex-end;
  padding: 0 0.95rem 0.85rem;
}
.pxe-add {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  padding: 0.8rem 0.95rem;
  border: 0;
  border-top: 1px solid color-mix(in srgb, var(--p-content-border-color) 65%, transparent);
  font: inherit;
  font-size: 0.9rem;
  font-weight: 600;
  color: var(--p-primary-color);
  background: transparent;
  cursor: pointer;
}

/* a core in a select (its list and the chosen one): its colour dot before its name */
.pxe-core-opt {
  display: inline-flex;
  align-items: center;
  gap: 0.55rem;
}
.pxe-core-opt__dot {
  flex: none;
  width: 0.6rem;
  height: 0.6rem;
  border-radius: 50%;
}

/* the on / off switches: green, like the lists */
.pxe-switch {
  --p-toggleswitch-checked-background: #34c759;
  --p-toggleswitch-checked-hover-background: #2fb551;
  --p-toggleswitch-checked-border-color: #34c759;
  --p-toggleswitch-checked-hover-border-color: #2fb551;
  --p-toggleswitch-handle-checked-background: #fff;
  --p-toggleswitch-handle-checked-hover-background: #fff;
}

/* a tab change: the new tab slides in from where it sits (mirrored in RTL) */
.pxe-tab-fwd-enter-active,
.pxe-tab-back-enter-active,
.pxe-tab-fwd-leave-active,
.pxe-tab-back-leave-active {
  transition:
    opacity 0.22s ease,
    transform 0.3s var(--pxe-ease);
}
.pxe-tab-fwd-enter-from,
.pxe-tab-back-leave-to {
  opacity: 0;
  transform: translateX(calc(24px * var(--layout-dir-sign, 1)));
}
.pxe-tab-fwd-leave-to,
.pxe-tab-back-enter-from {
  opacity: 0;
  transform: translateX(calc(-24px * var(--layout-dir-sign, 1)));
}
@keyframes pxe-rise {
  from {
    opacity: 0;
    transform: translateY(8px) scale(0.99);
  }
}
@keyframes pxe-fade {
  from {
    opacity: 0;
  }
}
@media (prefers-reduced-motion: reduce) {
  .pxe-hero,
  .pxe-config__content {
    animation: none;
  }
  .pxe-tabs__thumb,
  .pxe-config__body,
  .pxe-config__chev,
  .pxe-tab-fwd-enter-active,
  .pxe-tab-back-enter-active,
  .pxe-tab-fwd-leave-active,
  .pxe-tab-back-leave-active {
    transition: none;
  }
}

/* the placeholder while the proxy loads (or the sheet glides in): tabs and a card of fields */
.pxe-skel {
  display: flex;
  flex-direction: column;
  gap: 1rem;
}
.pxe-skel__tabs,
.pxe-skel__row {
  display: block;
  border-radius: 10px;
  background: linear-gradient(
    90deg,
    color-mix(in srgb, var(--p-text-color) 6%, transparent) 25%,
    color-mix(in srgb, var(--p-text-color) 11%, transparent) 50%,
    color-mix(in srgb, var(--p-text-color) 6%, transparent) 75%
  );
  background-size: 300% 100%;
  animation: pxe-shimmer 1.4s ease-in-out infinite;
}
.pxe-skel__tabs {
  width: 60%;
  height: 2.4rem;
}
.pxe-skel__card {
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
  padding: 1.1rem;
  border-radius: 14px;
  border: 1px solid color-mix(in srgb, var(--p-content-border-color) 70%, transparent);
}
.pxe-skel__row {
  height: 2.3rem;
}
@keyframes pxe-shimmer {
  from {
    background-position: 100% 0;
  }
  to {
    background-position: 0 0;
  }
}
@media (prefers-reduced-motion: reduce) {
  .pxe-skel__tabs,
  .pxe-skel__row {
    animation: none;
  }
}
.builtin-locked {
  opacity: 0.72;
  pointer-events: none;
}
.client-section-active :deep(.p-panel-header) {
  border-inline-start: 3px solid var(--primary-color);
}
.panel-title-toggle {
  min-height: 1.5rem;
}
</style>
