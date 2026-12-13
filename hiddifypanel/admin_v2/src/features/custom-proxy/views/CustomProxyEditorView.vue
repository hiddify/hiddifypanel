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
  <Message v-if="isBuiltin" severity="info" :closable="false" class="mb-3">
    {{ t('proxy.builtinDefaultHint') }}
  </Message>

  <ValidationPanel :result="validation" />

  <div class="grid grid-cols-1 xl:grid-cols-[minmax(0,1fr)_19rem] gap-4 items-start">
    <div class="min-w-0">
      <!-- lazy: a tab's code editors are built when it is first shown (six Monaco editors at once made the editor
           slow to open, all of them hidden) -->
      <Tabs v-model:value="activeTab" lazy>
        <TabList>
          <Tab value="0">{{ t('proxy.tabGeneral') }}</Tab>
          <Tab v-if="!isNoInbound" value="1">{{ t('proxy.tabServer') }}</Tab>
          <Tab value="2">{{ t('proxy.tabClient') }}</Tab>
        </TabList>
        <TabPanels>
          <TabPanel value="0">
            <Panel :header="t('proxy.tabGeneral')">
              <HorizontalField :label="t('common.enabled')" input-id="proxy-enable">
                <ToggleSwitch
                  :key="enableSwitchEpoch"
                  id="proxy-enable"
                  :model-value="displayedEnable"
                  @update:model-value="onEnableToggle"
                />
              </HorizontalField>
              <HorizontalField
                v-if="!isNew && showCommonProxy"
                :label="t('proxy.isCommonProxy')"
                input-id="proxy-common"
                :hint="t('proxy.isCommonProxyHint')"
              >
                <ToggleSwitch id="proxy-common" :model-value="Boolean(form.is_common_proxy)" disabled />
              </HorizontalField>
              <Message v-if="blockedParent.length" severity="warn" :closable="false" class="mb-3">
                <div class="flex flex-wrap items-center justify-between gap-2">
                  <span>{{ t('proxy.needGlobalEnable', { names: blockedParent.map((item) => item.label).join(', ') }) }}</span>
                  <Button
                    v-if="meta?.parent_enable_settings_url"
                    size="small"
                    :label="t('proxy.goToSettings')"
                    @click="openParentSettings"
                  />
                </div>
              </Message>
              <HorizontalField :label="t('proxy.name')" input-id="proxy-name" :hint="nameHint">
                <InputGroup>
                  <InputGroupAddon><i class="pi pi-tag" /></InputGroupAddon>
                  <InputText id="proxy-name" :model-value="form.name" class="w-full" @update:model-value="onNameInput" @blur="onNameBlur" />
                  <InputGroupAddon v-if="isBuiltin">
                    <div class="flex items-center gap-1 whitespace-nowrap px-1">
                      <Checkbox
                        input-id="override-name"
                        :model-value="isFieldOverridden('name')"
                        binary
                        @update:model-value="setFieldOverride('name', $event)"
                      />
                      <label for="override-name" class="text-sm">{{ t('proxy.fieldOverride') }}</label>
                    </div>
                  </InputGroupAddon>
                  <Button
                    v-if="isBuiltin && isFieldOverridden('name')"
                    icon="pi pi-undo"
                    severity="secondary"
                    :aria-label="t('proxy.resetTagName')"
                    v-tooltip.top="t('proxy.resetTagName')"
                    @click="setFieldOverride('name', false)"
                  />
                </InputGroup>
              </HorizontalField>
              <HorizontalField v-if="showCustomPath" :label="t('proxy.customPath')" input-id="proxy-path" :hint="t('proxy.customPathAuto')">
                <InputGroup>
                  <InputGroupAddon><i class="pi pi-link" /></InputGroupAddon>
                  <InputText id="proxy-path" :model-value="form.custom_path" class="w-full" @update:model-value="onCustomPathInput" />
                  <Button icon="pi pi-refresh" severity="secondary" :aria-label="t('proxy.regeneratePath')" @click="regeneratePath" />
                  <InputGroupAddon v-if="isBuiltin">
                    <div class="flex items-center gap-1 whitespace-nowrap px-1">
                      <Checkbox
                        input-id="override-custom-path"
                        :model-value="isFieldOverridden('custom_path')"
                        binary
                        @update:model-value="setFieldOverride('custom_path', $event)"
                      />
                      <label for="override-custom-path" class="text-sm">{{ t('proxy.fieldOverride') }}</label>
                    </div>
                  </InputGroupAddon>
                </InputGroup>
              </HorizontalField>
              <HorizontalField :label="t('proxy.slug')" input-id="proxy-slug">
                <InputGroup>
                  <InputGroupAddon><i class="pi pi-tag" /></InputGroupAddon>
                  <InputText id="proxy-slug" v-model="form.slug" :readonly="structureLocked" />
                </InputGroup>
              </HorizontalField>
              <HorizontalField :label="t('proxy.categories')" input-id="proxy-categories" :hint="t('proxy.categoriesHint')">
                <ProxyCategoriesMultiSelect
                  id="proxy-categories"
                  v-model="form.categories!"
                  :suggested-categories="meta?.suggested_categories ?? []"
                />
              </HorizontalField>

              <div :class="{ 'builtin-locked': structureLocked }">
                <HorizontalField v-if="!isNoInbound" :label="t('proxy.protocol')" input-id="proxy-proto">
                  <Select
                    id="proxy-proto"
                    v-model="form.proto"
                    :options="protoOptions"
                    option-label="label"
                    option-value="value"
                    class="w-full"
                    @change="onLinkSettingsChange"
                  />
                </HorizontalField>
                <HorizontalField v-if="!isNoInbound" :label="t('proxy.transport')" input-id="proxy-transport">
                  <Select
                    id="proxy-transport"
                    v-model="form.transport"
                    :options="transportOptions"
                    option-label="label"
                    option-value="value"
                    class="w-full"
                    @change="onLinkSettingsChange"
                  />
                </HorizontalField>
                <HorizontalField v-if="showTlsLayer" :label="t('proxy.tlsLayer')" input-id="proxy-tls-layer">
                  <InputGroup class="w-full">
                    <Select
                      id="proxy-tls-layer"
                      v-model="form.tls_layer"
                      :options="tlsLayerOptions"
                      option-label="label"
                      option-value="value"
                      class="flex-1 min-w-0"
                      :disabled="isBuiltin && !isFieldOverridden('tls_layer')"
                      @change="onTlsLayerChange"
                    />
                    <InputGroupAddon v-if="isBuiltin">
                      <div class="flex items-center gap-1 whitespace-nowrap px-1">
                        <Checkbox
                          input-id="override-tls-layer"
                          :model-value="isFieldOverridden('tls_layer')"
                          binary
                          @update:model-value="setFieldOverride('tls_layer', $event)"
                        />
                        <label for="override-tls-layer" class="text-sm">{{ t('proxy.fieldOverride') }}</label>
                      </div>
                    </InputGroupAddon>
                  </InputGroup>
                </HorizontalField>
                <HorizontalField
                  v-if="showTlsLayer && showXhttpDownloadSettings"
                  :label="t('proxy.downloadTlsLayer')"
                  input-id="proxy-download-tls-layer"
                >
                  <InputGroup class="w-full">
                    <Select
                      id="proxy-download-tls-layer"
                      v-model="form.download_tls_layer"
                      :options="tlsLayerOptions"
                      option-label="label"
                      option-value="value"
                      class="flex-1 min-w-0"
                      :disabled="isBuiltin && !isFieldOverridden('download_tls_layer')"
                      @change="onDownloadTlsLayerChange"
                    />
                    <InputGroupAddon v-if="isBuiltin">
                      <div class="flex items-center gap-1 whitespace-nowrap px-1">
                        <Checkbox
                          input-id="override-download-tls-layer"
                          :model-value="isFieldOverridden('download_tls_layer')"
                          binary
                          @update:model-value="setFieldOverride('download_tls_layer', $event)"
                        />
                        <label for="override-download-tls-layer" class="text-sm">{{ t('proxy.fieldOverride') }}</label>
                      </div>
                    </InputGroupAddon>
                  </InputGroup>
                </HorizontalField>
              </div>
            </Panel>

            <Panel :header="t('proxy.linkSettings')" class="mt-3">
              <div :class="{ 'builtin-locked': structureLocked }">
                <HorizontalField :label="t('proxy.mode')" input-id="proxy-mode">
                  <Select
                    id="proxy-mode"
                    v-model="form.mode"
                    :options="modeOptions"
                    option-label="label"
                    option-value="value"
                    class="w-full"
                    @change="onModeChange"
                  />
                </HorizontalField>
                <HorizontalField v-if="showL7Proto" :label="t('proxy.l7ReverseProto')" input-id="proxy-l7-reverse-proto">
                  <Select
                    id="proxy-l7-reverse-proto"
                    v-model="form.l7_reverse_proto"
                    :options="l7ReverseProtoOptions"
                    option-label="label"
                    option-value="value"
                    class="w-full"
                    @change="onL7ReverseProtoChange"
                  />
                </HorizontalField>
                
              </div>
              <HorizontalField v-if="showStaticPorts" :label="t('proxy.inboundTcpPorts')" input-id="proxy-tcp-ports" :hint="t('proxy.inboundTcpPortsHint')">
                <InputGroup>
                  <InputGroupAddon><i class="pi pi-hashtag" /></InputGroupAddon>
                  <InputText id="proxy-tcp-ports" v-model="tcpPortsText" class="w-full" placeholder="2080,2081" :disabled="portFieldLocked('server_inbound_tcp_ports')" />
                  <InputGroupAddon v-if="isBuiltin">
                    <div class="flex items-center gap-1 whitespace-nowrap px-1">
                      <Checkbox
                        input-id="override-tcp-ports"
                        :model-value="isFieldOverridden('server_inbound_tcp_ports')"
                        binary
                        @update:model-value="setFieldOverride('server_inbound_tcp_ports', $event)"
                      />
                      <label for="override-tcp-ports" class="text-sm">{{ t('proxy.fieldOverride') }}</label>
                    </div>
                  </InputGroupAddon>
                </InputGroup>
              </HorizontalField>
              <HorizontalField v-if="showStaticPorts" :label="t('proxy.inboundUdpPorts')" input-id="proxy-udp-ports" :hint="t('proxy.inboundUdpPortsHint')">
                <InputGroup>
                  <InputGroupAddon><i class="pi pi-hashtag" /></InputGroupAddon>
                  <InputText id="proxy-udp-ports" v-model="udpPortsText" class="w-full" placeholder="2080,2081" :disabled="portFieldLocked('server_inbound_udp_ports')" />
                  <InputGroupAddon v-if="isBuiltin">
                    <div class="flex items-center gap-1 whitespace-nowrap px-1">
                      <Checkbox
                        input-id="override-udp-ports"
                        :model-value="isFieldOverridden('server_inbound_udp_ports')"
                        binary
                        @update:model-value="setFieldOverride('server_inbound_udp_ports', $event)"
                      />
                      <label for="override-udp-ports" class="text-sm">{{ t('proxy.fieldOverride') }}</label>
                    </div>
                  </InputGroupAddon>
                </InputGroup>
              </HorizontalField>
              <HorizontalField v-if="showAutoPortsHint" :label="t('proxy.inboundPort')" input-id="proxy-auto-ports">
                <Message severity="info" :closable="false" class="w-full m-0">
                  {{ t('proxy.inboundPortAutoCalculated') }}
                </Message>
              </HorizontalField>
              <HorizontalField
                v-if="showTcpUdp"
                :label="showXhttpDownloadSettings ? t('proxy.uploadTcpUdp') : t('proxy.tcpUdp')"
                input-id="proxy-tcp-udp"
                :hint="t('proxy.tcpUdpHint')"
              >
                <Select
                  id="proxy-tcp-udp"
                  v-model="form.server_config.tcp_udp"
                  :options="tcpUdpOptions"
                  option-label="label"
                  option-value="value"
                  class="w-full"
                  :disabled="isBuiltin"
                />
              </HorizontalField>
              <HorizontalField
                v-if="showTcpUdp && showXhttpDownloadSettings"
                :label="t('proxy.downloadTcpUdp')"
                input-id="proxy-download-tcp-udp"
                :hint="t('proxy.tcpUdpHint')"
              >
                <Select
                  id="proxy-download-tcp-udp"
                  v-model="form.server_config.download_tcp_udp"
                  :options="tcpUdpOptions"
                  option-label="label"
                  option-value="value"
                  class="w-full"
                  :disabled="isBuiltin"
                />
              </HorizontalField>
              <HorizontalField v-if="showDomains && showDomainModes" :label="t('proxy.domainModes')" input-id="proxy-modes">
                <InputGroup class="w-full">
                  <MultiSelect
                    id="proxy-modes"
                    v-model="form.domain_modes"
                    :options="domainModeSelectOptions"
                    option-label="label"
                    option-value="value"
                    display="chip"
                    class="flex-1 min-w-0"
                    :disabled="isBuiltin && !isFieldOverridden('domain_modes')"
                  />
                  <InputGroupAddon v-if="isBuiltin">
                    <div class="flex items-center gap-1 whitespace-nowrap px-1">
                      <Checkbox
                        input-id="override-domain-modes"
                        :model-value="isFieldOverridden('domain_modes')"
                        binary
                        @update:model-value="setFieldOverride('domain_modes', $event)"
                      />
                      <label for="override-domain-modes" class="text-sm">{{ t('proxy.fieldOverride') }}</label>
                    </div>
                  </InputGroupAddon>
                </InputGroup>
              </HorizontalField>
              <HorizontalField
                v-if="showXhttpDownloadSettings"
                :label="t('proxy.downloadDomainModes')"
                input-id="proxy-download-domain-modes"
              >
                <InputGroup class="w-full">
                  <MultiSelect
                    id="proxy-download-domain-modes"
                    v-model="form.download_domain_modes"
                    :options="downloadDomainModeSelectOptions"
                    option-label="label"
                    option-value="value"
                    display="chip"
                    class="flex-1 min-w-0"
                    :disabled="isBuiltin && !isFieldOverridden('download_domain_modes')"
                  />
                  <InputGroupAddon v-if="isBuiltin">
                    <div class="flex items-center gap-1 whitespace-nowrap px-1">
                      <Checkbox
                        input-id="override-download-domain-modes"
                        :model-value="isFieldOverridden('download_domain_modes')"
                        binary
                        @update:model-value="setFieldOverride('download_domain_modes', $event)"
                      />
                      <label for="override-download-domain-modes" class="text-sm">{{ t('proxy.fieldOverride') }}</label>
                    </div>
                  </InputGroupAddon>
                </InputGroup>
              </HorizontalField>
            </Panel>
          </TabPanel>

          <TabPanel v-if="!isNoInbound" value="1">
            <div :class="{ 'builtin-locked': serverLocked }">
            <Panel :header="t('proxy.tabServer')">
              <HorizontalField :label="t('proxy.serverCore')" input-id="server-core">
                <Select id="server-core" v-model="form.server_config!.core" :options="meta?.server_cores ?? []" :option-label="coreName" class="w-full" />
              </HorizontalField>
              <HorizontalField v-if="showDirectPortAccess" :label="t('proxy.directPortAccess')" input-id="server-direct-port" :hint="t('proxy.directPortAccessHint')">
                <Checkbox id="server-direct-port" v-model="form.server_config!.direct_port_access" binary />
              </HorizontalField>
            </Panel>
            </div>
              <HorizontalField :label="t('proxy.inboundTemplate')">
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
              </HorizontalField>
          </TabPanel>

          <TabPanel value="2">
            <div class="flex flex-wrap justify-between items-center gap-2 mb-3">
              <span class="font-medium">{{ t('proxy.clientCoreConfigs') }}</span>
              <Button
                v-if="canEditClientStructure"
                icon="pi pi-plus"
                :label="t('proxy.addClient')"
                size="small"
                @click="openAddClientDialog"
              />
            </div>
            <Tabs v-if="clientCoreTabs.length" v-model:value="activeClientCoreTab" lazy>
              <TabList>
                <Tab v-for="core in clientCoreTabs" :key="core" :value="core">{{ core }}</Tab>
              </TabList>
              <TabPanels>
                <TabPanel v-for="core in clientCoreTabs" :key="`panel-${core}`" :value="core">
                  <Accordion
                    :value="expandedClientPanel"
                    @update:value="onClientAccordionChange"
                  >
                    <AccordionPanel
                      v-for="item in clientConfigsForCore(core)"
                      :key="item.globalIndex"
                      :value="String(item.globalIndex)"
                    >
                      <AccordionHeader>{{ clientConfigLabel(item.globalIndex) }}</AccordionHeader>
                      <AccordionContent>
                        <div class="flex flex-col gap-3 pt-2">
                          <div :class="{ 'builtin-locked': clientLocked }">
                            <HorizontalField :label="t('proxy.core')" :input-id="`cc-core-${item.globalIndex}`">
                              <Select
                                :id="`cc-core-${item.globalIndex}`"
                                v-model="item.config.core"
                                :options="clientCoreOptions"
                                class="w-full"
                                @update:model-value="onClientCoreChange(item.globalIndex, $event)"
                              />
                            </HorizontalField>
                            <HorizontalField :label="t('proxy.version')" :input-id="`cc-ver-${item.globalIndex}`">
                              <InputGroup>
                                <InputGroupAddon>≥</InputGroupAddon>
                                <InputText
                                  :id="`cc-ver-${item.globalIndex}`"
                                  v-model="item.config.version"
                                  placeholder="1.10.20"
                                />
                              </InputGroup>
                            </HorizontalField>
                          </div>
                          <HorizontalField :label="outboundsTemplateLabel(item.config.core)">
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
                          </HorizontalField>
                          <Button
                            v-if="canEditClientStructure && !item.config.is_builtin && (form.client_config!.core_configs?.length ?? 0) > 1"
                            icon="pi pi-trash"
                            :label="t('common.delete')"
                            text
                            severity="danger"
                            @click="removeCore(item.globalIndex)"
                          />
                        </div>
                      </AccordionContent>
                    </AccordionPanel>
                  </Accordion>
                  <Button
                    v-if="canEditClientStructure"
                    icon="pi pi-plus"
                    :label="t('proxy.addClientConfig')"
                    class="mt-3"
                    size="small"
                    text
                    @click="addClientConfigForCore(core)"
                  />
                </TabPanel>
              </TabPanels>
            </Tabs>
            <Message v-else severity="info" :closable="false">
              {{ t('proxy.noClientConfigs') }}
            </Message>
          </TabPanel>
        </TabPanels>
      </Tabs>
    </div>

    <TemplateSidePanel
      v-if="showTemplatePanel"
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
      />
    </HorizontalField>
    <!-- In the content, stuck to the bottom (as in the user form), not the dialog's footer -->
    <div class="dialog-actions flex flex-wrap items-center justify-end gap-2">
      <Button :label="t('common.cancel')" text @click="addClientDialogVisible = false" />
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
import { proxyDetail, proxyMeta } from '../proxy-cache'
import { coreName, protocolName } from '@/shared/utils/protocols'
import { useRoute, useRouter } from 'vue-router'
import { useI18n } from 'vue-i18n'
import { useToast } from 'primevue/usetoast'
import ParentEnableDialog from '@/features/custom-proxy/components/ParentEnableDialog.vue'
import { blockedParentEnables, isBlockedByParent, isEffectivelyEnabled, useParentEnablePrompt } from '@/features/custom-proxy/parent-enable'
import Tabs from 'primevue/tabs'
import TabList from 'primevue/tablist'
import Tab from 'primevue/tab'
import TabPanels from 'primevue/tabpanels'
import TabPanel from 'primevue/tabpanel'
import Accordion from 'primevue/accordion'
import AccordionPanel from 'primevue/accordionpanel'
import AccordionHeader from 'primevue/accordionheader'
import AccordionContent from 'primevue/accordioncontent'
import Dialog from 'primevue/dialog'
import Panel from 'primevue/panel'
import Button from 'primevue/button'
import InputText from 'primevue/inputtext'
import InputNumber from 'primevue/inputnumber'
import Select from 'primevue/select'
import MultiSelect from 'primevue/multiselect'
import Checkbox from 'primevue/checkbox'
import Message from 'primevue/message'
import ToggleSwitch from 'primevue/toggleswitch'
import InputGroup from 'primevue/inputgroup'
import InputGroupAddon from 'primevue/inputgroupaddon'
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
  proto: 'vless',
  transport: 'tcp',
  tls_layer: 'tls',
  l7_reverse_proto: 'h2',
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
  return `${core}${formatVersionLabel(cc.version)}`
}

function clientConfigLabel(index: number) {
  const cc = clientCoreAt(index)
  const ver = cc.version?.trim()
  if (ver) return `${cc.core} ≥ ${ver.replace(/^v/i, '')}`
  const sameCore = clientConfigsForCore(cc.core)
  if (sameCore.length > 1) {
    const pos = sameCore.findIndex((item) => item.globalIndex === index) + 1
    return `${cc.core} #${pos}`
  }
  return cc.core || t('proxy.clientConfigDefault')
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
  if (activeTab.value === '1') return form.server_config?.core ?? ''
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

function onModeChange() {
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

async function load() {
  const seq = ++loadSeq
  // the code editor focused for "insert template" goes with the form being reloaded
  activeInsertTarget.value = null
  if (quietReload && loaded.value) {
    quietReload = false
    try {
      const data = await proxyDetail(Number(recordId.value))
      if (seq !== loadSeq) return
      Object.assign(form, data)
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
      const data = fetched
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
      ensureClientCores()
      syncActiveClientCoreTab()
      if (clientCoreTabs.value.length) {
        focusClientConfig(0)
      }
      if (form.custom_path === '/random_auto') {
        form.custom_path = generateCustomPath()
      }
      ensureXhttpDownloadDefaults()
    } else {
      applyDefaultSublinkFromMeta()
      ensureClientCores()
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
onBeforeUnmount(() => window.clearTimeout(dirtyTimer))
</script>

<style scoped>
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
