<script lang="ts">
  import { run } from "svelte/legacy";

  // Most of your app wide CSS should be put in this file
  import "../../app.css";

  import { AppBar } from "@skeletonlabs/skeleton-svelte";
  import { safeTranslate, setUseRiskCategoryLabel } from "$lib/utils/i18n";

  import SideBar from "$lib/components/SideBar/SideBar.svelte";
  import Breadcrumbs from "$lib/components/Breadcrumbs/Breadcrumbs.svelte";
  import {
    pageTitle,
    modelName,
    modelDescription,
    clientSideToast,
    getStartedTrigger,
  } from "$lib/utils/stores";
  import { getCookie, deleteCookie } from "$lib/utils/cookies";
  import { browser } from "$app/environment";
  import { page } from "$app/stores";
  import { m } from "$paraglide/messages";

  import type { LayoutData, ActionData } from "./$types";
  import { getSidebarVisibleItems } from "$lib/utils/sidebar-config";
  import {
    getModalStore,
    type ModalStore,
  } from "$lib/components/Modals/stores";

  import CommandPalette from "$lib/components/CommandPalette/CommandPalette.svelte";
  import ThemeToggle from "$lib/components/ThemeToggle/ThemeToggle.svelte";
  import NotificationBell from "$lib/components/NotificationBell/NotificationBell.svelte";
  import ChatWidget from "$lib/components/ChatWidget/ChatWidget.svelte";
  import {
    interceptExternalLinks,
    setGlobalModalStore,
    setShowWarningExternalLinks,
  } from "$lib/utils/external-links";
  import { onMount, tick } from "svelte";
  import { afterNavigate } from "$app/navigation";
  import Icon from "$lib/khett/Icon.svelte";
  import { copy } from "$lib/khett/i18n";
  import { getLocale } from "$paraglide/runtime";
  import { initThemeFromUser } from "$lib/utils/theme";

  const isMac = browser && navigator.platform.toUpperCase().indexOf("MAC") >= 0;
  const modifierKey = isMac ? "⌘" : "Ctrl";

  let commandPalette: ReturnType<typeof CommandPalette> | undefined = $state();

  let sidebarOpen = $state(true);

  let classesSidebarOpen = $derived((open: boolean) =>
    open ? "ml-64" : "ml-7",
  );

  interface Props {
    data: LayoutData;
    form: ActionData;
    sideBarVisibleItems?: any;
    children?: import("svelte").Snippet;
  }

  let {
    data,
    form,
    sideBarVisibleItems = getSidebarVisibleItems(data?.featureflags),
    children,
  }: Props = $props();

  const modalStore: ModalStore = getModalStore();

  // Sync the qualification/risk-category wording flag before children render
  // (hydration would otherwise flip labels back), then keep it in sync when
  // settings are invalidated.
  setUseRiskCategoryLabel(data?.settings?.use_risk_category_label);
  $effect.pre(() => {
    setUseRiskCategoryLabel(data?.settings?.use_risk_category_label);
  });

  // Display title, model name, and description from either page data or manual store setting
  const displayTitle = $derived($page.data?.title || $pageTitle);

  // Auto-detect model from URL for list pages
  // Match pattern: /model-name or /model-name/ (but not /model-name/uuid or /model-name/something)
  const urlModel = $derived(() => {
    const path = $page.url.pathname;
    const match = path.match(/^\/([a-z-]+)\/?$/);
    return match ? match[1] : null;
  });

  // Generate description key from URL model: "risk-matrices" → "riskMatricesDescription"
  const urlDescriptionKey = $derived(() => {
    const model = urlModel();
    if (!model) return null;

    const camelCase = model
      .split("-")
      .map((word, index) =>
        index === 0 ? word : word.charAt(0).toUpperCase() + word.slice(1),
      )
      .join("");
    return `${camelCase}Description`;
  });

  // Determine if we're on a list page vs detail page
  // List page: URL matches /model-name pattern (e.g., /risk-assessments)
  // Detail page: has an object title from loadDetail (e.g., /risk-assessments/uuid)
  const matchesListUrl = $derived(!!urlModel());
  const hasObjectTitle = $derived(!!$page.data?.title);

  // For list pages: show description subtitle
  // For detail pages: show model name subtitle
  const displayModelName = $derived(
    hasObjectTitle ? $page.data?.modelVerboseName || $modelName : "",
  );

  const displayModelDescription = $derived(
    (() => {
      // Only show description on list pages (not on detail pages with object titles)
      // Exception: pages that explicitly provide a modelDescriptionKey
      if (hasObjectTitle && !$page.data?.modelDescriptionKey) return "";
      if (!matchesListUrl && !$page.data?.modelDescriptionKey) return "";

      // List pages: get description from i18n
      const descKey = $page.data?.modelDescriptionKey || urlDescriptionKey();
      if (descKey && m[descKey]) {
        return m[descKey]();
      }

      // Fallback to manual store
      return $modelDescription;
    })(),
  );

  // Initialize external link interceptor
  $effect(() => {
    if (browser) {
      setGlobalModalStore(modalStore);
      // Set the warning preference from settings (default to true if not set)
      const showWarning = data?.settings?.show_warning_external_links ?? true;
      setShowWarningExternalLinks(showWarning);
      interceptExternalLinks();
    }
  });

  // Apply the theme persisted in the user's server-side preferences (ui.theme).
  // Falls back to localStorage / system preference when no server value is set.
  onMount(() => {
    initThemeFromUser(data.user?.preferences);
  });

  // Handle login-specific logic
  run(() => {
    if (browser) {
      const fromLogin = getCookie("from_login");
      if (fromLogin === "true") {
        deleteCookie("from_login");
        fetch("/fe-api/waiting-risk-acceptances").then(async (res) => {
          const data = await res.json();
          const number = data.count ?? 0;
          if (number <= 0) return;
        });
      }
    }
  });

  // Keep the upstream GRC features while providing usable navigation on small screens.
  let compact = $state(false);
  const ui = $derived(copy[getLocale()] || copy.en);
  onMount(() => {
    const media = matchMedia("(max-width: 1023px)");
    const resize = () => {
      compact = media.matches;
      sidebarOpen = !compact;
    };
    resize();
    media.addEventListener("change", resize);
    return () => media.removeEventListener("change", resize);
  });
  afterNavigate(() => {
    if (compact) sidebarOpen = false;
  });
  function mobileDrawer(node: HTMLElement, active: boolean) {
    let release: (() => void) | undefined;
    const update = (enabled: boolean) => {
      release?.();
      release = undefined;
      if (!enabled) return;
      const previous = document.querySelector<HTMLElement>(".core-menu");
      const oldOverflow = document.body.style.overflow;
      document.body.style.overflow = "hidden";
      const targets = () =>
        Array.from(
          node.querySelectorAll<HTMLElement>(
            'a[href],button:not([disabled]),input,select,[tabindex="0"]',
          ),
        ).filter((el) => el.getClientRects().length);
      const timer = setTimeout(() => targets()[0]?.focus(), 0);
      const keydown = (e: KeyboardEvent) => {
        if (e.key === "Escape") {
          e.preventDefault();
          sidebarOpen = false;
        }
        if (e.key === "Tab") {
          const all = targets();
          if (e.shiftKey && document.activeElement === all[0]) {
            e.preventDefault();
            all.at(-1)?.focus();
          } else if (!e.shiftKey && document.activeElement === all.at(-1)) {
            e.preventDefault();
            all[0]?.focus();
          }
        }
      };
      node.addEventListener("keydown", keydown);
      release = () => {
        clearTimeout(timer);
        node.removeEventListener("keydown", keydown);
        document.body.style.overflow = oldOverflow;
        void tick().then(() => previous?.focus({ preventScroll: true }));
      };
    };
    update(active);
    return {
      update,
      destroy() {
        release?.();
      },
    };
  }

  // $inspect(data);
</script>

<svelte:head>
  <title>KHETT | {safeTranslate(displayTitle)}</title>
</svelte:head>

<!-- App Shell -->
<!-- min-height and background live here (not on <main>) so appbar + main can
     add up to exactly one viewport; min-h-screen on <main> alone always overflowed. -->
<div
  class="khett-core min-h-dvh bg-surface-100-900"
  class:core-mobile={compact}
  class:core-nav-open={sidebarOpen}
>
  <a class="core-skip" href="#core-main">{ui.skipContent}</a>
  {#if compact && sidebarOpen}<button
      class="core-backdrop"
      tabindex="-1"
      aria-label={ui.closeNavigation}
      onclick={() => (sidebarOpen = false)}
    ></button>{/if}
  <div
    id="core-navigation"
    class="core-navigation"
    inert={compact && !sidebarOpen}
    use:mobileDrawer={compact && sidebarOpen}
  >
    <button
      class="core-close"
      aria-label={ui.closeNavigation}
      onclick={() => (sidebarOpen = false)}><Icon name="close" /></button
    >
    <SideBar bind:open={sidebarOpen} {sideBarVisibleItems} />
  </div>
  <div class="core-content" inert={compact && sidebarOpen}>
    <AppBar
      class="core-appbar sticky top-0 z-50 border-b border-surface-200-800 transition-all duration-300 bg-surface-50-950 w-auto pb-2 px-4 {classesSidebarOpen(
        sidebarOpen,
      )}"
    >
      <div class="core-mobile-bar">
        <button
          class="core-menu"
          aria-label={ui.navigation}
          aria-expanded={sidebarOpen}
          aria-controls="core-navigation"
          onclick={() => (sidebarOpen = true)}><Icon name="menu" /></button
        ><a href="/workspace">KHETT</a><span>{ui.core}</span>
      </div>
      <div class="core-heading flex items-start justify-between px-4">
        <div>
          <div
            class="text-2xl font-semibold pb-1 text-surface-950-50"
            id="page-title"
          >
            {safeTranslate(displayTitle)}
          </div>
          {#if displayModelName}
            <div class="text-sm text-surface-600-400 font-medium">
              {safeTranslate(displayModelName)}
            </div>
          {/if}
          {#if displayModelDescription}
            <div class="text-xs text-surface-600-400 italic">
              {safeTranslate(displayModelDescription)}
            </div>
          {/if}
        </div>
        <div class="flex items-center gap-2">
          {#if sideBarVisibleItems.notifications && !data?.user?.is_third_party}
            <NotificationBell />
          {/if}
          <ThemeToggle />
          {#if data?.featureflags?.custom_portals && !data?.user?.is_third_party}
            <a
              href="/portal"
              class="flex items-center gap-2 shrink-0 rounded-lg border border-surface-200-800 bg-surface-100-900/80 px-3 py-1.5
			text-xs text-surface-600-400 hover:bg-surface-200-800 hover:border-surface-300-700 hover:text-surface-700-300
			transition-all duration-150"
            >
              <i class="fa-solid fa-table-cells-large text-surface-500"></i>
              <span class="hidden sm:inline">{m.portals()}</span>
            </a>
          {/if}
          {#if !data?.user?.is_third_party}
            <button
              onclick={() => commandPalette?.toggle()}
              aria-label={m.search()}
              data-testid="command-palette-trigger"
              class="flex items-center gap-2 shrink-0 rounded-lg border border-surface-200-800 bg-surface-100-900/80 px-3 py-1.5
			text-xs text-surface-600-400 hover:bg-surface-200-800 hover:border-surface-300-700 hover:text-surface-700-300
			transition-all duration-150 cursor-pointer"
            >
              <i class="fa-solid fa-magnifying-glass text-surface-500"></i>
              <span class="hidden sm:inline text-surface-500"
                >{m.searchEllipsis()}</span
              >
              <kbd
                class="hidden sm:inline-flex items-center rounded border border-surface-200-800 bg-surface-50-950 px-1.5 py-0.5
				font-mono text-[10px] text-surface-500">{modifierKey}K</kbd
              >
            </button>
          {/if}
          {#if data?.user?.is_admin && data?.settings?.show_get_started !== false}
            <button
              onclick={() => getStartedTrigger.set(true)}
              class="shrink-0 px-3 py-1.5 rounded-full bg-violet-500 dark:bg-violet-600 text-white text-xs font-semibold shadow-lg
			ring-2 ring-violet-400 ring-offset-2 transition-all duration-300 hover:bg-violet-600
			hover:ring-violet-300 hover:ring-offset-violet-100 hover:shadow-violet-500/50
			focus:outline-hidden focus:ring-violet-500 cursor-pointer"
            >
              <i class="fa-solid fa-rocket mr-1"></i>
              {m.getStarted()}
            </button>
          {/if}
        </div>
      </div>
      <div class="px-4">
        <hr class="my-1" />
        <Breadcrumbs />
      </div>
    </AppBar>
    <!-- Router Slot -->
    {#if !data?.user?.is_third_party}
      <CommandPalette bind:this={commandPalette} />
    {/if}
    {#if $page.data.featureflags?.chat_mode}
      <ChatWidget />
    {/if}
    <main
      id="core-main"
      tabindex="-1"
      class="p-8 transition-all duration-300 {classesSidebarOpen(sidebarOpen)}"
    >
      {@render children?.()}
    </main>
    <!-- ---- / ---- -->
  </div>
</div>

<style>
  .khett-core {
    font-family: Inter, "Segoe UI", Tahoma, Arial, sans-serif;
  }
  .core-content {
    min-width: 0;
  }
  .core-skip {
    position: fixed;
    top: 8px;
    inset-inline-start: 16px;
    transform: translateY(-200%);
    z-index: 100;
    padding: 12px 18px;
    border-radius: 8px;
    background: #fff;
    color: #24432f;
    border: 2px solid #9b673e;
  }
  .core-skip:focus {
    transform: none;
  }
  .core-mobile-bar,
  .core-close {
    display: none;
  }
  .khett-core :global(.core-appbar) {
    padding-block: 20px 12px;
  }
  .core-heading {
    gap: 20px;
  }
  .core-heading > div {
    min-width: 0;
  }
  .khett-core :global(button:focus-visible),
  .khett-core :global(a:focus-visible) {
    outline: 3px solid #ad704b;
    outline-offset: 3px;
  }
  .khett-core :global(.khett-data-scroll) {max-width:100%;overflow-x:auto;overscroll-behavior-inline:contain;scrollbar-width:thin;}
  .khett-core :global(.khett-data-scroll:focus-visible) {outline:3px solid #ad704b;outline-offset:2px;}
  @media (max-width: 1023px) {
    .khett-core :global(.card.table-wrap) {min-width:0;max-width:100%;overflow:visible;}
    .khett-core :global(.card.table-wrap > header) {height:auto;min-height:64px;flex-wrap:wrap;padding:14px;gap:10px;}
    .khett-core :global(.card.table-wrap > header > input) {flex:1 1 100%;width:100%;min-width:0;order:-1;}
    .khett-core :global(.card.table-wrap > header > aside) {flex-shrink:0;white-space:nowrap;gap:4px;}
    .khett-core :global(.card.table-wrap > header button) {min-height:44px;}
    .khett-core :global(.card.table-wrap > footer) {flex-wrap:wrap;gap:12px;margin:0;padding:14px;}
    .khett-core :global(.card.table-wrap > footer > *) {margin:0;}
    .khett-core :global(.khett-data-scroll > table) {min-width:760px;table-layout:auto;}
    .khett-core :global(.khett-data-scroll th) {white-space:nowrap;word-break:normal;overflow-wrap:normal;}
    .khett-core :global(.khett-data-scroll td) {max-width:360px;overflow-wrap:break-word;}

    .khett-core :global(.core-appbar),
    .khett-core main {
      margin-left: 0 !important;
      margin-inline-start: 0 !important;
      width: 100%;
      min-width: 0;
    }
    .khett-core :global(.core-appbar) {
      padding: 12px 16px;
      background: var(--color-surface-50);
      z-index: 40;
    }
    :global(.dark) .khett-core :global(.core-appbar) {
      background: var(--color-surface-950);
    }
    .core-mobile-bar {
      display: flex;
      align-items: center;
      gap: 12px;
      margin-bottom: 16px;
    }
    .core-mobile-bar a {
      font-size: 16px;
      letter-spacing: 2px;
      color: #9b673e;
      font-weight: 700;
      text-decoration: none;
      min-height: 44px;
      display: flex;
      align-items: center;
    }
    :global(.dark) .core-mobile-bar a {
      color: #e6b58c;
    }
    .core-mobile-bar span {
      margin-inline-start: auto;
      font-size: 12px;
    }
    .core-menu,
    .core-close {
      display: inline-flex;
      align-items: center;
      justify-content: center;
      width: 44px;
      height: 44px;
      border: 1px solid #9ba99070;
      border-radius: 8px;
      color: inherit;
      background: transparent;
      flex-shrink: 0;
    }
    .core-close {
      position: fixed;
      top: 12px;
      left: 242px;
      background: #fff;
      color: #24432f;
      z-index: 72;
    }
    .core-navigation {
      visibility: hidden;
    }
    .core-mobile.core-nav-open .core-navigation {
      visibility: visible;
    }
    .core-navigation :global(aside) {
      width: 300px !important;
      max-width: calc(100vw - 32px);
      height: 100dvh !important;
      margin-left: 0 !important;
      transform: translateX(-100%);
      transition: transform 0.2s;
      z-index: 70 !important;
    }
    .core-mobile.core-nav-open .core-navigation :global(aside) {
      transform: none;
      pointer-events: auto;
    }
    .core-navigation :global(aside > nav) {
      padding-top: 66px;
    }
    .core-navigation :global([data-testid="sidebar-toggle-btn"]) {
      display: none;
    }
    .core-navigation :global(a),
    .core-navigation :global(button) {
      min-height: 44px;
    }
    .core-backdrop {
      position: fixed;
      inset: 0;
      z-index: 60;
      background: #102019aa;
      border: 0;
      backdrop-filter: blur(3px);
    }
    .core-heading {
      padding-inline: 0;
      flex-wrap: wrap;
      gap: 12px;
    }
    .core-heading > div:first-child {
      flex: 1 1 250px;
    }
    .core-heading > div:last-child {
      flex-wrap: wrap;
    }
    .khett-core main {
      padding: 20px 16px;
      overflow-x: auto;
      overscroll-behavior-inline: contain;
    }
    .khett-core :global(input),
    .khett-core :global(select),
    .khett-core :global(textarea) {
      font-size: 16px;
    }
    .khett-core :global(.core-appbar button) {
      min-height: 44px;
      min-width: 44px;
    }
  }
  @media (max-width: 359px) {
    .core-close {
      left: auto;
      right: 44px;
    }
    .core-mobile-bar span {
      font-size: 11px;
    }
    .khett-core main {
      padding-inline: 12px;
    }
  }
  @media (prefers-reduced-motion: reduce) {
    .core-navigation :global(aside) {
      transition: none;
    }
  }
</style>
