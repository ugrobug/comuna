<script lang="ts">
  import { showImage } from '$lib/components/ui/ExpandableImage.svelte'
  import { t } from '$lib/translations'
  import { createEventDispatcher } from 'svelte'

  export let avatarUrl = ''
  export let initial = '?'
  export let uploading = false
  export let saving = false

  const dispatch = createEventDispatcher<{ avatarSelected: File }>()
  let container: HTMLDivElement
  let trigger: HTMLButtonElement
  let fileInput: HTMLInputElement
  let open = false

  function onPointerEnter(event: PointerEvent) {
    if (event.pointerType === 'mouse') open = true
  }

  function onPointerLeave(event: PointerEvent) {
    if (event.pointerType === 'mouse' && !container.contains(document.activeElement)) {
      open = false
    }
  }

  function closeOutside(event: PointerEvent) {
    if (open && event.target instanceof Node && !container.contains(event.target)) {
      open = false
    }
  }

  function onFocusOut(event: FocusEvent) {
    if (!(event.relatedTarget instanceof Node) || !container.contains(event.relatedTarget)) {
      open = false
    }
  }

  function closeAndRestoreFocus() {
    open = false
    trigger.focus()
  }

  function onKeyDown(event: KeyboardEvent) {
    if (open && event.key === 'Escape') closeAndRestoreFocus()
  }

  function viewAvatar() {
    closeAndRestoreFocus()
    showImage(avatarUrl, $t('settings.siteProfile.avatarAlt'))
  }

  function chooseAvatar() {
    closeAndRestoreFocus()
    fileInput.click()
  }

  function onFileChange() {
    const file = fileInput.files?.[0]
    if (!file) return
    dispatch('avatarSelected', file)
    fileInput.value = ''
  }
</script>

<svelte:window on:pointerdown={closeOutside} on:keydown={onKeyDown} />

<div
  bind:this={container}
  role="presentation"
  class="relative w-20 shrink-0"
  on:pointerenter={onPointerEnter}
  on:pointerleave={onPointerLeave}
  on:focusout={onFocusOut}
>
  <button
    bind:this={trigger}
    type="button"
    aria-label={$t('settings.siteProfile.avatarAlt')}
    aria-expanded={open}
    aria-controls="site-profile-avatar-actions"
    class="grid h-20 w-20 place-items-center overflow-hidden rounded-full border border-slate-200 bg-slate-100 text-lg font-semibold text-slate-500 focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-blue-500 dark:border-zinc-800 dark:bg-zinc-800 dark:text-zinc-400"
    on:click={() => (open = true)}
  >
    {#if avatarUrl}
      <img src={avatarUrl} alt="" class="h-full w-full object-cover" />
    {:else}
      {initial}
    {/if}
  </button>

  <div id="site-profile-avatar-actions" hidden={!open} class="absolute left-0 top-full z-30 w-max min-w-40 pt-1.5">
    <div class="grid rounded-xl border border-slate-200 bg-white p-1 text-sm text-slate-900 shadow-lg dark:border-zinc-700 dark:bg-zinc-900 dark:text-zinc-100">
      {#if avatarUrl}
        <button
          type="button"
          class="min-h-11 rounded-lg px-3 text-left hover:bg-slate-100 focus-visible:bg-slate-100 dark:hover:bg-zinc-800 dark:focus-visible:bg-zinc-800"
          on:click={viewAvatar}
        >
          {$t('settings.siteProfile.showAvatar')}
        </button>
      {/if}
      <button
        type="button"
        class="min-h-11 rounded-lg px-3 text-left hover:bg-slate-100 focus-visible:bg-slate-100 disabled:opacity-60 dark:hover:bg-zinc-800 dark:focus-visible:bg-zinc-800"
        disabled={saving || uploading}
        on:click={chooseAvatar}
      >
        {$t('settings.siteProfile.changeAvatar')}
      </button>
    </div>
  </div>

  <input bind:this={fileInput} hidden type="file" accept="image/*" on:change={onFileChange} />
</div>
