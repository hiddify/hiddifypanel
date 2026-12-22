<template>
  <div class="users-page">
    <div class="users-head">
      <PageHeader :title="t('users.title')" :subtitle="t('users.subtitle')" />
      <div v-if="!readOnly" class="users-head__add">
        <Button
          icon="pi pi-user-plus"
          :label="t('users.add')"
          class="users-head__add-main"
          :disabled="state ? !state.can_add : true"
          v-tooltip.bottom="state && !state.can_add ? t('users.limitReached') : ''"
          @click="openAdd"
        />
        <Button
          icon="pi pi-angle-down"
          class="users-head__add-more"
          :aria-label="t('users.bulkCreate.menu')"
          aria-haspopup="menu"
          :disabled="state ? !state.can_add : true"
          @click="(e) => addMenu?.toggle(e)"
        />
        <Menu ref="addMenu" :model="addMenuItems" popup />
      </div>
    </div>

    <Message v-if="readOnly" severity="info" :closable="false" size="small" class="mb-3" icon="pi pi-lock">{{ t('users.readOnlyNode') }}</Message>

    <!-- Filters with counts: states and what needs attention -->
    <section v-if="state" class="users-filters" :aria-label="t('users.filtersLabel')">
      <template v-for="f in filters" :key="f.key">
      <button
        type="button"
        class="users-filter"
        :class="[`users-filter--${f.key}`, { 'users-filter--on': filter === f.key }]"
        :aria-pressed="filter === f.key"
        v-tooltip.bottom="t(`users.filter.${f.key}Hint`)"
        @click="filter = filter === f.key ? 'all' : f.key"
      >
        <i :class="f.icon" />
        <b>{{ formatCount(f.count) }}</b>
        <span>{{ t(`users.filter.${f.key}`) }}</span>
      </button>
      <!-- Right after "All" -->
      <TagFilter v-if="f.key === 'all'" v-model="pickedTags" :items="allRows" :pinned-count="pinnedCount" :note-count="noteCount" class="users-tagfilter" />
      </template>
    </section>

    <!-- Toolbar -->
    <section v-if="state" class="users-bar">
      <div class="users-bar__find">
        <IconField class="users-bar__search">
          <InputIcon class="pi pi-search" />
          <InputText v-model="query" :placeholder="t('users.search')" class="w-full" :aria-label="t('users.search')" />
          <InputIcon v-if="query" class="pi pi-times users-bar__clear" role="button" :aria-label="t('users.clearSearch')" @click="query = ''" />
        </IconField>
        <div class="users-refresh" :class="{ 'is-auto': autoRefresh > 0 }">
          <button type="button" class="users-refresh__now" :aria-label="t('users.refresh')" v-tooltip.bottom="t('users.refresh')" :disabled="refreshing" @click="refresh">
            <i class="pi pi-refresh" :class="{ 'pi-spin': refreshing }" />
          </button>
          <button type="button" class="users-refresh__every" :aria-label="t('users.autoRefresh')" v-tooltip.bottom="t('users.autoRefresh')" aria-haspopup="menu" @click="refreshMenu?.toggle($event)">
            <span>{{ autoRefreshLabel(autoRefresh) }}</span><i class="pi pi-angle-down" />
          </button>
          <Menu ref="refreshMenu" :model="refreshMenuItems" popup />
        </div>
      </div>
      <div class="users-bar__options">
        <label class="users-check"><Checkbox v-model="groupByOwner" binary /><span>{{ t('users.groupByOwner') }}</span></label>
        <label v-if="!readOnly" class="users-check"><ToggleSwitch v-model="inlineEdit" /><span>{{ t('users.inlineEdit') }}</span></label>
        <Select v-model="pageSize" :options="pageOptions" option-label="label" option-value="value" size="small" class="users-bar__page" :aria-label="t('users.perPage')">
          <template #value="{ value }"><i class="pi pi-list" /> {{ pageOptions.find((o) => o.value === value)?.label }}</template>
        </Select>
      </div>
    </section>

    <ListFilterStatus v-if="state" :shown="rows.length" :total="allRows.length" :active="usersFiltered" @reset="resetUserFilters" />

    <!-- Bulk actions -->
    <Transition name="users-fade">
      <section v-if="selected.length && !readOnly" class="users-bulk" :aria-busy="bulkBusy !== null">
        <!-- While an action runs: what is happening, in place of the count (the buttons wait) -->
        <span v-if="bulkBusy" class="users-bulk__count users-bulk__count--busy" role="status">
          <ProgressSpinner class="users-bulk__spinner" stroke-width="6" aria-hidden="true" />{{ t('users.bulkWorking', { n: bulkBusyCount }, bulkBusyCount) }}
        </span>
        <!-- The count is the "every page" checkbox: it picks every user the filter / search shows; once all are picked, it clears -->
        <button
          v-else
          type="button"
          class="users-bulk__count users-bulk__all"
          :aria-pressed="allPicked"
          :title="allPicked ? t('users.clearSelection') : t('users.selectAllUsers', { n: rows.length }, rows.length)"
          @click="allPicked ? (selected = []) : toggleAll(true)"
        >
          <span class="users-bulk__box" :class="{ 'is-on': allPicked }" aria-hidden="true"><i :class="['pi', allPicked ? 'pi-check' : 'pi-minus']" /></span>
          <span>{{ t('users.selected', { n: selected.length }, selected.length) }}</span>
          <span v-if="!allPicked" class="users-bulk__all-hint">{{ t('users.selectAllUsers', { n: rows.length }, rows.length) }}</span>
        </button>
        <div class="users-bulk__actions">
          <Button size="small" icon="pi pi-send" :label="t('broadcast.fromUsers')" severity="secondary" outlined :disabled="bulkBusy !== null" @click="messageSelected" />
          <Button v-for="a in BULK_BUTTONS" :key="a.action" size="small" :icon="a.icon" :label="t(`users.bulk.${a.action}`)" severity="secondary" outlined :loading="bulkBusy === a.action" :disabled="bulkBusy !== null" @click="bulk(a.action)" />
          <Button size="small" icon="pi pi-plus-circle" :label="t('users.bulk.add_limits')" severity="secondary" outlined :loading="bulkBusy === 'add_limits'" :disabled="bulkBusy !== null" @click="openAddLimits" />
          <Button size="small" icon="pi pi-tag" :label="t('tags.bulk')" severity="secondary" outlined aria-haspopup="dialog" :loading="bulkBusy === 'tag'" :disabled="bulkBusy !== null" @click="bulkTagPop?.toggle($event)" />
          <Button size="small" icon="pi pi-trash" :label="t('common.delete')" severity="danger" outlined :loading="bulkBusy === 'delete'" :disabled="bulkBusy !== null" @click="bulk('delete')" />
          <Button size="small" icon="pi pi-times" text severity="secondary" :aria-label="t('users.clearSelection')" :disabled="bulkBusy !== null" @click="selected = []" />
        </div>
      </section>
    </Transition>

    <Message v-if="inlineEdit && !narrow" severity="info" :closable="false" size="small" class="mb-3" icon="pi pi-pencil">{{ t('users.inlineHint') }}</Message>

    <div v-if="loading" class="users-card">
      <Skeleton v-for="i in 6" :key="i" height="3.2rem" class="mb-2" border-radius="10px" />
    </div>
    <Message v-else-if="loadError" severity="error" :closable="false">{{ loadError }}</Message>

    <!-- Desktop / tablet: table -->
    <div v-else-if="state && !narrow" class="users-card" :class="{ 'users-card--virtual': virtualTable }" :style="virtualTable ? { '--u-row': `${rowPx}px` } : undefined">
      <DataTable
        v-model:selection="selected"
        :select-all="pagePicked"
        @select-all-change="onSelectAllChange"
        :value="tableRows"
        data-key="uuid"
        :lazy="virtualTable || (!groupByOwner && !!sortField)"
        :scrollable="virtualTable"
        :scroll-height="virtualTable ? 'calc(100dvh - 16rem)' : undefined"
        :virtual-scroller-options="virtualTable ? { itemSize: rowPx, numToleratedItems: 12 } : undefined"
        :sort-field="groupByOwner ? 'owner_key' : sortField"
        :sort-order="groupByOwner ? 1 : sortOrder"
        :row-group-mode="groupByOwner ? 'subheader' : undefined"
        :group-rows-by="groupByOwner ? 'owner_key' : undefined"
        :edit-mode="inlineEdit ? 'cell' : undefined"
        removable-sort
        size="small"
        class="users-table"
        :class="{ 'users-table--virtual': virtualTable, 'users-table--resizing': resizing, 'users-table--moving': userDrag.moving.value, 'users-table--settling': userDrag.settling.value }"
        @mousedown.capture="onTableMouseDown"
        :row-class="rowClass"
        :row-style="(u: Row) => userDrag.styleOf(u.uuid)"
        resizable-columns
        column-resize-mode="fit"
        @sort="onSort"
        @cell-edit-complete="onCellEdit"
        @column-resize-start="resizing = true"
        @column-resize-end="onColumnResize"
      >
        <template #empty>
          <ListNoMatch v-if="usersFiltered && state.users.length" @reset="resetUserFilters" />
          <div v-else class="users-empty">
            <i class="pi pi-users" />
            <span>{{ t('users.none') }}</span>
            <Button v-if="!state.users.length && state.can_add" icon="pi pi-user-plus" :label="t('users.add')" size="small" @click="openAdd" />
          </div>
        </template>
        <template #groupheader="{ data }">
          <div class="users-group">
            <i class="pi pi-sitemap" />
            <b>{{ ownerPath(data.owner_uuid, data.owner_name) }}</b>
            <span class="text-muted-color">{{ t('users.groupCount', { n: groupSize(data.owner_key) }, groupSize(data.owner_key)) }}</span>
          </div>
        </template>

        <!-- Drag a row to move it (the admin's own order, pinned users on top); off while a column sort or grouping orders the rows -->
        <Column header-style="width: 2.25rem" body-class="u-drag-cell">
          <template #body="{ data }">
            <i v-if="canReorder" class="pi pi-bars u-drag" role="button" :aria-label="t('users.layout.dragHandle')" :data-drag-key="data.uuid" @pointerdown="startRowDrag($event, data)" />
            <i v-else class="pi pi-bars u-drag u-drag--off" v-tooltip.top="t('users.layout.dragOff')" />
          </template>
        </Column>
        <Column v-if="!readOnly" selection-mode="multiple" header-style="width: 2.5rem" />
        <!-- No ID column: this one sorts by id -->
        <Column field="id" sortable header-style="width: 6rem" body-class="u-actions-cell">
          <template #header><span class="u-idhead" v-tooltip.top="t('users.sortById')">#</span></template>
          <template #body="{ data }">
            <div class="u-actions">
              <Button v-if="!readOnly" icon="pi pi-pencil" text rounded size="small" :aria-label="t('common.edit')" v-tooltip.top="t('common.edit')" @click="openEdit(data)" />
              <Button icon="pi pi-ellipsis-v" text rounded size="small" severity="secondary" :aria-label="t('users.more')" aria-haspopup="true" @click="openMenu($event, data)" />
            </div>
          </template>
        </Column>

        <Column field="status_rank" sortable header-style="width: 3.5rem" body-class="u-status-cell">
          <template #header><span class="sr-only">{{ t('users.col.status') }}</span></template>
          <template #body="{ data }">
            <ToggleSwitch v-if="inlineEdit" :model-value="data.enable" :aria-label="t('users.form.enabled')" @update:model-value="(v: boolean) => patch(data, { enable: v })" />
            <span v-else class="u-state" :class="`u-state--${data.status}`" :aria-label="t(`users.status.${data.status}`)" v-tooltip.top="`${t(`users.status.${data.status}`)}: ${t(`users.statusHint.${data.status}`)}`">
              <i :class="STATUS_ICON[data.status as UserStatus]" />
            </span>
          </template>
        </Column>

        <Column field="name" :header="t('users.col.name')" sortable header-class="u-th-name">
          <template #body="{ data }">
            <div class="u-namecell">
            <div class="u-who">
              <div class="u-who__line">
                <!-- The link first: every row's QR button lines up -->
                <Button icon="pi pi-qrcode" text rounded size="small" class="u-who__link" :aria-label="t('users.showLink')" v-tooltip.top="t('users.showLink')" @click.stop="openLink(data)" />
                <TagDots kind="user" :uuid="data.uuid" :ids="data.tags" :pinned="isPinned(data)" @changed="(ids: number[]) => setTags(data.uuid, ids)" @pin="(on: boolean) => setPinned(data, on)" />
                <button type="button" class="u-who__name" dir="auto" v-tooltip.top="isLongName(data.name) ? data.name : null" @click="openEdit(data)"><MarkText :text="shortName(data.name)" :query="query" /></button>
              </div>
              <!-- The note's first words; the whole note on a notebook sheet on hover -->
              <small v-if="data.comment" class="u-who__note">
                <NotePreview v-slot="{ text }" :note="data.comment" :label="t('users.form.note')"><MarkText :text="text" :query="query" /></NotePreview>
              </small>
              <small v-if="query && data.uuid.includes(query.trim().toLowerCase())" class="u-who__uuid" dir="ltr"><MarkText :text="data.uuid" :query="query" /></small>
            </div>
            <!-- What is special about this user, in the room right of the name -->
            <div v-if="extrasOf(data).length" class="u-extras">
              <component
                :is="x.key === 'telegram' && !readOnly ? 'button' : 'span'"
                v-for="x in extrasOf(data)"
                :key="x.key"
                :type="x.key === 'telegram' && !readOnly ? 'button' : undefined"
                class="u-extra"
                :class="[`u-extra--${x.key}`, { 'u-extra--action': x.key === 'telegram' && !readOnly }]"
                :aria-label="x.key === 'note' ? t('users.form.note') : undefined"
                v-tooltip.top="x.key === 'telegram' && !readOnly ? t('users.extra.telegramMessage') : x.title"
                @click.stop="x.key === 'telegram' && !readOnly && messageUser(data)"
                ><i :class="x.icon" />{{ x.text }}</component
              >
            </div>
            </div>
          </template>
          <template #editor="{ data, field }">
            <div class="flex flex-col gap-1">
              <InputText v-model="data[field]" class="w-full" size="small" autofocus />
              <InputText v-model="data.comment" class="w-full" size="small" :placeholder="t('users.form.note')" />
            </div>
          </template>
        </Column>

        <!-- Wider from the Name side only: the Name column's edge is the one resize handle (fit: the two share the room) -->
        <Column field="usage_ratio" :header="t('users.col.usage')" sortable :header-style="{ width: usageWidth }">
          <template #body="{ data }">
            <div class="u-usage u-tap" role="button" tabindex="0" @click="openQuick(data, 'usage')" @keydown.enter="openQuick(data, 'usage')">
              <MeterBar :used="data.current_usage_GB" :max="unlimitedGb(data.usage_limit_GB) ? null : data.usage_limit_GB" :text="usageText(data)" size="sm" />
              <span v-if="data.mode !== 'no_reset'" class="u-reset" v-tooltip.top="t(`users.modeHint.${data.mode}`)">
                <i class="pi pi-sync" />{{ t(`users.resetTag.${data.mode}`) }}<template v-if="data.days_to_reset !== null"> · {{ relativeDays(data.days_to_reset, locale) }}</template>
              </span>
            </div>
          </template>
          <template #editor="{ data }">
            <div class="u-edit-usage">
              <InputNumber v-model="data.usage_limit_GB" :min="0" :max="UNLIMITED_GB" :max-fraction-digits="3" :suffix="` ${unitLabel('GB')}`" size="small" fluid autofocus />
              <Select v-model="data.mode" :options="modeOptions" option-label="label" option-value="value" size="small" class="u-edit-mode" />
              <Button icon="pi pi-refresh" text rounded size="small" severity="warn" :disabled="!data.current_usage_GB" :aria-label="t('users.form.resetUsage')" v-tooltip.top="t('users.form.resetUsage')" @click.stop="quick(data, 'reset_usage')" />
            </div>
          </template>
        </Column>

        <Column field="remaining_days" sortable header-style="width: 10rem">
          <template #header>
            <span class="u-expire-head">
              {{ t('users.col.expire') }}
              <button type="button" class="u-date-toggle" :class="{ 'u-date-toggle--on': showDates }" :aria-pressed="showDates" v-tooltip.top="showDates ? t('users.showRelative') : t('users.showDates')" @click.stop="showDates = !showDates">
                <i class="pi pi-calendar" />
              </button>
            </span>
          </template>
          <template #body="{ data }">
            <span class="u-expire u-tap" role="button" tabindex="0" :class="`u-tone--${expireToneOf(data)}`" v-tooltip.top="expireTitle(data)" @click="expireClick(data)" @keydown.enter="openQuick(data, 'time')" @pointerdown="pressStart(data)" @pointerup="pressEnd" @pointerleave="pressEnd" @pointercancel="pressEnd" @contextmenu.prevent>
              <i v-if="!data.start_date" class="pi pi-hourglass" />
              {{ expireText(data) }}
            </span>
          </template>
          <template #editor="{ data }">
            <InputNumber v-model="data.package_days" :min="0" :max="UNLIMITED_DAYS" :suffix="` ${t('users.form.daysUnit')}`" size="small" fluid autofocus />
          </template>
        </Column>

        <Column field="last_online_ts" :header="t('users.col.lastOnline')" sortable header-style="width: 9rem">
          <template #body="{ data }">
            <span class="u-online" :class="`u-tone--${seen(data).tone}`" :title="data.last_online && !seen(data).online ? exactDateTime(data.last_online, locale) : undefined">
              <span v-if="seen(data).online" class="u-dot" />{{ seen(data).text }}
            </span>
          </template>
        </Column>

      </DataTable>
      <PageScrubber v-if="paged && rows.length > pageSize" v-model:first="first" :rows="pageSize" :total-records="rows.length" />
    </div>

    <!-- Phones: compact cards -->
    <div v-else-if="state" class="u-cards" :class="{ 'u-cards--moving': userDrag.moving.value, 'u-cards--settling': userDrag.settling.value }">
      <!-- Select the users of this page, as the table's header checkbox does on a wider screen (every page: the bulk bar's count) -->
      <div v-if="rows.length" class="u-cardbar">
        <label v-if="!readOnly" class="u-selectall">
          <Checkbox :model-value="pagePicked" :indeterminate="pageSome && !pagePicked" binary :aria-label="t('users.selectPage', { n: pageSet.length }, pageSet.length)" @update:model-value="(v: boolean) => togglePage(v)" />
          <span>{{ t('users.selectPage', { n: pageSet.length }, pageSet.length) }}</span>
        </label>
        <!-- The table's column sorts, as small buttons: a tap sorts up, the next down, the third goes back to your own order -->
        <div class="u-sorts-wrap">
        <div class="u-sorts">
          <button
            v-for="c in CARD_SORTS"
            :key="c.field"
            type="button"
            class="u-sort"
            :class="{ 'u-sort--on': sortField === c.field }"
            :disabled="groupByOwner"
            :aria-pressed="sortField === c.field"
            :aria-label="c.label()"
            @click="cycleSort(c.field)"
          >
            <i :class="c.icon" aria-hidden="true" /><span v-if="c.field !== 'id'">{{ c.label() }}</span>
            <i v-if="sortField === c.field" class="u-sort__dir pi" :class="sortOrder === -1 ? 'pi-arrow-down' : 'pi-arrow-up'" aria-hidden="true" />
          </button>
        </div>
        </div>
      </div>
      <div ref="cardListEl" class="u-cardlist" :class="{ 'u-cardlist--virtual': cardVirtual }" :style="cardVirtual ? { height: `${cardTotal}px` } : undefined">
      <template v-for="entry in shownCards" :key="entry.key">
        <div v-if="entry.kind === 'header'" :ref="(el) => measureCard(entry.key, el)" class="users-group users-group--card" :style="cardPlace(entry.top)">
          <i class="pi pi-sitemap" /><b>{{ entry.owner || '—' }}</b><span class="text-muted-color">{{ entry.count }}</span>
        </div>
        <article
          v-else
          :ref="(el) => measureCard(entry.key, el)"
          class="u-card"
          :class="[`u-card--${entry.user.status}`, { 'u-card--picked': isSelected(entry.user), 'u-card--lifted': userDrag.lifted.value === entry.user.uuid, 'u-card--held': userDrag.held.value === entry.user.uuid }]"
          :data-drag-key="entry.user.uuid"
          :style="cardBox(entry.top, userDrag.styleOf(entry.user.uuid))"
        >
          <header class="u-card__head">
            <!-- Drag handle, as on the table: the admin's order; muted (a tap says why) while a sort orders the cards -->
            <span
              class="u-card__drag"
              :class="{ 'u-card__drag--off': !canReorder }"
              role="button"
              :aria-label="t('users.layout.dragHandle')"
              @pointerdown="canReorder ? userDrag.start($event, entry.user.uuid, cardDragKeys(entry.user)) : dragOffHint()"
              ><i class="pi pi-bars"
            /></span>
            <Checkbox v-if="!readOnly" :model-value="isSelected(entry.user)" binary class="u-card__check" :aria-label="t('users.select')" @update:model-value="(v: boolean) => toggleSelect(entry.user, v)" />
            <!-- Status-tinted QR button: the link, first, on every card -->
            <button type="button" class="u-card__qr" :aria-label="t('users.showLink')" @click="openLink(entry.user)">
              <i class="pi pi-qrcode" />
              <span class="u-card__badge" :aria-label="t(`users.status.${entry.user.status}`)"><i :class="STATUS_ICON[entry.user.status]" /></span>
            </button>
            <TagDots kind="user" :uuid="entry.user.uuid" :ids="entry.user.tags" :pinned="isPinned(entry.user)" @changed="(ids: number[]) => setTags(entry.user.uuid, ids)" @pin="(on: boolean) => setPinned(entry.user, on)" />
            <div class="u-card__who">
              <!-- The name edits; the note right after it opens the whole note when it was cut (tap) -->
              <div class="u-card__nameline">
                <button type="button" class="u-card__title" v-tooltip.top="isLongName(entry.user.name, CARD_NAME_MAX) ? entry.user.name : null" @click="openEdit(entry.user)"><span class="u-card__name" dir="auto">{{ shortName(entry.user.name, CARD_NAME_MAX) }}</span></button>
                <span v-if="entry.user.comment" class="u-card__note"><NotePreview :note="entry.user.comment" :label="t('users.form.note')" /></span>
              </div>
              <!-- Say the state only when it needs attention (the badge on the QR already says "active") -->
              <button v-if="entry.user.status !== 'active'" type="button" class="u-card__title u-card__sub" @click="openEdit(entry.user)">
                <b class="u-card__state">{{ t(`users.status.${entry.user.status}`) }}</b>
              </button>
            </div>
            <!-- Usage where the edit button was: tapping the name edits -->
            <MeterBar class="u-card__meter u-tap" role="button" tabindex="0" :aria-label="t('users.form.editUsageTitle', { name: entry.user.name })" @click="openQuick(entry.user, 'usage')" @keydown.enter="openQuick(entry.user, 'usage')" :used="entry.user.current_usage_GB" :max="unlimitedGb(entry.user.usage_limit_GB) ? null : entry.user.usage_limit_GB" :text="usageText(entry.user)" size="xs" />
          </header>
          <div class="u-card__body">
            <div class="u-card__pills">
              <button type="button" class="u-pill" :class="`u-tone--${expireToneOf(entry.user)}`" :aria-label="t('users.col.expire')" @click="expireClick(entry.user)" @pointerdown="pressStart(entry.user)" @pointerup="pressEnd" @pointerleave="pressEnd" @pointercancel="pressEnd" @contextmenu.prevent>
                <i :class="entry.user.start_date ? 'pi pi-calendar' : 'pi pi-hourglass'" />{{ expireText(entry.user) }}
              </button>
              <span class="u-pill" :class="`u-tone--${seen(entry.user).tone}`"><span v-if="seen(entry.user).online" class="u-dot" /><i v-else class="pi pi-wifi" />{{ seen(entry.user).text }}</span>
              <span v-if="entry.user.mode !== 'no_reset'" class="u-pill u-pill--reset"><i class="pi pi-sync" />{{ t(`users.resetTag.${entry.user.mode}`) }}</span>
            </div>
            <!-- What is special about the user, as many as fit on the line -->
            <div v-if="extrasOf(entry.user).length" class="u-card__extras">
              <component
                :is="x.key === 'telegram' && !readOnly ? 'button' : 'span'"
                v-for="x in extrasOf(entry.user)"
                :key="x.key"
                :type="x.key === 'telegram' && !readOnly ? 'button' : undefined"
                class="u-extra"
                :class="[`u-extra--${x.key}`, { 'u-extra--action': x.key === 'telegram' && !readOnly }]"
                :aria-label="x.key === 'note' ? t('users.form.note') : undefined"
                v-tooltip.top="x.key === 'telegram' && !readOnly ? t('users.extra.telegramMessage') : x.title"
                @click.stop="x.key === 'telegram' && !readOnly && messageUser(entry.user)"
                ><i :class="x.icon" />{{ x.text }}</component
              >
            </div>
            <Button icon="pi pi-ellipsis-h" text rounded size="small" severity="secondary" class="u-card__more" :aria-label="t('users.more')" @click="openMenu($event, entry.user)" />
          </div>
        </article>
      </template>
      </div>
      <ListNoMatch v-if="!rows.length && usersFiltered && state.users.length" @reset="resetUserFilters" />
      <div v-else-if="!rows.length" class="users-empty"><i class="pi pi-users" /><span>{{ t('users.none') }}</span></div>
      <PageScrubber v-if="paged && rows.length > pageSize" v-model:first="first" :rows="pageSize" :total-records="rows.length" scroll-top-on-step />
    </div>

    <Menu ref="rowMenu" :model="menuItems" popup />

    <!-- Send a Telegram message to the selected users -->
    <Dialog
      v-model:visible="messageVisible"
      modal
      maximizable
      :draggable="false"
      :header="t('broadcast.dialogTitle', { n: messageIds.length }, messageIds.length)"
      :style="{ width: 'min(72rem, 96vw)' }"
      :breakpoints="{ '767px': '100vw' }"
      :pt="{ root: { class: 'users-message-dialog' } }"
    >
      <BroadcastComposer v-if="messageVisible" :ids="messageIds" in-dialog />
    </Dialog>

    <!-- Add limits: data and days on top of what the selected users have -->
    <Dialog v-model:visible="limitsVisible" modal :draggable="false" :header="t('users.addLimits.title', { n: selected.length }, selected.length)" :style="{ width: '24rem' }" :breakpoints="{ '575px': 'calc(100vw - 2rem)' }">
      <p class="al-hint">{{ t('users.addLimits.hint') }}</p>
      <form class="al-form" @submit.prevent="applyLimits">
        <div class="al-field">
          <label for="al-gb" class="font-medium">{{ t('users.addLimits.gb') }}</label>
          <TrafficInput
            v-model="limitsGb"
            input-id="al-gb"
            :min="0"
            :max="MAX_LIMIT_GB"
            :gb-digits="3"
            :over-max-text="t('users.addLimits.maxTraffic', { max: trafficText(MAX_LIMIT_GB, locale, 'floor') })"
            :placeholder="zeroText"
            autofocus
          />
        </div>
        <div class="al-field">
          <label for="al-days" class="font-medium">{{ t('users.addLimits.days') }}</label>
          <NumberStepper v-model="limitsDays" input-id="al-days" :min="0" :max="3650" :suffix="t('users.form.daysUnit')" />
        </div>
        <small class="al-note">{{ t('users.addLimits.note') }}</small>
      </form>
      <!-- In the content, stuck to the bottom (as in the user form), not the dialog's footer -->
      <div class="dialog-actions flex flex-wrap items-center justify-end gap-2">
        <Button :label="t('common.cancel')" severity="secondary" text @click="limitsVisible = false" />
        <Button icon="pi pi-plus-circle" :label="t('users.addLimits.apply')" :loading="limitsBusy" :disabled="!limitsGb && !limitsDays" @click="applyLimits" />
      </div>
    </Dialog>
    <Popover ref="bulkTagPop" append-to="body">
      <TagPicker :selected="bulkTagState.all" :partial="bulkTagState.some" :title="t('tags.bulk')" :hint="t('tags.bulkHint')" @toggle="bulkTag" @create="(id: number) => bulkTag(id, true)" />
    </Popover>

    <UsersGuideDialog v-model:visible="guideVisible" @got-it="onGuideSeen" />
    <UserFormDialog v-model:visible="formVisible" :user="editingUser" :focus="formFocus" :state="state" @saved="onSaved" />
    <UserBulkCreateDialog v-model:visible="bulkCreateVisible" :state="state" @created="onBulkCreated" />
    <LinkShareDialog
      v-if="linkUser && state"
      v-model:visible="linkVisible"
      :title="t('users.linkTitle', { name: linkUser.name })"
      :name="linkUser.name"
      :domains="state.link_domains"
      :path="userLinkPath(linkUser)"
      testable
    />
  </div>
</template>

<script setup lang="ts">
import { unitLabel } from '@/shared/utils/format-metrics'
import { PHONE_NAME_MAX, isLongName, shortName } from '@/shared/utils/short-name'
import ListFilterStatus from '@/shared/components/ListFilterStatus.vue'
import ListNoMatch from '@/shared/components/ListNoMatch.vue'
import PageScrubber from '@/shared/components/PageScrubber.vue'
import NotePreview from '@/shared/components/NotePreview.vue'
import { numberListCodec, optionalNumberCodec, useHashState } from '@/shared/composables/useHashState'
import { useWindowSlice } from '@/shared/composables/useWindowSlice'
import { computed, defineAsyncComponent, defineComponent, h, nextTick, onBeforeUnmount, onMounted, ref, watch, type Ref } from 'vue'
import { useI18n } from 'vue-i18n'
import { useToast } from 'primevue/usetoast'
import Button from 'primevue/button'
import ProgressSpinner from 'primevue/progressspinner'
import Checkbox from 'primevue/checkbox'
import Column from 'primevue/column'
import Dialog from 'primevue/dialog'
import DataTable, { type DataTableCellEditCompleteEvent, type DataTableColumnResizeEndEvent, type DataTableSortEvent } from 'primevue/datatable'
import IconField from 'primevue/iconfield'
import InputIcon from 'primevue/inputicon'
import InputNumber from 'primevue/inputnumber'
import NumberStepper from '@/shared/components/NumberStepper.vue'
import TrafficInput from '@/shared/components/TrafficInput.vue'
import { trafficText } from '@/shared/utils/traffic-unit'
import InputText from 'primevue/inputtext'
import Menu from 'primevue/menu'
import type { MenuItem } from 'primevue/menuitem'
import Message from 'primevue/message'
import Popover from 'primevue/popover'
import Select from 'primevue/select'
import Skeleton from 'primevue/skeleton'
import ToggleSwitch from 'primevue/toggleswitch'
import PageHeader from '@/shared/components/PageHeader.vue'
// Loaded with the dialog's first opening (the users page stays light)
const BroadcastComposer = defineAsyncComponent(() => import('@/features/broadcast/components/BroadcastComposer.vue'))
import LinkShareDialog from '@/shared/components/LinkShareDialog.vue'
import MeterBar from '@/shared/components/MeterBar.vue'
import { useDangerConfirm } from '@/shared/composables/useDangerConfirm'
import { apiErrorMessage } from '@/core/api/client'
import { liveWatch, type Subscription } from '@/core/live/live'
import { formatCount } from '@/shared/utils/format-metrics'
import { matchesTags, NOTE_TAG, PIN_TAG, pendingTags, useTags } from '@/features/tags/useTags'
import { tagsApi } from '@/features/tags/api'
import TagDots from '@/features/tags/components/TagDots.vue'
import TagFilter from '@/features/tags/components/TagFilter.vue'
import TagPicker from '@/features/tags/components/TagPicker.vue'
import UserFormDialog from '@/features/users/components/UserFormDialog.vue'
import UserBulkCreateDialog from '@/features/users/components/UserBulkCreateDialog.vue'
import UsersGuideDialog from '@/features/users/components/UsersGuideDialog.vue'
import { orderRows, placeNew, reorder, togglePin } from '@/features/users/layout-order'
import { useDragSort } from '@/shared/composables/useDragSort'
import { localeComparator, resolveFieldData, sort as sortValues } from '@primeuix/utils/object'
import { STATUS_ICON, UNLIMITED_DAYS, MAX_LIMIT_GB, UNLIMITED_GB, USER_MODES, userLinkPath, usersApi, type BulkAction, type UserDetail, type UserPayload, type UserRow, type UserStatus, type UsersLayout, type UsersState } from '@/features/users/api'
import { sizeText, exactDate, exactDateTime, expireTone, gb, lastSeen, relativeDays, shortDate, type Tone } from '@/features/users/format'

/** Highlights the search match. */
const MarkText = defineComponent({
  props: { text: { type: String, required: true }, query: { type: String, default: '' } },
  setup(props) {
    return () => {
      const q = props.query.trim().toLowerCase()
      const at = q ? props.text.toLowerCase().indexOf(q) : -1
      if (at < 0) return props.text
      return [props.text.slice(0, at), h('mark', { class: 'u-mark' }, props.text.slice(at, at + q.length)), props.text.slice(at + q.length)]
    }
  },
})

type Row = UserRow & { status_rank: number; usage_ratio: number; last_online_ts: number; owner_key: string }
type FilterKey = 'all' | 'online' | UserStatus | 'expiring' | 'data_low' | 'not_started' | 'unseen_week' | 'telegram'

const STATUS_ORDER: UserStatus[] = ['active', 'no_data', 'expired', 'disabled']
/** "Soon": a week left, or 80% of the data used. */
const SOON_DAYS = 7
const SOON_USAGE = 0.8
const WEEK_MS = 7 * 86400_000
/** Online: connected within this (as the "Online" label, format.ts lastSeen). */
const ONLINE_MS = 120_000
const PREFS_KEY = 'hiddify.users.prefs'

const { t, locale } = useI18n()
/** The empty traffic field's placeholder: 0, in the page's digits; the unit is beside it. */
const zeroText = computed(() => new Intl.NumberFormat(locale.value).format(0))
const toast = useToast()
const dangerConfirm = useDangerConfirm()

const state = ref<UsersState | null>(null)
/** On a node users come from the parent panel: shown, not changed (the server refuses changes too). */
const readOnly = computed(() => !!state.value?.read_only)
const loading = ref(true)
const refreshing = ref(false)
const loadError = ref<string | null>(null)
const query = ref('')
const filter = ref<FilterKey>('all')
const pickedTags = ref<number[]>([])
const selected = ref<Row[]>([])
// A Telegram message to the selected users: the send-message form in a dialog, with them as its audience
const messageVisible = ref(false)
const messageIds = ref<number[]>([])
function messageSelected() {
  messageIds.value = selected.value.map((u) => u.id)
  messageVisible.value = true
}
/** The Telegram tag of a user: a message to that user only. */
function messageUser(u: Row) {
  messageIds.value = [u.id]
  messageVisible.value = true
}
const sortField = ref<string | undefined>(undefined)
const sortOrder = ref<1 | -1 | 0 | undefined>(undefined)
const first = ref(0)
useHashState({
  q: query,
  f: filter,
  tags: { ref: pickedTags, codec: numberListCodec },
  sort: sortField,
  dir: { ref: sortOrder as Ref<number | undefined>, codec: optionalNumberCodec },
  first,
})
const now = ref(Date.now())
let timer: number | undefined

// Remembered per browser: grouping, dates, page size (0 = all).
function readPrefs(): Record<string, unknown> {
  try {
    return JSON.parse(localStorage.getItem(PREFS_KEY) || '{}')
  } catch {
    return {}
  }
}
const prefs = readPrefs()
const groupByOwner = ref(Boolean(prefs.groupByOwner))
const showDates = ref(Boolean(prefs.showDates))
const pageSize = ref<number>([10, 100, 0].includes(Number(prefs.pageSize)) ? Number(prefs.pageSize) : 10)
const AUTO_REFRESH_SECONDS = [0, 10, 30, 60, 300]
/** Seconds between live updates (0 = off); changes are still pushed at once while on. */
const autoRefresh = ref<number>(AUTO_REFRESH_SECONDS.includes(Number(prefs.autoRefresh)) ? Number(prefs.autoRefresh) : 60)
const inlineEdit = ref(false)
/** The Usage column's width (px) after a drag of the Name column's edge; default 12rem. */
const usageWidthPx = ref<number | null>(Number(prefs.usageWidth) >= 120 ? Number(prefs.usageWidth) : null)
const usageWidth = computed(() => (usageWidthPx.value ? `${usageWidthPx.value}px` : '12rem'))
watch([groupByOwner, showDates, pageSize, autoRefresh, usageWidthPx], () => {
  try {
    localStorage.setItem(PREFS_KEY, JSON.stringify({ groupByOwner: groupByOwner.value, showDates: showDates.value, pageSize: pageSize.value, autoRefresh: autoRefresh.value, usageWidth: usageWidthPx.value }))
  } catch {
    /* private mode: not remembered */
  }
})
const paged = computed(() => pageSize.value > 0)
const pageOptions = computed(() => [
  { value: 10, label: '10' },
  { value: 100, label: '100' },
  { value: 0, label: t('users.all') },
])
const refreshMenu = ref<InstanceType<typeof Menu> | null>(null)
function autoRefreshLabel(v: number): string {
  return v === 0 ? t('users.autoRefreshOff') : v < 60 ? `${v}s` : `${v / 60}m`
}
const refreshMenuItems = computed<MenuItem[]>(() => [
  {
    label: t('users.autoRefresh'),
    items: AUTO_REFRESH_SECONDS.map((v) => ({
      label: autoRefreshLabel(v),
      icon: v === autoRefresh.value ? 'pi pi-check' : 'pi pi-fw',
      command: () => (autoRefresh.value = v),
    })),
  },
])

// Narrow screens get cards.
const narrowQuery = window.matchMedia('(max-width: 768px)')
const narrow = ref(narrowQuery.matches)
const onNarrow = (e: MediaQueryListEvent) => (narrow.value = e.matches)

const formVisible = ref(false)
const bulkCreateVisible = ref(false)
const editingUser = ref<UserRow | null>(null)
/** A quick edit of one section (usage / time) instead of the whole form. */
const formFocus = ref<'usage' | 'time' | null>(null)
const linkVisible = ref(false)
const linkUser = ref<UserRow | null>(null)
const rowMenu = ref<InstanceType<typeof Menu> | null>(null)
const addMenu = ref<InstanceType<typeof Menu> | null>(null)
const menuUser = ref<UserRow | null>(null)
const addMenuItems = computed<MenuItem[]>(() => [
  { label: t('users.add'), icon: 'pi pi-user-plus', command: () => openAdd() },
  { label: t('users.bulkCreate.menu'), icon: 'pi pi-users', command: () => openBulkCreate() },
])

const modeOptions = computed(() => USER_MODES.map((m) => ({ value: m, label: t(`users.mode.${m}`) })))

function unlimitedGb(v: number): boolean {
  return v >= UNLIMITED_GB
}

/**
 * Groups are admins, not names (several admins may share a name): keyed by tree position, so the
 * signed-in admin comes first and each sub-admin follows its parent.
 */
const ownerOrder = computed(() => {
  const admins = state.value?.admins ?? []
  const order = new Map<string, { index: number; path: string }>()
  const visit = (parent: string | null, path: string[]) => {
    for (const a of admins.filter((x) => x.parent_uuid === parent)) {
      const here = [...path, a.name]
      order.set(a.uuid, { index: order.size, path: here.join(' › ') })
      visit(a.uuid, here)
    }
  }
  visit(null, [])
  return order
})
function ownerKey(uuid: string | null): string {
  return `${String(ownerOrder.value.get(uuid ?? '')?.index ?? 9999).padStart(4, '0')}:${uuid ?? ''}`
}
function ownerPath(uuid: string | null, fallback: string): string {
  return ownerOrder.value.get(uuid ?? '')?.path ?? fallback
}

const allRows = computed<Row[]>(() =>
  (state.value?.users ?? []).map((u) => ({
    ...u,
    owner_key: ownerKey(u.owner_uuid),
    status_rank: STATUS_ORDER.indexOf(u.status),
    usage_ratio: u.usage_limit_GB > 0 ? u.current_usage_GB / u.usage_limit_GB : u.current_usage_GB > 0 ? Infinity : 0,
    last_online_ts: u.last_online ? new Date(u.last_online).getTime() : 0,
  })),
)

const MATCH: Record<FilterKey, (u: Row) => boolean> = {
  all: () => true,
  active: (u) => u.status === 'active',
  no_data: (u) => u.status === 'no_data',
  expired: (u) => u.status === 'expired',
  disabled: (u) => u.status === 'disabled',
  // Needs attention: still active, but about to stop.
  expiring: (u) => u.status === 'active' && !!u.start_date && u.remaining_days <= SOON_DAYS,
  data_low: (u) => u.status === 'active' && !unlimitedGb(u.usage_limit_GB) && u.usage_ratio >= SOON_USAGE,
  not_started: (u) => u.enable && !u.start_date,
  // Connected before, but not in the last 7 days (never connected: see "Not started").
  unseen_week: (u) => u.last_online_ts > 0 && now.value - u.last_online_ts > WEEK_MS,
  // Connected in the last 2 minutes: the users with the green "Online" dot (format.ts lastSeen).
  online: (u) => u.last_online_ts > 0 && now.value - u.last_online_ts < ONLINE_MS,
  // Started the bot: these can get a Telegram message
  telegram: (u) => !!u.telegram_id,
}
const FILTER_ICON: Record<FilterKey, string> = {
  all: 'pi pi-users',
  ...STATUS_ICON,
  expiring: 'pi pi-clock',
  data_low: 'pi pi-chart-pie',
  not_started: 'pi pi-hourglass',
  unseen_week: 'pi pi-eye-slash',
  online: 'pi pi-wifi',
  telegram: 'pi pi-telegram',
}
const ALWAYS_SHOWN: FilterKey[] = ['all', 'online', 'active', 'expiring', 'data_low']
const filters = computed(() =>
  (['all', 'online', 'active', 'expiring', 'data_low', 'telegram', 'unseen_week', 'not_started', 'no_data', 'expired', 'disabled'] as FilterKey[])
    .map((key) => ({ key, icon: FILTER_ICON[key], count: allRows.value.filter(MATCH[key]).length }))
    // The everyday ones always show (even at 0); the rest only when they have users.
    .filter((f) => ALWAYS_SHOWN.includes(f.key) || f.count > 0 || filter.value === f.key),
)

// This admin's order (admins/me/users-layout/): pinned users first, then the order they set by dragging.
const layout = ref<UsersLayout>({ pinned: [], order: [], guide_seen: true })
const guideVisible = ref(false)
const orderedRows = computed(() => orderRows(allRows.value, layout.value))
const pinnedSet = computed(() => new Set(layout.value.pinned))
/** The last pinned row of the list: a line under it parts the pinned users from the rest. */
const lastPinned = computed(() => orderedRows.value.filter((u) => pinnedSet.value.has(u.uuid)).at(-1)?.uuid)
/** Dragging follows the admin's order: not while a column sort decides it. Grouped by admin: within each group. */
const canReorder = computed(() => !sortField.value)
function isPinned(u: { uuid: string }): boolean {
  return pinnedSet.value.has(u.uuid)
}
const pinnedCount = computed(() => allRows.value.filter((u) => isPinned(u)).length)
const hasNote = (u: Row) => !!u.comment?.trim()
/** Phone cards are narrower: their names are cut sooner */
const CARD_NAME_MAX = PHONE_NAME_MAX
const noteCount = computed(() => allRows.value.filter(hasNote).length)
/** The tag filter: any picked tag, or "Pin" (pinned users) and "Note" (users with a note), like tags. */
function matchesPicked(u: Row): boolean {
  const picked = pickedTags.value
  if (!picked.length) return true
  const tags = picked.filter((id) => id !== PIN_TAG && id !== NOTE_TAG)
  return (picked.includes(PIN_TAG) && isPinned(u)) || (picked.includes(NOTE_TAG) && hasNote(u)) || (tags.length > 0 && matchesTags(u.tags, tags))
}

const rows = computed<Row[]>(() => {
  const q = query.value.trim().toLowerCase()
  const match = MATCH[filter.value]
  return orderedRows.value.filter((u) => match(u) && matchesPicked(u) && (!q || u.name.toLowerCase().includes(q) || u.uuid.includes(q) || String(u.id).includes(q) || u.comment.toLowerCase().includes(q)))
})
/** Above this many rows, "all" scrolls a window instead of mounting every row. */
const VIRTUAL_AFTER = 100
/** Table row height while that window is on. The CSS variable `--u-row` uses the same number. */
const rowPx = ref(72)
const virtualTable = computed(() => !narrow.value && !paged.value && rows.value.length > VIRTUAL_AFTER)
watch(virtualTable, (on) => {
  if (!on) return
  void nextTick(() => {
    const row = document.querySelector<HTMLElement>('.users-card--virtual .p-datatable-tbody > tr')
    const height = row ? Math.round(row.getBoundingClientRect().height) : 0
    if (height >= 40 && height !== rowPx.value) rowPx.value = height
  })
})
/**
 * A column sort keeps the pinned users on top: they are sorted among themselves, then the others the same way
 * (PrimeVue's own comparison, so the order is the one its header arrow promises). Grouping sorts in PrimeVue,
 * except while the whole list is virtualized: then the rows arrive already grouped and PrimeVue must not sort again.
 */
const comparer = localeComparator()
const sortedRows = computed<Row[]>(() => {
  const field = sortField.value
  if (!field || !sortOrder.value) return rows.value
  const dir = sortOrder.value
  const by = (list: Row[]) => [...list].sort((a, b) => sortValues(resolveFieldData(a, field), resolveFieldData(b, field), dir, comparer, 1))
  return [...by(rows.value.filter((u) => isPinned(u))), ...by(rows.value.filter((u) => !isPinned(u)))]
})
/** The table shows its rows as given (PageScrubber below it picks the page): the current page when paged. */
const tableRows = computed<Row[]>(() => {
  if (paged.value) return pageRows.value
  if (groupByOwner.value) {
    if (!virtualTable.value) return rows.value
    return [...rows.value].sort((a, b) => a.owner_key.localeCompare(b.owner_key))
  }
  if (!sortField.value) return rows.value
  return paged.value ? sortedRows.value.slice(first.value, first.value + pageSize.value) : sortedRows.value
})
const usersFiltered = computed(() => filter.value !== 'all' || Boolean(query.value.trim()) || pickedTags.value.length > 0)
function resetUserFilters() {
  filter.value = 'all'
  query.value = ''
  pickedTags.value = []
  first.value = 0
}
// New filter / search / page size: back to the first page.
watch([filter, query, pageSize, pickedTags], () => (first.value = 0))

// Tags: a user's own dots, and the "Tag" button of the bulk bar.
const { load: loadTags } = useTags()
function setTags(uuid: string, ids: number[]) {
  if (!state.value) return
  state.value.users = state.value.users.map((u) => (u.uuid === uuid ? { ...u, tags: ids } : u))
}
const bulkTagPop = ref<InstanceType<typeof Popover> | null>(null)
const bulkTagState = computed(() => {
  const picked = new Set(selected.value.map((s) => s.uuid))
  const users = allRows.value.filter((u) => picked.has(u.uuid))
  const seen = new Map<number, number>()
  for (const u of users) for (const id of u.tags) seen.set(id, (seen.get(id) ?? 0) + 1)
  const all = [...seen].filter(([, n]) => n === users.length).map(([id]) => id)
  return { all, some: [...seen.keys()].filter((id) => !all.includes(id)) }
})
/** Tag changes on many users, one after the other: a click while one runs waits its turn (it was dropped). */
let bulkTags: Promise<void> = Promise.resolve()
function bulkTag(id: number, on: boolean) {
  const uuids = selected.value.map((s) => s.uuid)
  if (!uuids.length) return
  bulkTags = bulkTags.then(() => bulkTagNow(uuids, id, on)).catch(() => undefined)
}
async function bulkTagNow(uuids: string[], id: number, on: boolean) {
  await whileBulk('tag', uuids.length, async () => {
    try {
      await tagsApi.bulk('user', uuids, on ? [id] : [], on ? [] : [id])
    } catch (err) {
      toast.add({ severity: 'error', summary: t('tags.saveFailed'), detail: apiErrorMessage(err), life: 5000 })
      return
    }
    await Promise.all([load(true), loadTags(true)])
  })
}

/** Phones: the current page, grouped when asked. */
const pageRows = computed(() => {
  const list = groupByOwner.value ? [...rows.value].sort((a, b) => a.owner_key.localeCompare(b.owner_key)) : sortedRows.value
  return paged.value ? list.slice(first.value, first.value + pageSize.value) : list
})
const cardGroups = computed(() => {
  if (!groupByOwner.value) return [{ key: '', owner: '', users: pageRows.value }]
  const map = new Map<string, Row[]>()
  for (const u of pageRows.value) map.set(u.owner_key, [...(map.get(u.owner_key) ?? []), u])
  return [...map].map(([key, users]) => ({ key, owner: ownerPath(users[0]!.owner_uuid, users[0]!.owner_name), users }))
})
type CardItem = { kind: 'header'; key: string; owner: string; count: number } | { kind: 'user'; key: string; user: Row }
/** Phone cards, flat, so a long "all" list can mount only the ones on screen. Group headers are items too. */
const cardItems = computed<CardItem[]>(() => {
  const out: CardItem[] = []
  for (const group of cardGroups.value) {
    if (groupByOwner.value) out.push({ kind: 'header', key: `h:${group.key}`, owner: group.owner, count: group.users.length })
    for (const user of group.users) out.push({ kind: 'user', key: user.uuid, user })
  }
  return out
})

function groupSize(key: string): number {
  return rows.value.filter((u) => u.owner_key === key).length
}

function usageText(u: UserRow): string {
  const used = sizeText(u.current_usage_GB, locale.value)
  return unlimitedGb(u.usage_limit_GB) ? `${used} / ∞` : `${used} / ${sizeText(u.usage_limit_GB, locale.value)}`
}
function expireToneOf(u: UserRow): Tone {
  return u.package_days >= UNLIMITED_DAYS ? 'ok' : expireTone(u.remaining_days)
}
function expireText(u: UserRow): string {
  if (u.package_days >= UNLIMITED_DAYS) return '∞'
  if (showDates.value) return u.expire_date ? shortDate(u.expire_date, locale.value) : t('users.afterFirstShort', { n: u.package_days })
  return relativeDays(u.remaining_days, locale.value)
}
function expireTitle(u: UserRow): string {
  if (u.package_days >= UNLIMITED_DAYS) return t('users.noTimeLimit')
  const base = t('users.daysLeft', { n: u.remaining_days }, u.remaining_days)
  return u.start_date ? `${base} · ${t('users.form.expiresOn', { date: shortDate(u.expire_date, locale.value) })}` : `${base} · ${t('users.form.notStartedHint')}`
}
function seen(u: UserRow) {
  return lastSeen(u.last_online, now.value, locale.value, { online: t('users.online'), never: t('users.never') })
}
function rowClass(u: Row) {
  const pinned = canReorder.value && isPinned(u) ? ` u-row--pinned${u.uuid === lastPinned.value ? ' u-row--pinned-last' : ''}` : ''
  const lifted = userDrag.lifted.value === u.uuid ? ` u-row--lifted${userDrag.held.value === u.uuid ? ' u-row--held' : ''}` : ''
  return (u.status === 'active' ? '' : `u-row--${u.status}`) + pinned + lifted
}
/** Short facts shown beside the name: a chosen outbound, extra subscription configs, a linked Telegram. */
function extrasOf(u: Row): { key: string; icon: string; text: string; title: string }[] {
  const out: { key: string; icon: string; text: string; title: string }[] = []
  if (u.preferred_outbound != null) {
    const name = state.value?.outbounds.find((o) => o.id === u.preferred_outbound)?.name ?? `#${u.preferred_outbound}`
    out.push({ key: 'outbound', icon: 'pi pi-directions', text: t('users.extra.outbound', { name }), title: t('users.extra.outboundHint') })
  }
  if (u.additional_configs > 0) {
    out.push({ key: 'subs', icon: 'pi pi-plus-circle', text: t('users.extra.subs', { n: u.additional_configs }, u.additional_configs), title: t('users.extra.subsHint') })
  }
  if (u.telegram_id) out.push({ key: 'telegram', icon: 'pi pi-telegram', text: 'Telegram', title: t('users.extra.telegramHint') })
  // Only a mark that the user has a note (no text, nothing on hover): the note itself is beside the name
  if (u.comment?.trim()) out.push({ key: 'note', icon: 'pi pi-book', text: '', title: '' })
  return out
}

/** Phones: the table's sortable columns as buttons above the cards (same fields, same order of taps). */
const CARD_SORTS = [
  { field: 'id', icon: 'pi pi-hashtag', label: () => t('users.sortById') },
  { field: 'status_rank', icon: 'pi pi-check-circle', label: () => t('users.col.status') },
  { field: 'name', icon: 'pi pi-user', label: () => t('users.col.name') },
  { field: 'usage_ratio', icon: 'pi pi-chart-bar', label: () => t('users.col.usage') },
  { field: 'remaining_days', icon: 'pi pi-hourglass', label: () => t('users.col.expire') },
  { field: 'last_online_ts', icon: 'pi pi-wifi', label: () => t('users.col.lastOnline') },
] as const
function cycleSort(field: string) {
  if (sortField.value !== field) {
    sortField.value = field
    sortOrder.value = 1
  } else if (sortOrder.value === 1) {
    sortOrder.value = -1
  } else {
    sortField.value = undefined
    sortOrder.value = undefined
  }
  first.value = 0
}

function onSort(e: DataTableSortEvent) {
  sortField.value = (e.sortField as string) || undefined
  sortOrder.value = e.sortOrder ?? undefined
}

async function loadLayout() {
  try {
    layout.value = await usersApi.layout()
    guideVisible.value = !layout.value.guide_seen
  } catch {
    // Not fatal: the list keeps the panel's order and the guide waits for the next visit.
  }
}

/** Shown at once, then saved; on failure the saved layout comes back. */
async function saveLayout(next: UsersLayout) {
  layout.value = next
  try {
    layout.value = await usersApi.saveLayout(next)
  } catch (err) {
    toast.add({ severity: 'error', summary: t('common.saveFailed'), detail: apiErrorMessage(err), life: 5000 })
    await loadLayout()
  }
}

/** From the tag menu's "Pin" entry. */
function setPinned(u: Row, on: boolean) {
  if (on !== isPinned(u)) void saveLayout(togglePin(layout.value, orderedRows.value.map((r) => r.uuid), u.uuid))
}

/**
 * Moving a user, live, by its handle: a table row (desktop) or a card (phones), within the rows shown together (the
 * page, or one admin's group), to the place of `keys[to]`.
 */
const userDrag = useDragSort({
  // (moved straight on the rows/cards: the card window holds still while an item moves, useWindowSlice `hold`; the
  // virtual table's own wheel is held meanwhile; only the rows/cards on screen take part)
  // A card carries the key; in the table the handle does, and the row moves.
  item: (key) => {
    const el = document.querySelector<HTMLElement>(`[data-drag-key="${key}"]`)
    return el?.closest<HTMLElement>('tr') ?? el
  },
  onDrop: (keys, from, to) => {
    const moved = groupByOwner.value ? [...rows.value].sort((a, b) => a.owner_key.localeCompare(b.owner_key)) : [...rows.value]
    const a = moved.findIndex((u) => u.uuid === keys[from])
    const b = moved.findIndex((u) => u.uuid === keys[to])
    if (a < 0 || b < 0) return false
    moved.splice(b, 0, ...moved.splice(a, 1))
    const taken = applyReorder(moved, b)
    // users that came live during the drag carry the old order: the next push brings the new one
    if (taken) held = null
    return taken
  },
})
const cardKeys = computed(() => cardItems.value.map((item) => item.key))
/** "All" on a phone used to mount every card. Past VIRTUAL_AFTER, only the cards on screen exist; the list keeps its full height. */
const cardSlice = useWindowSlice(cardKeys, {
  enabled: computed(() => !paged.value && cardKeys.value.length > VIRTUAL_AFTER),
  estimate: (key) => (key.startsWith('h:') ? 40 : 118),
  gap: 6,
  hold: userDrag.moving,
})
const cardListEl = cardSlice.root
const cardVirtual = cardSlice.virtual
const cardTotal = cardSlice.total
/** Built once per list change, not on every scroll frame. */
const cardByKey = computed(() => new Map(cardItems.value.map((item) => [item.key, item])))
const shownCards = computed(() => {
  const byKey = cardByKey.value
  const out: (CardItem & { top: number })[] = []
  for (const slot of cardSlice.slots.value) {
    const item = byKey.get(slot.key)
    if (item) out.push({ ...item, top: slot.top })
  }
  return out
})
function measureCard(key: string, el: unknown) {
  cardSlice.measure(key, el instanceof Element ? el : null)
}
function cardPlace(top: number): Record<string, string> | undefined {
  return cardVirtual.value ? { top: `${top}px` } : undefined
}
function cardBox(top: number, extra?: Record<string, string>): Record<string, string> | undefined {
  const placed = cardPlace(top)
  return extra ? { ...placed, ...extra } : placed
}
/** A drag needs every moved card in the DOM. On the windowed list that is the cards currently on screen, and the drop still lands in the full order. */
function cardDragKeys(user: Row): string[] {
  const group = cardGroups.value.find((g) => g.users.some((row) => row.uuid === user.uuid))
  const all = (group?.users ?? [user]).map((row) => row.uuid)
  if (!cardVirtual.value) return all
  const mounted = new Set(shownCards.value.flatMap((entry) => (entry.kind === 'user' ? [entry.key] : [])))
  const visible = all.filter((key) => mounted.has(key))
  return visible.includes(user.uuid) ? visible : [user.uuid]
}
/** A table row's handle: the rows of this page (of the same admin, when grouped), in their order on screen. */
function startRowDrag(e: PointerEvent, u: Row) {
  const owner = new Map(rows.value.map((r) => [r.uuid, r.owner_key]))
  // only the rows on screen (the virtual table also mounts some above and below its box, out of sight)
  // (and not those under its sticky header)
  const scroller = (e.currentTarget as HTMLElement).closest<HTMLElement>('.p-virtualscroller')
  const box = scroller?.getBoundingClientRect()
  const top = Math.max(box?.top ?? 0, scroller?.querySelector('thead')?.getBoundingClientRect().bottom ?? 0)
  const keys = [...document.querySelectorAll<HTMLElement>('.users-table [data-drag-key]')]
    .filter((el) => {
      if (!box) return true
      const r = el.getBoundingClientRect()
      return r.bottom > top && r.top < box.bottom
    })
    .map((el) => el.dataset.dragKey!)
    .filter((k) => !groupByOwner.value || owner.get(k) === u.owner_key)
  userDrag.start(e, u.uuid, keys)
}
function dragOffHint() {
  toast.add({ severity: 'info', summary: t('users.layout.dragOff'), life: 4000 })
}

/**
 * A drag result (the listed users in their new order; `dropIndex`: where the moved one landed) saved as the order.
 * False when the move is not allowed (a hint says why).
 */
function applyReorder(moved: Row[], dropIndex: number): boolean {
  let shown = moved.map((u) => u.uuid)
  if (groupByOwner.value) {
    // Grouped by admin: a user moves only among the users of the same admin. The list comes sorted by admin, so
    // a drop into another group shows as a different admin sequence.
    const before = [...rows.value].sort((a, b) => a.owner_key.localeCompare(b.owner_key)).map((u) => u.owner_key)
    if (moved.some((u, i) => u.owner_key !== before[i])) {
      toast.add({ severity: 'info', summary: t('users.layout.crossOwners'), life: 5000 })
      return false
    }
    const group = moved[dropIndex]!.owner_key
    shown = moved.filter((u) => u.owner_key === group).map((u) => u.uuid)
  }
  const next = reorder(layout.value, orderedRows.value.map((r) => r.uuid), shown)
  if (!next) {
    toast.add({ severity: 'info', summary: t('users.layout.crossGroups'), life: 5000 })
    return false
  }
  void saveLayout(next)
  return true
}

function onGuideSeen() {
  void saveLayout({ ...layout.value, guide_seen: true })
}

/** The Name column's edge moved: keep the Usage column's new width (it is the next column, in either direction). */
/** True while the Name column's edge is dragged: no text selection across the rows meanwhile. */
const resizing = ref(false)
/**
 * The browser starts a text selection on the resizer's mousedown (PrimeVue does not prevent it), and it then
 * spreads over every row the pointer passes. Prevent it on that mousedown: PrimeVue still gets the event.
 */
function onTableMouseDown(e: MouseEvent) {
  if ((e.target as HTMLElement | null)?.closest('.p-datatable-column-resizer')) {
    e.preventDefault()
    window.getSelection()?.removeAllRanges()
  }
}
function onColumnResize(e: DataTableColumnResizeEndEvent) {
  resizing.value = false
  window.getSelection()?.removeAllRanges()
  const usage = (e.element as HTMLElement).nextElementSibling as HTMLElement | null
  if (usage?.offsetWidth) usageWidthPx.value = Math.round(usage.offsetWidth)
}

/** The picked uuids: a lookup per row instead of a scan of the selection (thousands of rows × thousands picked). */
const selectedSet = computed(() => new Set(selected.value.map((s) => s.uuid)))
function isSelected(u: Row): boolean {
  return selectedSet.value.has(u.uuid)
}

/** Every user the filter / search shows (not only this page). */
const allPicked = computed(() => rows.value.length > 0 && rows.value.every((u) => isSelected(u)))
const somePicked = computed(() => rows.value.some((u) => isSelected(u)))

/** Picks (or drops) these users, keeping the rest of the selection as it is. */
function toggleUsers(list: Row[], on: boolean) {
  const shown = new Set(list.map((u) => u.uuid))
  const others = selected.value.filter((s) => !shown.has(s.uuid))
  selected.value = on ? [...others, ...list] : others
}
function toggleAll(on: boolean) {
  toggleUsers(rows.value, on)
}

/** The users of the page on screen (10, 50… as the page size says); every user the filter shows when not paged. */
const pageSet = computed<Row[]>(() => (paged.value ? pageRows.value : rows.value))
const pagePicked = computed(() => pageSet.value.length > 0 && pageSet.value.every((u) => isSelected(u)))
const pageSome = computed(() => pageSet.value.some((u) => isSelected(u)))
function togglePage(on: boolean) {
  toggleUsers(pageSet.value, on)
}

/** The header checkbox: the users of this page only; every page is the bulk bar's count. */
function onSelectAllChange(e: { checked: boolean }) {
  togglePage(e.checked)
}

function toggleSelect(u: Row, on: boolean) {
  selected.value = on ? [...selected.value, u] : selected.value.filter((s) => s.uuid !== u.uuid)
}

async function load(silent = false) {
  if (!silent) loading.value = true
  loadError.value = null
  try {
    state.value = keepPendingTags(await usersApi.list())
    const keep = new Set(state.value.users.map((u) => u.uuid))
    selected.value = selected.value.filter((s) => keep.has(s.uuid))
    now.value = Date.now()
  } catch (err) {
    if (!silent) loadError.value = apiErrorMessage(err) || t('common.loadFailed')
  } finally {
    loading.value = false
  }
}

async function refresh() {
  refreshing.value = true
  await load(true)
  refreshing.value = false
}

/** Replace one row with the server's version after a change. */
function replaceRow(user: UserDetail) {
  if (!state.value) return
  const row: UserRow = { ...user, additional_configs: user.additional_configs.length }
  const i = state.value.users.findIndex((u) => u.uuid === user.uuid)
  if (i >= 0) state.value.users[i] = row
  else state.value.users.unshift(row)
}

async function patch(u: UserRow, payload: UserPayload, done?: string) {
  if (readOnly.value) return
  try {
    replaceRow(await usersApi.update(u.uuid, payload))
    if (done) toast.add({ severity: 'success', summary: done, life: 2500 })
  } catch (err) {
    toast.add({ severity: 'error', summary: t('common.saveFailed'), detail: apiErrorMessage(err), life: 6000 })
    await load(true)
  }
}

/** Inline edits: each editor may change more than its own field (name + note, limit + reset period). */
const INLINE_FIELDS = ['name', 'comment', 'usage_limit_GB', 'mode', 'package_days'] as const
function onCellEdit(e: DataTableCellEditCompleteEvent) {
  const { data, newData } = e as DataTableCellEditCompleteEvent & { newData: Row }
  const payload: Record<string, unknown> = {}
  for (const key of INLINE_FIELDS) {
    const value = (newData as Record<string, unknown>)[key]
    if (value !== (data as Record<string, unknown>)[key]) payload[key] = value
  }
  if (!Object.keys(payload).length || ('name' in payload && !String(payload.name ?? '').trim())) return
  void patch(data as Row, payload as UserPayload)
}

function quick(u: UserRow, action: 'reset_usage' | 'reset_days') {
  void patch(u, { [action]: true }, t(`users.done.${action}`, { name: u.name }))
}

function openAdd() {
  if (readOnly.value) return
  editingUser.value = null
  formFocus.value = null
  formVisible.value = true
}
function openBulkCreate() {
  if (readOnly.value || (state.value && !state.value.can_add)) return
  bulkCreateVisible.value = true
}
/** Thousands of new users at once: one pass over the list (replaceRow per user searched it every time). */
/** New users on top of the list, or at the end ("… at end" in the add buttons' menus): saved in this admin's order. */
function placeAdded(uuids: string[], atEnd: boolean) {
  const next = placeNew(layout.value, uuids, atEnd)
  if (next) void saveLayout(next)
}
function onBulkCreated(users: UserDetail[], atEnd: boolean) {
  if (!state.value || !users.length) return
  placeAdded(users.map((u) => u.uuid), atEnd)
  const fresh = new Map(users.map((user): [string, UserRow] => [user.uuid, { ...user, additional_configs: user.additional_configs.length }]))
  const kept = state.value.users.map((u) => {
    const row = fresh.get(u.uuid)
    if (row) fresh.delete(u.uuid)
    return row ?? u
  })
  // New ones on top, newest first, as replaceRow's unshift left them
  state.value.users = [...[...fresh.values()].reverse(), ...kept]
}
/** Tap the usage or the remaining time to edit just that; not while cells are edited in place. */
function openQuick(u: UserRow, focus: 'usage' | 'time') {
  if (inlineEdit.value) return
  openEdit(u, focus)
}

// Long press on the remaining time: the exact date (Persian calendar in Persian).
let pressTimer: number | undefined
let longPressed = false
function pressStart(u: UserRow) {
  longPressed = false
  window.clearTimeout(pressTimer)
  pressTimer = window.setTimeout(() => {
    longPressed = true
    toast.add({ severity: 'info', summary: exactExpire(u), detail: u.package_days >= UNLIMITED_DAYS ? undefined : expireTitle(u), life: 5000 })
  }, 500)
}
function pressEnd() {
  window.clearTimeout(pressTimer)
}
function expireClick(u: UserRow) {
  // The press that just showed the date is not also a tap
  if (longPressed) {
    longPressed = false
    return
  }
  openQuick(u, 'time')
}
function exactExpire(u: UserRow): string {
  if (u.package_days >= UNLIMITED_DAYS) return t('users.noTimeLimit')
  if (!u.expire_date) return t('users.form.notStartedHint')
  return exactDate(u.expire_date, locale.value)
}

function openEdit(u: UserRow, focus: 'usage' | 'time' | null = null) {
  if (readOnly.value) return
  formFocus.value = focus
  editingUser.value = u
  formVisible.value = true
}
function openLink(u: UserRow) {
  linkUser.value = u
  linkVisible.value = true
}
function onSaved(user: UserDetail, created: boolean, atEnd: boolean) {
  replaceRow(user)
  if (created) placeAdded([user.uuid], atEnd)
  toast.add({ severity: 'success', summary: created ? t('users.added', { name: user.name }) : t('users.saved', { name: user.name }), life: 3000 })
  if (created) {
    linkUser.value = { ...user, additional_configs: user.additional_configs.length }
    linkVisible.value = true
  }
}

function openMenu(e: Event, u: UserRow) {
  menuUser.value = u
  rowMenu.value?.toggle(e)
}
const menuItems = computed<MenuItem[]>(() => {
  const u = menuUser.value
  if (!u) return []
  if (readOnly.value) return [{ label: t('users.showLink'), icon: 'pi pi-qrcode', command: () => openLink(u) }]
  return [
    { label: t('common.edit'), icon: 'pi pi-pencil', command: () => openEdit(u) },
    { label: t('users.showLink'), icon: 'pi pi-qrcode', command: () => openLink(u) },
    { separator: true },
    { label: u.enable ? t('users.bulk.disable') : t('users.bulk.enable'), icon: u.enable ? 'pi pi-ban' : 'pi pi-check-circle', command: () => patch(u, { enable: !u.enable }) },
    { label: t('users.form.resetUsage'), icon: 'pi pi-refresh', disabled: !u.current_usage_GB, command: () => quick(u, 'reset_usage') },
    { label: t('users.form.resetDays'), icon: 'pi pi-replay', disabled: !u.start_date, command: () => quick(u, 'reset_days') },
    { separator: true },
    { label: t('common.delete'), icon: 'pi pi-trash', class: 'u-menu--danger', command: () => confirmDelete(u) },
  ]
})

function confirmDelete(u: UserRow) {
  if (readOnly.value) return
  dangerConfirm({
    header: t('users.deleteTitle', { name: u.name }),
    message: t('users.deleteMessage'),
    acceptLabel: t('common.delete'),
    accept: async () => {
      try {
        await usersApi.remove(u.uuid)
        if (state.value) state.value.users = state.value.users.filter((x) => x.uuid !== u.uuid)
        toast.add({ severity: 'success', summary: t('users.deleted', { name: u.name }), life: 3000 })
      } catch (err) {
        toast.add({ severity: 'error', summary: t('common.saveFailed'), detail: apiErrorMessage(err), life: 6000 })
      }
    },
  })
}

// "Add limits": data and days added to every selected user (10 GB and 7 days to start with).
const limitsVisible = ref(false)
const limitsGb = ref<number | null>(10)
const limitsDays = ref<number | null>(7)
const limitsBusy = ref(false)
function openAddLimits() {
  limitsGb.value = 10
  limitsDays.value = 7
  limitsVisible.value = true
}
async function applyLimits() {
  // leave the field being typed in first, so its value is brought into its min / max (a tap on the button does not
  // move the focus on iOS)
  if (document.activeElement instanceof HTMLInputElement) document.activeElement.blur()
  if ((!limitsGb.value && !limitsDays.value) || limitsBusy.value || bulkBusy.value) return
  limitsBusy.value = true
  bulkBusy.value = 'add_limits'
  bulkBusyCount.value = selected.value.length
  try {
    const { count, activating } = await usersApi.bulk('add_limits', selected.value.map((u) => u.uuid), limitsDays.value ?? 0, limitsGb.value ?? 0)
    bulkDoneToast(t('users.bulkDone.add_limits', { n: count }, count), activating)
    limitsVisible.value = false
    await load(true)
  } catch (err) {
    toast.add({ severity: 'error', summary: t('common.saveFailed'), detail: apiErrorMessage(err), life: 6000 })
  } finally {
    limitsBusy.value = false
    bulkBusy.value = null
  }
}

/** The bulk action running now (its button spins, the others wait) and on how many users. */
const bulkBusy = ref<BulkAction | 'tag' | null>(null)
const bulkBusyCount = ref(0)
/** The buttons of the bulk bar that run one action directly (add limits, tag and delete have their own). */
const BULK_BUTTONS: { action: BulkAction; icon: string }[] = [
  { action: 'enable', icon: 'pi pi-check-circle' },
  { action: 'disable', icon: 'pi pi-ban' },
  { action: 'reset_usage', icon: 'pi pi-refresh' },
  { action: 'reset_days', icon: 'pi pi-replay' },
]
async function whileBulk(action: BulkAction | 'tag', n: number, work: () => Promise<void>) {
  bulkBusy.value = action
  bulkBusyCount.value = n
  try {
    await work()
  } finally {
    bulkBusy.value = null
  }
}

/** Done; for many users the servers still get the change for a minute or two, and the toast says so. */
function bulkDoneToast(summary: string, activating: boolean) {
  toast.add(activating ? { severity: 'success', summary, detail: t('users.bulkActivating'), life: 8000 } : { severity: 'success', summary, life: 3000 })
}

function bulk(action: BulkAction) {
  if (readOnly.value || bulkBusy.value) return
  const uuids = selected.value.map((u) => u.uuid)
  const n = uuids.length
  const run = (days?: number) =>
    whileBulk(action, n, async () => {
      try {
        const { count, activating } = await usersApi.bulk(action, uuids, days)
        // The list is reloaded before the bar is free again, so what it shows is the result
        await load(true)
        bulkDoneToast(t(`users.bulkDone.${action}`, { n: count }, count), activating)
        if (action === 'delete') selected.value = []
      } catch (err) {
        toast.add({ severity: 'error', summary: t('common.saveFailed'), detail: apiErrorMessage(err), life: 6000 })
      }
    })
  if (action === 'add_days') return void run(7)
  if (action === 'delete' || action === 'reset_usage' || action === 'reset_days' || action === 'disable') {
    dangerConfirm({
      header: t(`users.bulkConfirm.${action}`, { n }, n),
      message: t(`users.bulkConfirmText.${action}`),
      acceptLabel: t(`users.bulk.${action}`),
      accept: () => run(),
    })
    return
  }
  void run()
}

/** Users from the live channel: pushed when users or admins change (usage too), at least every `autoRefresh` seconds. While a user is
 * being edited, or one is dragged (its rows measured at the pick-up), the latest is kept aside and shown afterwards. */
let feed: Subscription | null = null
let held: UsersState | null = null

/** An account whose tags are being saved keeps the ones wanted: a list read before the save would bring the old ones
 *  back (and the next click would save from them). */
function keepPendingTags(next: UsersState): UsersState {
  if (!next.users.some((u) => pendingTags(u.uuid))) return next
  return { ...next, users: next.users.map((u) => { const ids = pendingTags(u.uuid); return ids ? { ...u, tags: ids } : u }) }
}

function takeLive(next: UsersState) {
  if (formVisible.value || bulkCreateVisible.value || inlineEdit.value || userDrag.lifted.value !== null) {
    held = next
    return
  }
  held = null
  state.value = keepPendingTags(next)
  const keep = new Set(next.users.map((u) => u.uuid))
  selected.value = selected.value.filter((s) => keep.has(s.uuid))
  now.value = Date.now()
}

watch(
  () => !formVisible.value && !bulkCreateVisible.value && !inlineEdit.value && userDrag.lifted.value === null,
  (free) => {
    if (free && held) takeLive(held)
  },
)

function startFeed() {
  feed?.stop()
  feed = autoRefresh.value > 0 ? liveWatch<UsersState>('users/', { intervalMs: autoRefresh.value * 1000, tags: ['user', 'admin_user'], onData: takeLive }) : null
}
watch(autoRefresh, startFeed)

onMounted(async () => {
  narrowQuery.addEventListener('change', onNarrow)
  startFeed()
  await Promise.all([load(), loadLayout()])
  timer = window.setInterval(() => (now.value = Date.now()), 60_000) // "days left" and "last online" move on between updates
})
onBeforeUnmount(() => {
  narrowQuery.removeEventListener('change', onNarrow)
  feed?.stop()
  window.clearInterval(timer)
})
</script>

<style scoped>
.users-head {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-start;
  justify-content: space-between;
  gap: 0 1rem;
}
.users-head__add {
  display: inline-flex;
  align-items: stretch;
  margin-bottom: 1.25rem;
  border-radius: var(--p-button-border-radius, 6px);
  overflow: hidden;
}
.users-head__add-main {
  border-start-end-radius: 0 !important;
  border-end-end-radius: 0 !important;
}
.users-head__add-more {
  width: 2.5rem;
  min-width: 2.5rem;
  padding-inline: 0;
  border-start-start-radius: 0 !important;
  border-end-start-radius: 0 !important;
  border-inline-start: 1px solid color-mix(in srgb, #fff 28%, transparent);
}
.sr-only {
  position: absolute;
  width: 1px;
  height: 1px;
  overflow: hidden;
  clip: rect(0 0 0 0);
}

/* Filter chips */
.users-filters {
  display: flex;
  flex-wrap: wrap;
  gap: 0.45rem;
  margin-bottom: 0.85rem;
}
.users-tagfilter {
  flex: none;
  min-width: 8.5rem;
  border-radius: 12px;
}
.users-filter {
  --tone: var(--p-primary-color);
  display: inline-flex;
  align-items: center;
  gap: 0.4rem;
  padding: 0.4rem 0.75rem;
  border-radius: 12px;
  border: 1px solid var(--p-content-border-color);
  background: var(--p-content-background);
  color: var(--p-text-muted-color);
  font: inherit;
  font-size: 0.84rem;
  cursor: pointer;
  transition:
    border-color 0.15s ease,
    background-color 0.15s ease,
    transform 0.15s ease;
}
.users-filter:hover {
  transform: translateY(-1px);
  border-color: var(--tone);
}
.users-filter i {
  color: var(--tone);
}
.users-filter b {
  color: var(--p-text-color);
}
.users-filter--on {
  border-color: var(--tone);
  background: color-mix(in srgb, var(--tone) 11%, var(--p-content-background));
  color: var(--p-text-color);
  box-shadow: inset 0 0 0 1px var(--tone);
}
.users-filter--active {
  --tone: var(--p-green-500, #22c55e);
}
.users-filter--expiring,
.users-filter--data_low {
  --tone: var(--p-amber-500, #f59e0b);
}
.users-filter--unseen_week {
  --tone: var(--p-violet-500, #8b5cf6);
}
.users-filter--not_started {
  --tone: var(--p-sky-500, #0ea5e9);
}
.users-filter--no_data {
  --tone: var(--p-orange-500, #f97316);
}
.users-filter--expired {
  --tone: var(--p-red-500, #ef4444);
}
.users-filter--disabled {
  --tone: var(--p-surface-500, #64748b);
}

/* Toolbar */
.users-bar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.6rem 1rem;
  padding: 0.55rem 0.75rem;
  margin-bottom: 0.85rem;
  border-radius: 14px;
  background: var(--p-content-background);
  border: 1px solid var(--p-content-border-color);
}
.users-bar__find {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  flex: 1 1 18rem;
  max-width: 29rem;
  min-width: 0;
}
.users-bar__search {
  flex: 1;
  min-width: 0;
}
.users-refresh {
  display: inline-flex;
  flex-shrink: 0;
  align-items: stretch;
  height: 2.5rem;
  border: 1px solid var(--p-content-border-color);
  border-radius: 999px;
  overflow: hidden;
  color: var(--p-text-muted-color);
}
.users-refresh button {
  display: inline-flex;
  align-items: center;
  gap: 0.25rem;
  border: 0;
  background: transparent;
  color: inherit;
  font: inherit;
  cursor: pointer;
  transition: background 0.15s, color 0.15s;
}
.users-refresh button:hover:not(:disabled) {
  background: var(--p-content-hover-background);
  color: var(--p-text-color);
}
.users-refresh button:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: -2px;
}
.users-refresh__now {
  padding: 0 0.75rem;
}
.users-refresh__every {
  padding: 0 0.6rem 0 0.5rem;
  border-inline-start: 1px solid var(--p-content-border-color) !important;
  font-size: 0.8rem;
  font-variant-numeric: tabular-nums;
}
.users-refresh__every .pi {
  font-size: 0.7rem;
}
.users-refresh.is-auto .users-refresh__every {
  color: var(--p-primary-color);
}
.users-bar__clear {
  cursor: pointer;
}
.users-bar__options {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.4rem 1rem;
  margin-inline-start: auto;
}
.users-bar__page {
  min-width: 6rem;
}
.users-check {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  font-size: 0.86rem;
  cursor: pointer;
  user-select: none;
}

/* Bulk actions */
.users-bulk {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 0.5rem 1rem;
  padding: 0.6rem 0.9rem;
  margin-bottom: 0.85rem;
  border-radius: 14px;
  border: 1px solid color-mix(in srgb, var(--p-primary-color) 40%, transparent);
  background: color-mix(in srgb, var(--p-primary-color) 7%, var(--p-content-background));
}
.users-bulk__count {
  display: inline-flex;
  align-items: center;
  gap: 0.45rem;
  font-weight: 600;
  color: var(--p-primary-color);
}
.users-bulk__all {
  padding: 0.25rem 0.6rem 0.25rem 0.35rem;
  border: 0;
  border-radius: 999px;
  background: none;
  font: inherit;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.2s;
}
.users-bulk__all:hover,
.users-bulk__all:focus-visible {
  background: color-mix(in srgb, var(--p-primary-color) 10%, transparent);
}
.users-bulk__box {
  display: inline-grid;
  place-items: center;
  width: 1.15rem;
  height: 1.15rem;
  border: 1.5px solid var(--p-primary-color);
  border-radius: 0.35rem;
  color: var(--p-primary-color);
  font-size: 0.65rem;
  transition:
    background 0.2s,
    color 0.2s;
}
.users-bulk__box.is-on {
  background: var(--p-primary-color);
  color: var(--p-primary-contrast-color);
}
.users-bulk__all-hint {
  color: var(--p-text-muted-color);
  font-weight: 500;
  text-decoration: underline;
  text-decoration-color: color-mix(in srgb, currentColor 40%, transparent);
  text-underline-offset: 0.2em;
}
.users-bulk__count--busy {
  color: var(--p-text-color);
}
.users-bulk__spinner {
  width: 1rem;
  height: 1rem;
}
.users-bulk__actions {
  display: flex;
  flex-wrap: wrap;
  gap: 0.4rem;
}

.users-card {
  padding: 0.35rem;
  border-radius: 16px;
  background: var(--p-content-background);
  border: 1px solid var(--p-content-border-color);
  overflow: hidden;
}
.users-table :deep(.p-datatable-thead > tr > th) {
  font-size: 0.76rem;
  font-weight: 600;
  text-transform: uppercase;
  letter-spacing: 0.04em;
  color: var(--p-text-muted-color);
}
.users-table :deep(.p-datatable-tbody > tr > td) {
  padding-block: 0.5rem;
  vertical-align: middle;
}
/* "All" virtualizes the body. Every row is this tall, and the scroller steps by the same amount (`rowPx`). */
.users-card--virtual :deep(.p-datatable-tbody > tr) {
  height: var(--u-row);
}
.users-card--virtual :deep(.p-datatable-tbody > tr > td) {
  height: var(--u-row);
  box-sizing: border-box;
  overflow: hidden;
}
.users-table :deep(tr.u-row--disabled > td:not(:first-child)) {
  opacity: 0.6;
}
.users-group {
  display: flex;
  align-items: center;
  gap: 0.5rem;
  font-size: 0.88rem;
}
.users-group i {
  color: var(--p-primary-color);
}
.users-group--card {
  margin: 0.5rem 0.2rem 0.1rem;
}
.users-empty {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 0.6rem;
  padding: 2rem 1rem;
  color: var(--p-text-muted-color);
}
.users-empty > i {
  font-size: 1.6rem;
  color: var(--p-primary-color);
}

/* Id cell: small, quiet, aligned digits */
.u-id {
  display: inline-block;
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
  font-size: 0.78rem;
  font-variant-numeric: tabular-nums;
  color: var(--p-text-muted-color);
}

/* Status: icon only */
.u-state {
  --tone: var(--p-green-500, #22c55e);
  display: inline-grid;
  place-items: center;
  width: 1.9rem;
  height: 1.9rem;
  flex-shrink: 0;
  border-radius: 50%;
  color: var(--tone);
  background: color-mix(in srgb, var(--tone) 14%, transparent);
}
.u-state i {
  font-size: 0.85rem;
}
.u-state--no_data {
  --tone: var(--p-orange-500, #f97316);
}
.u-state--expired {
  --tone: var(--p-red-500, #ef4444);
}
.u-state--disabled {
  --tone: var(--p-surface-500, #64748b);
}

/* Name cell: name + link button, note below */
.al-hint,
.al-note {
  color: var(--p-text-muted-color);
}
.al-hint {
  margin: 0 0 1rem;
  font-size: 0.85rem;
}
.al-form {
  display: flex;
  flex-direction: column;
  gap: 0.9rem;
}
.al-field {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
}
.u-idhead {
  font-weight: 600;
  color: var(--p-text-muted-color);
}
.u-namecell {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  min-width: 0;
}
.u-namecell .u-who {
  flex: 1 1 auto;
}
/* One line, never taller than the row: it only uses the room right of the name */
.u-extras {
  display: flex;
  flex: none;
  flex-wrap: nowrap;
  gap: 0.3rem;
  margin-inline-start: auto;
}
.u-extra {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  padding: 0.05rem 0.5rem;
  border-radius: 999px;
  border: 1px solid var(--p-content-border-color);
  font-size: 0.72rem;
  line-height: 1.5;
  white-space: nowrap;
  color: var(--p-text-muted-color);
}
.u-extra i {
  font-size: 0.7rem;
}
.u-extra--outbound i {
  color: var(--p-sky-500, #0ea5e9);
}
.u-extra--subs i {
  color: var(--p-violet-500, #8b5cf6);
}
.u-extra--note {
  padding-inline: 0.35rem;
}
.u-extra--note i {
  font-size: 0.75rem;
  color: #b45309;
}
.u-extra--action {
  border: 0;
  font: inherit;
  cursor: pointer;
  transition:
    background 0.15s,
    color 0.15s;
}
.u-extra--action:hover,
.u-extra--action:focus-visible {
  background: color-mix(in srgb, #2aabee 18%, transparent);
  color: #1e88c7;
  outline: none;
}
.u-extra--telegram i {
  color: var(--p-blue-500, #3b82f6);
}
@media (max-width: 1100px) {
  .u-extras {
    display: none;
  }
}
.u-who {
  /* The note sits beside the name when there is room, and wraps under it when there is not */
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  column-gap: 0.6rem;
  row-gap: 0.1rem;
  min-width: 0;
  max-width: 32rem;
}
.u-who__line {
  display: flex;
  align-items: center;
  gap: 0.15rem;
  min-width: 0;
}
.u-who__name {
  min-width: 0;
  padding: 0;
  border: 0;
  background: none;
  color: inherit;
  font: inherit;
  font-weight: 600;
  text-align: start;
  cursor: pointer;
  overflow: hidden;
  overflow: clip visible; /* cut sideways only, not the tails of Persian letters */
  text-overflow: ellipsis;
  white-space: nowrap;
}
.u-who__name:hover {
  color: var(--p-primary-color);
}
.u-who__link {
  flex-shrink: 0;
  width: 1.8rem !important;
  height: 1.8rem !important;
  margin-inline-end: 0.2rem;
}
.u-who__note {
  flex: 1 1 6rem;
  min-width: 0;
}
.u-who__note,
.u-who__uuid {
  max-width: 100%;
  font-size: 0.75rem;
  color: var(--p-text-muted-color);
  overflow: hidden;
  overflow: clip visible; /* cut sideways only, not the tails of Persian letters */
  text-overflow: ellipsis;
  white-space: nowrap;
  text-align: start;
}
.u-who__uuid {
  /* its own line, aligned under the name past the QR button */
  flex-basis: 100%;
  padding-inline-start: 2rem;
}
.u-who__uuid {
  font-family: ui-monospace, SFMono-Regular, Menlo, monospace;
}
:deep(.u-mark) {
  padding: 0 0.1rem;
  border-radius: 3px;
  color: inherit;
  background: color-mix(in srgb, var(--p-amber-400, #fbbf24) 45%, transparent);
}

.u-tone--ok {
  --tone: var(--p-green-600, #16a34a);
}
.u-tone--warn {
  --tone: var(--p-amber-600, #d97706);
}
.u-tone--danger {
  --tone: var(--p-red-500, #ef4444);
}
.u-tone--muted {
  --tone: var(--p-text-muted-color);
}
.u-usage {
  display: flex;
  flex-direction: column;
  gap: 0.3rem;
  /* The whole column: the bar grows and shrinks with it when the Name column's edge is dragged. */
  width: 100%;
  min-width: 8rem;
}
.u-usage > :first-child {
  width: 100%;
}
.u-reset {
  display: inline-flex;
  align-items: center;
  align-self: flex-start;
  gap: 0.3rem;
  padding: 0.05rem 0.5rem;
  border-radius: 999px;
  font-size: 0.7rem;
  font-weight: 600;
  white-space: nowrap;
  color: var(--p-primary-color);
  background: color-mix(in srgb, var(--p-primary-color) 10%, transparent);
}
.u-reset i {
  font-size: 0.6rem;
}
.u-edit-usage {
  display: flex;
  align-items: center;
  gap: 0.3rem;
}
.u-edit-mode {
  min-width: 7.5rem;
}
.u-expire-head {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
}
.u-date-toggle {
  display: grid;
  place-items: center;
  width: 1.4rem;
  height: 1.4rem;
  padding: 0;
  border: 0;
  border-radius: 6px;
  background: transparent;
  color: var(--p-text-muted-color);
  cursor: pointer;
}
.u-date-toggle i {
  font-size: 0.72rem;
}
.u-date-toggle:hover,
.u-date-toggle--on {
  color: var(--p-primary-color);
  background: color-mix(in srgb, var(--p-primary-color) 12%, transparent);
}
.u-expire {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  padding: 0.12rem 0.5rem;
  border-radius: 8px;
  font-size: 0.8rem;
  font-weight: 600;
  white-space: nowrap;
  color: var(--tone);
  background: color-mix(in srgb, var(--tone) 11%, transparent);
}
.u-expire i {
  font-size: 0.7rem;
}
.u-expire--btn {
  border: 0;
  font: inherit;
  font-size: 0.78rem;
  font-weight: 600;
  cursor: pointer;
}
.u-online {
  display: inline-flex;
  align-items: center;
  gap: 0.35rem;
  font-size: 0.8rem;
  white-space: nowrap;
  color: var(--tone);
}
.u-online i {
  font-size: 0.7rem;
}
.u-dot {
  position: relative;
  width: 0.5rem;
  height: 0.5rem;
  border-radius: 50%;
  background: var(--p-green-500, #22c55e);
}
.u-dot::after {
  content: '';
  position: absolute;
  inset: 0;
  border-radius: 50%;
  background: inherit;
  animation: u-ping 1.8s cubic-bezier(0, 0, 0.2, 1) infinite;
}
.u-actions {
  display: flex;
}
/* Dragging the column edge: no blue text selection over the rows and cells. */
.users-table--resizing,
.users-table--resizing :deep(*) {
  user-select: none;
  -webkit-user-select: none;
}
/* PrimeVue puts a resizer on every column: only the Name column's edge (shared with Usage) keeps one. */
.users-table :deep(th:not(.u-th-name) > .p-datatable-column-resizer) {
  display: none;
}
.users-table :deep(.u-th-name > .p-datatable-column-resizer) {
  border-radius: 4px;
  transition: background-color 0.15s ease;
}
.users-table :deep(.u-th-name > .p-datatable-column-resizer:hover) {
  background: color-mix(in srgb, var(--p-primary-color) 35%, transparent);
}
/* Drag handle: the admin's order; muted (and a hint why) while a sort or grouping orders the rows */
.users-table :deep(.u-drag-cell) {
  padding-inline: 0.25rem;
  text-align: center;
}
.u-drag {
  color: var(--p-text-muted-color);
  cursor: grab;
}
.u-drag--off {
  cursor: help;
  opacity: 0.3;
}
/* A row moved by its handle: it rides above the others (which slide to make room) and glides into place */
.u-drag:not(.u-drag--off) {
  touch-action: none;
}
.users-table--moving {
  user-select: none;
  -webkit-user-select: none;
}
.users-table--moving :deep(tbody > tr) {
  transition: translate 0.2s ease;
}
.users-table--moving :deep(tr.u-row--lifted) {
  position: relative;
  z-index: 5;
  cursor: grabbing;
  /* its own layer while it follows the pointer: the table is not repainted each frame */
  will-change: translate;
  box-shadow: 0 14px 30px -12px rgb(15 23 42 / 40%);
}
.users-table--moving :deep(tr.u-row--lifted > td) {
  background: var(--p-datatable-row-background, var(--p-content-background));
}
.users-table--moving :deep(tr.u-row--lifted .u-drag) {
  color: var(--p-primary-color);
  cursor: grabbing;
}
.users-table--moving :deep(tr.u-row--held),
.users-table--settling :deep(tbody > tr) {
  transition: none !important;
}
/* Pinned users: a light tint, and a line under the last one parts them from the rest */
.users-table :deep(tr.u-row--pinned > td) {
  background: color-mix(in srgb, var(--p-primary-color) 5%, transparent);
}
.users-table :deep(tr.u-row--pinned-last > td) {
  border-bottom: 2px solid color-mix(in srgb, var(--p-primary-color) 35%, transparent);
}

/* Cards (phones) */
/* Drag handle: the admin's order, as on the table. The page does not scroll from it, so a finger drags. */
.u-card__drag {
  flex-shrink: 0;
  display: grid;
  place-items: center;
  width: 1.5rem;
  height: 2.1rem;
  margin-inline: -0.2rem -0.25rem;
  color: var(--p-text-muted-color);
  cursor: grab;
  touch-action: none;
  user-select: none;
  -webkit-user-select: none;
  -webkit-touch-callout: none;
}
.u-card__drag--off {
  cursor: help;
  opacity: 0.3;
}
/* While a card is moved: it rides above the others, which slide to make room; on release it glides into place */
.u-cards--moving {
  user-select: none;
  -webkit-user-select: none;
}
.u-cards--moving .u-card {
  transition: translate 0.2s ease;
}
.u-cards--moving .u-card--lifted {
  z-index: 5;
  cursor: grabbing;
  will-change: translate;
  box-shadow: 0 18px 36px -14px rgb(15 23 42 / 45%);
}
.u-cards--moving .u-card--lifted .u-card__drag {
  color: var(--p-primary-color);
  cursor: grabbing;
}
.u-cards--moving .u-card--held,
.u-cards--settling .u-card {
  transition: none !important;
}
.u-cards {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
}
.u-cardlist {
  display: flex;
  flex-direction: column;
  gap: 0.4rem;
}
/* The windowed list is one tall box; each mounted card is placed at its real offset, so scrolling the page stays cheap. */
.u-cardlist--virtual {
  display: block;
  position: relative;
}
.u-cardlist--virtual > .u-card,
.u-cardlist--virtual > .users-group--card {
  position: absolute;
  inset-inline: 0;
  margin: 0;
}
.u-cardbar {
  display: flex;
  align-items: center;
  gap: 0.6rem;
  padding: 0.45rem 0.6rem 0.45rem 0.8rem;
  border-radius: 12px;
  border: 1px solid var(--p-content-border-color);
  background: var(--p-content-background);
}
.u-selectall {
  display: flex;
  flex: none;
  align-items: center;
  gap: 0.6rem;
  padding-inline-end: 0.6rem;
  border-inline-end: 1px solid var(--p-content-border-color);
  font-size: 0.88rem;
  font-weight: 500;
  cursor: pointer;
}
/* One line: what does not fit scrolls sideways, with the edge fading out. The fade is drawn over the strip, not a
   mask-image on it: phone browsers stop painting the page below a masked sideways scroller in RTL. */
.u-sorts-wrap {
  position: relative;
  flex: 1;
  min-width: 0;
}
.u-sorts-wrap::after {
  content: '';
  position: absolute;
  inset-block: 0;
  inset-inline-end: 0;
  width: 1rem;
  pointer-events: none;
  background: linear-gradient(to right, transparent, var(--p-content-background));
}
html[dir='rtl'] .u-sorts-wrap::after {
  background: linear-gradient(to left, transparent, var(--p-content-background));
}
.u-sorts {
  display: flex;
  gap: 0.3rem;
  overflow-x: auto;
  scrollbar-width: none;
}
.u-sorts::-webkit-scrollbar {
  display: none;
}
.u-sort {
  display: inline-flex;
  flex: none;
  align-items: center;
  gap: 0.3rem;
  padding: 0.25rem 0.55rem;
  border-radius: 999px;
  border: 1px solid var(--p-content-border-color);
  background: none;
  font: inherit;
  font-size: 0.75rem;
  font-weight: 500;
  white-space: nowrap;
  color: var(--p-text-muted-color);
  cursor: pointer;
}
.u-sort i {
  font-size: 0.7rem;
}
.u-sort--on {
  color: var(--p-primary-color);
  border-color: color-mix(in srgb, var(--p-primary-color) 45%, transparent);
  background: color-mix(in srgb, var(--p-primary-color) 12%, transparent);
}
.u-sort:disabled {
  opacity: 0.45;
  cursor: default;
}
.u-sort:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 1px;
}
.u-card {
  --tone: var(--p-green-500, #22c55e);
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 0.35rem;
  padding: 0.45rem 0.4rem 0.5rem 0.55rem;
  border-radius: 14px;
  background:
    linear-gradient(135deg, color-mix(in srgb, var(--tone) 7%, transparent), transparent 45%),
    var(--p-content-background);
  border: 1px solid color-mix(in srgb, var(--tone) 22%, var(--p-content-border-color));
  border-inline-start: 4px solid var(--tone);
  box-shadow: 0 6px 18px -14px color-mix(in srgb, var(--tone) 60%, rgba(15, 23, 42, 0.5));
  transition:
    box-shadow 0.2s ease,
    border-color 0.2s ease;
}
.u-card--no_data {
  --tone: var(--p-orange-500, #f97316);
}
.u-card--expired {
  --tone: var(--p-red-500, #ef4444);
}
.u-card--disabled {
  --tone: var(--p-surface-400, #94a3b8);
}
.u-card--picked {
  border-color: var(--p-primary-color);
  box-shadow: 0 0 0 2px color-mix(in srgb, var(--p-primary-color) 30%, transparent);
}
.u-card__head {
  display: flex;
  align-items: center;
  gap: 0.45rem;
  min-width: 0;
}
.u-card__check :deep(.p-checkbox-box) {
  width: 1.1rem;
  height: 1.1rem;
}
.u-card__qr {
  position: relative;
  flex-shrink: 0;
  width: 2.1rem;
  height: 2.1rem;
  border: 0;
  border-radius: 10px;
  display: grid;
  place-items: center;
  font-size: 1.05rem;
  color: var(--tone);
  background: color-mix(in srgb, var(--tone) 14%, transparent);
  cursor: pointer;
}
.u-card__qr:active {
  transform: scale(0.95);
}
.u-card__badge {
  position: absolute;
  inset-inline-end: -0.3rem;
  bottom: -0.3rem;
  width: 1.1rem;
  height: 1.1rem;
  border-radius: 50%;
  display: grid;
  place-items: center;
  color: #fff;
  background: var(--tone);
  box-shadow: 0 0 0 2px var(--p-content-background);
}
.u-card__badge i {
  font-size: 0.55rem;
}
.u-card__who {
  flex: 1;
  min-width: 0;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 0.05rem;
}
.u-card__nameline {
  display: flex;
  align-items: baseline;
  gap: 0.4rem;
  max-width: 100%;
  min-width: 0;
}
.u-card__note {
  flex: 1 1 auto;
  min-width: 0;
  font-size: 0.74rem;
  color: var(--p-text-muted-color);
  overflow: hidden;
  overflow: clip visible; /* cut sideways only, not the tails of Persian letters */
  text-overflow: ellipsis;
  white-space: nowrap;
}
.u-card__title {
  flex: 0 1 auto;
  min-width: 0;
  max-width: 100%;
  display: flex;
  flex-direction: column;
  gap: 0.05rem;
  padding: 0;
  border: 0;
  background: none;
  color: inherit;
  font: inherit;
  text-align: start;
  cursor: pointer;
}
.u-card__name {
  font-weight: 650;
  overflow: hidden;
  overflow: clip visible; /* cut sideways only, not the tails of Persian letters */
  text-overflow: ellipsis;
  white-space: nowrap;
}
.u-card__sub {
  font-size: 0.74rem;
  color: var(--p-text-muted-color);
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
/* Card: name + usage on top, expiry / last seen / menu below */
.u-card__state {
  color: var(--tone);
  font-weight: 700;
}
.u-card .u-card__meter.mbar {
  height: 1.4rem;
}
.u-card__meter :deep(.mbar__text) {
  font-size: 0.72rem;
}
.u-card .u-pill {
  height: 1.4rem;
}
.u-card__body {
  display: flex;
  align-items: center;
  gap: 0.35rem 0.4rem;
  margin-inline-end: 0.25rem;
  padding-inline-start: 0.1rem;
}
.u-card__meter {
  flex: 0 0 6.6rem;
  width: 6.6rem;
}
.u-card__more {
  flex: none;
  width: 1.8rem !important;
  height: 1.8rem !important;
  margin-inline-start: auto;
}
.u-card__pills {
  display: flex;
  flex: 0 1 auto;
  flex-wrap: wrap;
  min-width: 0;
  gap: 0.3rem;
}
/* One line high: chips that do not fit wrap out of sight instead of making the card taller */
.u-card__extras {
  display: flex;
  flex: 1 1 0;
  flex-wrap: wrap;
  align-content: flex-start;
  gap: 0.3rem;
  min-width: 0;
  height: 1.4rem;
  overflow: hidden;
}
.u-card__extras .u-extra {
  height: 1.4rem;
  padding-block: 0;
}
.u-tap {
  cursor: pointer;
}
.u-tap:focus-visible {
  outline: 2px solid var(--p-primary-color);
  outline-offset: 2px;
}
.u-pill {
  display: inline-flex;
  align-items: center;
  gap: 0.3rem;
  padding: 0.08rem 0.45rem;
  border: 0;
  border-radius: 999px;
  font: inherit;
  font-size: 0.72rem;
  font-weight: 600;
  white-space: nowrap;
  color: var(--tone, var(--p-text-muted-color));
  background: var(--p-content-background);
}
.u-pill i {
  font-size: 0.65rem;
}
button.u-pill {
  cursor: pointer;
}
.u-card .u-pill {
  background: var(--p-content-hover-background, rgba(127, 127, 127, 0.1));
}
.u-pill--reset {
  color: var(--p-primary-color);
}

.users-fade-enter-active,
.users-fade-leave-active {
  transition:
    opacity 0.2s ease,
    transform 0.2s ease;
}
.users-fade-enter-from,
.users-fade-leave-to {
  opacity: 0;
  transform: translateY(-4px);
}
@keyframes u-ping {
  75%,
  100% {
    transform: scale(2.2);
    opacity: 0;
  }
}
@media (max-width: 640px) {
  .users-head__add {
    width: 100%;
  }
  .users-head__add-main {
    flex: 1;
  }
  .users-filters {
    flex-wrap: nowrap;
    overflow-x: auto;
    /* room inside the scroll area so nothing of a chip is cut off */
    margin-inline: -0.25rem;
    padding: 0.2rem 0.25rem 0.35rem;
    scrollbar-width: none;
  }
  .users-filters::-webkit-scrollbar {
    display: none;
  }
  .users-filter {
    flex-shrink: 0;
  }
  .users-filter:hover {
    transform: none;
  }
  .users-bar__find {
    max-width: none;
    flex-basis: 100%;
  }
  .users-bar__options {
    margin-inline-start: 0;
    width: 100%;
    justify-content: space-between;
  }
}
@media (prefers-reduced-motion: reduce) {
  .u-dot::after {
    animation: none;
  }
  .users-filter:hover {
    transform: none;
  }
}
</style>

<style>
/* The send-message dialog: the whole screen on a phone */
@media (max-width: 767px) {
  .users-message-dialog.p-dialog {
    width: 100vw !important;
    /* all of the mask: below the status bar in the installed app (_utils.scss) */
    height: 100%;
    max-height: 100%;
    margin: 0;
    border-radius: 0;
  }
}
.u-menu--danger .p-menu-item-icon,
.u-menu--danger .p-menu-item-label {
  color: var(--p-red-500, #ef4444);
}
</style>
