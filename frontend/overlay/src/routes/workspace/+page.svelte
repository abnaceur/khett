<script lang="ts">
  import { onMount, tick } from "svelte";
  import Icon from "$lib/khett/Icon.svelte";
  import { initThemeFromUser, resolvedTheme, setTheme } from "$lib/utils/theme";
  import { goto } from "$app/navigation";
  import { copy, reportNames } from "$lib/khett/i18n";
  export let data: any;
  let lang = "en";
  let dark = false;
  let tab = "overview";
  let selectedDomain = "";
  let search = "";
  let rows: any[] = [];
  let dash = data.dashboard;
  let busy = false;
  let loading = false;
  let notice = "";
  let failure = "";
  let modal = "";
  let edit: any = {};
  let selectedFile: File | null = null;
  let codex: any = null;
  let members: any[] = [];
  let orgName = "";
  let memberEmail = "";
  let memberRole = "viewer";
  let mobileNav = false;
  let compact = false;
  let requestVersion = 0;
  const tabs = [
    ["overview", "◫"],
    ["controls", "◎"],
    ["evidence", "▤"],
    ["findings", "⚑"],
    ["actions", "✓"],
    ["reports", "▧"],
    ["audit", "◷"],
    ["settings", "⚙"],
  ];
  $: t = (key: string) => copy[lang]?.[key] || copy.en[key] || key;
  $: org = data.selected;
  $: canEdit = org && ["admin", "analyst"].includes(org.role);
  $: canReview = org && ["admin", "analyst", "auditor"].includes(org.role);
  $: filtered = rows.filter((r) =>
    JSON.stringify([
      r.title,
      r.code,
      r.owner,
      r.status,
      r.action,
      r.actor_email,
    ])
      .toLowerCase()
      .includes(search.toLowerCase()),
  );
  $: domains = dash?.domains || [];
  $: progress = dash?.controls
    ? Math.round((dash.implemented / dash.controls) * 100)
    : 0;
  function domainName(d: any) {
    return lang === "en" ? d.name : d[lang] || d.name;
  }
  function status(s: string) {
    return t(
      (
        {
          implemented: "implementedStatus",
          uploaded: "uploadedStatus",
          queued: "queuedStatus",
          running: "runningStatus",
        } as any
      )[s] || s,
    );
  }
  function date(v: string) {
    return new Date(v).toLocaleString(
      lang === "ar" ? "ar-AE" : lang === "fr" ? "fr-FR" : "en-GB",
      { dateStyle: "medium", timeStyle: "short" },
    );
  }
  async function api(path: string, method = "GET", body?: any) {
    const r = await fetch("/fe-api/khett/" + path, {
      method,
      headers:
        body && !(body instanceof FormData)
          ? { "Content-Type": "application/json" }
          : undefined,
      body: body
        ? body instanceof FormData
          ? body
          : JSON.stringify(body)
        : undefined,
    });
    const value = await r.json();
    if (!r.ok)
      throw new Error(
        typeof value.detail === "string" ? value.detail : JSON.stringify(value),
      );
    return value;
  }
  async function refresh() {
    if (!org) return;
    const version = ++requestVersion,
      orgId = org.id,
      view = tab,
      domain = selectedDomain;
    loading = true;
    try {
      const dashboard = await api(`${orgId}/dashboard/`);
      if (version !== requestVersion) return;
      dash = dashboard;
      if (
        ["controls", "evidence", "findings", "actions", "audit"].includes(view)
      ) {
        const result = await api(
          `${orgId}/${view}/` +
            (domain && ["controls", "evidence", "findings"].includes(view)
              ? `?domain=${domain}`
              : ""),
        );
        if (version === requestVersion) rows = result;
      }
      if (view === "settings") {
        const result = await api(`${orgId}/members/`);
        if (version === requestVersion) members = result;
        if (org.role === "admin") {
          const connection = await api(`${orgId}/codex/`);
          if (version === requestVersion) codex = connection;
        }
      }
    } catch (e: any) {
      if (version === requestVersion) failure = e.message;
    } finally {
      if (version === requestVersion) loading = false;
    }
  }
  async function navigate(next: string, domain?: string) {
    tab = next;
    search = "";
    rows = [];
    failure = "";
    notice = "";
    mobileNav = false;
    selectedDomain = domain ?? "";
    await tick();
    document.getElementById("page-title")?.focus({ preventScroll: true });
    window.scrollTo({ top: 0, behavior: "instant" });
    await refresh();
  }
  async function mutate(fn: () => Promise<void>) {
    busy = true;
    failure = "";
    notice = "";
    try {
      await fn();
      await refresh();
    } catch (e: any) {
      failure = e.message;
    } finally {
      busy = false;
    }
  }
  async function upload() {
    await mutate(async () => {
      if (!selectedFile) throw new Error(t("file"));
      const form = new FormData();
      form.set("file", selectedFile);
      form.set("title", edit.title || selectedFile.name);
      form.set("domain", edit.domain);
      await api(`${org.id}/evidence/`, "POST", form);
      modal = "";
      notice = t("uploaded");
    });
  }
  async function analyze() {
    if (!selectedDomain) {
      failure = t("chooseDomain");
      return;
    }
    await mutate(async () => {
      await api(`${org.id}/jobs/`, "POST", { domain: selectedDomain });
      notice = t("queued");
    });
  }
  async function save() {
    await mutate(async () => {
      if (modal === "control")
        await api(`${org.id}/controls/${edit.id}/`, "PATCH", {
          owner: edit.owner,
          status: edit.status,
        });
      if (modal === "review")
        await api(`${org.id}/findings/${edit.id}/`, "PATCH", {
          status: edit.status,
          review_note: edit.review_note,
        });
      if (modal === "action")
        await api(
          `${org.id}/actions/${edit.id ? edit.id + "/" : ""}`,
          edit.id ? "PATCH" : "POST",
          {
            title: edit.title,
            owner: edit.owner,
            due_date: edit.due_date,
            status: edit.status || "open",
            notes: edit.notes || "",
            finding: edit.finding || null,
          },
        );
      modal = "";
      notice = t("success");
    });
  }
  async function connection(action: string) {
    await mutate(async () => {
      codex = await api(`${org.id}/codex/`, "POST", { action });
    });
  }
  let dialogTrigger: HTMLElement | null = null;
  function openModal(name: string, trigger?: HTMLElement) {
    failure = "";
    dialogTrigger = trigger || document.activeElement as HTMLElement | null;
    modal = name;
  }
  function containFocus(
    node: HTMLElement,
    close: () => void,
    previous: HTMLElement | null,
  ) {
    const oldOverflow = document.body.style.overflow;
    document.body.style.overflow = "hidden";
    const elements = () =>
      Array.from(
        node.querySelectorAll<HTMLElement>(
          'a[href],button:not([disabled]),input:not([disabled]),select:not([disabled]),textarea:not([disabled]),[tabindex="0"]',
        ),
      ).filter((el) => el.getClientRects().length);
    const timer = setTimeout(() => elements()[0]?.focus(), 0);
    const handler = (event: KeyboardEvent) => {
      if (event.key === "Escape") {
        event.preventDefault();
        close();
      }
      if (event.key === "Tab") {
        const all = elements(),
          first = all[0],
          last = all[all.length - 1];
        if (
          event.shiftKey &&
          (document.activeElement === first || document.activeElement === node)
        ) {
          event.preventDefault();
          last?.focus();
        } else if (!event.shiftKey && document.activeElement === last) {
          event.preventDefault();
          first?.focus();
        }
      }
    };
    node.addEventListener("keydown", handler);
    return () => {
      clearTimeout(timer);
      node.removeEventListener("keydown", handler);
      document.body.style.overflow = oldOverflow;
      // The background becomes focusable after Svelte removes its inert attribute.
      void tick().then(() => {
        if (previous?.isConnected && !previous.closest("[inert]"))
          previous.focus({ preventScroll: true });
      });
    };
  }
  function focusDialog(node: HTMLElement) {
    return {
      destroy: containFocus(
        node,
        () => {
          if (!busy) modal = "";
        },
        dialogTrigger,
      ),
    };
  }
  function focusDrawer(node: HTMLElement, active: boolean) {
    let release: (() => void) | undefined;
    const update = (value: boolean) => {
      release?.();
      release = value
        ? containFocus(
            node,
            () => (mobileNav = false),
            document.querySelector<HTMLElement>(".mobile-toggle"),
          )
        : undefined;
    };
    update(active);
    return {
      update,
      destroy() {
        release?.();
      },
    };
  }
  function openUpload(event: MouseEvent) {
    failure = "";
    edit = { title: "", domain: selectedDomain || domains[0]?.id };
    selectedFile = null;
    openModal("upload", event.currentTarget as HTMLElement);
  }
  function openAction(f: any = null, trigger?: HTMLElement) {
    failure = "";
    edit = {
      title: f?.recommendation || "",
      owner: "",
      due_date: "",
      status: "open",
      notes: "",
      finding: f?.id || null,
    };
    openModal("action", trigger);
  }
  async function changeOrg(id: string) {
    try {
      ++requestVersion;
      codex = null;
      members = [];
      await goto("/workspace?org=" + id, { invalidateAll: true });
      dash = data.dashboard;
      selectedDomain = "";
      await navigate("overview");
    } catch (e: any) {
      failure = e.message;
    }
  }
  function changeLanguage(value: string) {
    lang = value;
    localStorage.setItem("khett-language", lang);
    document.cookie = `LOCALE=${lang}; Path=/; SameSite=Lax; Secure`;
    document.documentElement.lang = lang;
  }
  function toggleTheme() {
    void setTheme(dark ? 'light' : 'dark');
  }
  onMount(() => {
    lang =
      localStorage.getItem("khett-language") ||
      data.user?.preferences?.lang ||
      "en";
    if (!copy[lang]) lang = "en";
    initThemeFromUser(data.user?.preferences);
    const legacyTheme=localStorage.getItem('khett-dark');
    if(legacyTheme!==null){
      if(!data.user?.preferences?.ui?.theme)void setTheme(legacyTheme==='true'?'dark':'light',false);
      localStorage.removeItem('khett-dark');
    }
    const unsubscribeTheme=resolvedTheme.subscribe(value=>dark=value==='dark');
    document.documentElement.lang = lang;
    const media = window.matchMedia("(max-width: 1023px)");
    const resize = () => {
      compact = media.matches;
      if (!compact) mobileNav = false;
    };
    resize();
    media.addEventListener("change", resize);
    const timer = setInterval(async () => {
      if (busy || loading || !org) return;
      if (tab === "settings" && org.role === "admin") {
        try {
          codex = await api(`${org.id}/codex/`);
        } catch {
          /* displayed on explicit refresh */
        }
      } else if (
        dash?.jobs?.some((j: any) => ["queued", "running"].includes(j.status))
      )
        await refresh();
    }, 5000);
    return () => {
      clearInterval(timer);
      unsubscribeTheme();
      media.removeEventListener("change", resize);
    };
  });
</script>

<svelte:head
  ><title>KHETT · {t(tab)}</title><meta
    name="description"
    content="KHETT governance, evidence and audit workspace"
  /></svelte:head
>
<div class:night={dark} class="khett" dir={lang === "ar" ? "rtl" : "ltr"}>
  <a class="skip-link" href="#main-content">{t("skipContent")}</a>
  {#if mobileNav && compact}<button
      class="nav-backdrop"
      tabindex="-1"
      aria-label={t("closeNavigation")}
      on:click={() => (mobileNav = false)}
    ></button>{/if}
  <aside
    id="workspace-navigation"
    class:mobile-open={mobileNav}
    inert={(compact && !mobileNav) || !!modal}
    use:focusDrawer={mobileNav && compact}
    aria-label={t("navigation")}
  >
    <button
      class="drawer-close theme"
      aria-label={t("closeNavigation")}
      on:click={() => (mobileNav = false)}><Icon name="close" /></button
    >
    <a href="/workspace" class="brand"
      ><img src="/khett.svg" alt="KHETT" /><span>{t("tagline")}</span></a
    >
    <div class="org-switch">
      <span class="org-icon">▦</span><label
        ><small>{t("organization")}</small><select
          aria-label={t("organization")}
          value={org?.id || ""}
          on:change={(e) => changeOrg(e.currentTarget.value)}
          >{#each data.organizations as o}<option value={o.id}>{o.name}</option
            >{/each}</select
        ></label
      >
    </div>
    <div class="nav-caption">{t("governance")}</div>
    <nav aria-label={t("governance")}>
      {#each tabs.slice(0, 6) as [key, icon]}<button
          class:active={tab === key}
          aria-current={tab === key ? "page" : undefined}
          on:click={() => navigate(key)}
          ><span class="nav-icon"><Icon name={key} /></span>{t(
            key,
          )}{#if key === "findings" && dash?.findings}<b>{dash.findings}</b
            >{/if}</button
        >{/each}
    </nav>
    <div class="nav-caption">{t("operations")}</div>
    <nav aria-label={t("operations")}>
      {#each tabs.slice(6) as [key, icon]}<button
          class:active={tab === key}
          aria-current={tab === key ? "page" : undefined}
          on:click={() => navigate(key)}
          ><span class="nav-icon"><Icon name={key} /></span>{t(key)}</button
        >{/each}
    </nav>
    <div class="core-links">
      <small>{t("core")}</small><a href="/libraries"
        >{t("frameworks")} <span>↗</span></a
      ><a href="/risk-assessments">{t("risks")} <span>↗</span></a><a
        href="/compliance-assessments">{t("audits")} <span>↗</span></a
      ><a href="/applied-controls">{t("policies")} <span>↗</span></a>
    </div>
    <div class="sidebar-bottom">
      <a href="/my-profile/settings" class="user"
        ><span class="avatar"
          >{(data.user?.email || "A").slice(0, 1).toUpperCase()}</span
        ><span
          ><strong>{data.user?.first_name || "KHETT"}</strong><small
            >{t(org?.role || "viewer")}</small
          ></span
        ><span>↗</span></a
      >
      <div class="bottom-links">
        <a href="/logout">{t("logout")}</a><a href="/source/khett-source.tar.gz"
          >{t("sourceCode")}</a
        >
      </div>
    </div>
  </aside>
  <div class="body" inert={(compact && mobileNav) || !!modal}>
    <header class="topbar">
      <div class="breadcrumbs">
        <button
          class="mobile-toggle"
          aria-label={t("navigation")}
          aria-expanded={mobileNav}
          aria-controls="workspace-navigation"
          on:click={() => (mobileNav = !mobileNav)}><Icon name="menu" /></button
        ><span>KHETT</span><span class="slash">/</span><strong>{t(tab)}</strong>
      </div>
      <div class="top-actions">
        <select
          aria-label="Language"
          value={lang}
          on:change={(e) => changeLanguage(e.currentTarget.value)}
          ><option value="en">English</option><option value="ar">العربية</option
          ><option value="fr">Français</option></select
        ><button
          class="theme"
          on:click={toggleTheme}
          aria-label={dark ? "Light mode" : "Dark mode"}
          ><Icon name={dark ? "sun" : "moon"} /></button
        ><a
          class="avatar small-avatar"
          aria-label={t("profile")}
          href="/my-profile/settings"
          >{(data.user?.email || "A").slice(0, 1).toUpperCase()}</a
        >
      </div>
    </header>
    <main id="main-content" tabindex="-1">
      {#if failure}<div class="alert error" role="alert">
          {failure}<button
            aria-label={t("close")}
            on:click={() => (failure = "")}>×</button
          >
        </div>{/if}
      {#if notice}<div class="alert success" role="status">
          ✓ {notice}<button
            aria-label={t("close")}
            on:click={() => (notice = "")}>×</button
          >
        </div>{/if}
      {#if !org}<section class="empty">
          <h1>{t("noOrg")}</h1>
          <p>{t("noOrgHint")}</p>
        </section>
      {:else}
        <div class="page-heading">
          <div>
            <div class="eyebrow">
              {t("workspace")}
              {#if org.is_demo}<span class="demo">{t("demo")}</span>{/if}
            </div>
            <h1 id="page-title" tabindex="-1">
              {tab === "overview"
                ? t("welcome")
                : tab === "settings"
                  ? t("settingsTitle")
                  : t(tab)}
            </h1>
            <p>
              {tab === "overview"
                ? t("subtitle")
                : tab === "findings"
                  ? t("draftHint")
                  : tab === "reports"
                    ? t("reportHint")
                    : tab === "audit"
                      ? t("activityHint")
                      : tab === "controls"
                        ? t("controlHint")
                        : org.name}
            </p>
          </div>
          <div class="heading-actions">
            {#if data.user?.is_superuser && tab === "settings"}<button
                class="secondary"
                on:click={(event) => {
                  orgName = "";
                  openModal("organization", event.currentTarget);
                }}>{t("newOrg")}</button
              >{/if}{#if canEdit && ["overview", "evidence"].includes(tab)}<button
                class="primary"
                on:click={openUpload}
                ><Icon name="upload" size={18} />{t("upload")}</button
              >{/if}{#if canEdit && tab === "actions"}<button
                class="primary"
                on:click={(event) => openAction(null, event.currentTarget)}
                ><Icon name="plus" size={18} />{t("addAction")}</button
              >{/if}
          </div>
        </div>
        {#if tab === "overview"}
          <div class="stats">
            <article>
              <div>
                <span>{t("implemented")}</span><span class="stat-icon"
                  ><Icon name="controls" /></span
                >
              </div>
              <strong
                >{dash.implemented}<small> / {dash.controls}</small></strong
              >
              <div class="mini-track"><i style={`width:${progress}%`}></i></div>
            </article>
            <article>
              <div>
                <span>{t("documents")}</span><span class="stat-icon"
                  ><Icon name="evidence" /></span
                >
              </div>
              <strong>{dash.evidence}</strong><button
                on:click={() => navigate("evidence")}>{t("evidence")} ↗</button
              >
            </article>
            <article>
              <div>
                <span>{t("openFindings")}</span><span class="stat-icon"
                  ><Icon name="findings" /></span
                >
              </div>
              <strong>{dash.findings}</strong><button
                on:click={() => navigate("findings")}>{t("review")} ↗</button
              >
            </article>
            <article>
              <div>
                <span>{t("openActions")}</span><span class="stat-icon"
                  ><Icon name="actions" /></span
                >
              </div>
              <strong>{dash.actions}</strong><button
                on:click={() => navigate("actions")}>{t("actions")} ↗</button
              >
            </article>
          </div>
          <div class="section-head">
            <div>
              <h2>{t("domains")}</h2>
              <p>{t("notifications")}</p>
            </div>
            <span class="pill neutral">08</span>
          </div>
          <div class="domain-grid">
            {#each domains as d, i}<button
                class="domain-card"
                on:click={() => navigate("controls", d.id)}
                ><div class="domain-top">
                  <span class="domain-number"
                    >{String(i + 1).padStart(2, "0")}</span
                  ><span class="arrow"><Icon name="arrow" size={18} /></span>
                </div>
                <h3>{domainName(d)}</h3>
                <div class="domain-meta">
                  <span>{d.controls} {t("controls")}</span><span
                    >{d.evidence} {t("documents")}</span
                  >
                </div>
                <div class="mini-track">
                  <i
                    style={`width:${d.controls ? (d.implemented / d.controls) * 100 : 0}%`}
                  ></i>
                </div>
                <div class="domain-footer">
                  <span
                    >{d.implemented}/{d.controls} {t("implementedStatus")}</span
                  >{#if d.open_findings}<span class="copper"
                      >{d.open_findings} {t("findings")}</span
                    >{:else}<span>—</span>{/if}
                </div></button
              >{/each}
          </div>
          <div class="lower-grid">
            <section class="panel">
              <div class="section-head">
                <h2>{t("jobs")}</h2>
                <button class="text-button" on:click={refresh}
                  >{t("refresh")} ↻</button
                >
              </div>
              {#if !dash.jobs.length}<div class="empty compact">
                  <span class="empty-icon">✧</span>
                  <h3>{t("noData")}</h3>
                  <p>{t("aiOnly")}</p>
                  <button
                    class="secondary"
                    on:click={() => navigate("settings")}>{t("codex")} →</button
                  >
                </div>{:else}{#each dash.jobs.slice(0, 5) as j}<div
                    class="job-row"
                  >
                    <span
                      ><strong
                        >{domainName(
                          domains.find((d: any) => d.id === j.domain) || {
                            name: j.domain,
                          },
                        )}</strong
                      ><small>{date(j.created_at)}</small>{#if j.error}<p
                          class="error-text"
                        >
                          {j.error}
                        </p>{/if}{#if j.summary}<p>{j.summary}</p>{/if}</span
                    ><span class:warn={j.status === "failed"} class="pill"
                      >{status(j.status)}</span
                    >
                  </div>{/each}{/if}
            </section>
            <section class="readiness-panel">
              <div class="eyebrow">KHETT / {t("readiness")}</div>
              <div class="ring" style={`--progress:${progress * 3.6}deg`}>
                <span>{progress}<small>%</small></span>
              </div>
              <h3>{t("readiness")}</h3>
              <p>{t("readinessHint")}</p>
              <button class="secondary" on:click={() => navigate("reports")}
                >{t("reports")} ↗</button
              >
            </section>
          </div>
        {:else if tab === "reports"}
          <div class="report-grid">
            {#each dash.reports as r, i}<article class="report-card">
                <div class="report-top">
                  <span class="document-icon"
                    ><Icon name="reports" size={26} /></span
                  ><small>{String(i + 1).padStart(2, "0")} / 12</small>
                </div>
                <h3>{reportNames[lang]?.[i] || r.name}</h3>
                <div class="export-options">
                  {#each ["pdf", "docx", "xlsx", "csv"] as format}<a
                      href={`/fe-api/khett/${org.id}/reports/${r.id}.${format}?lang=${lang}`}
                      download
                      aria-label={`${format.toUpperCase()} · ${reportNames[lang]?.[i] || r.name}`}
                      >{format.toUpperCase()}<Icon
                        name="download"
                        size={14}
                      /></a
                    >{/each}
                </div>
              </article>{/each}
          </div>
        {:else if tab === "settings"}
          <div class="settings-grid">
            <section class="panel codex-panel">
              <div class="section-head">
                <div class="codex-title">
                  <span class="codex-icon">⌘</span>
                  <h2>{t("codex")}</h2>
                </div>
                <span class:online={codex?.connected} class="pill"
                  >● {t(codex?.connected ? "connected" : "disconnected")}</span
                >
              </div>
              <p>{t("codexHint")}</p>
              {#if org.role === "admin"}{#if codex?.connected}<div
                    class="connected-account"
                  >
                    <span class="avatar">✓</span>
                    <div>
                      <strong>{codex.account?.email || "Codex"}</strong><small
                        >{codex.account?.planType || ""} · {codex.model}</small
                      >
                    </div>
                  </div>
                  <button
                    class="secondary"
                    disabled={busy}
                    on:click={() => connection("logout")}
                    >{t("logoutCodex")}</button
                  >{:else}<button
                    class="primary"
                    disabled={busy || !!codex?.login}
                    on:click={() => connection("login")}
                    >{busy ? "…" : t("loginCodex")} ↗</button
                  >{/if}{#if codex?.login}<div class="device-flow">
                    <h3>{t("waiting")}</h3>
                    <p>{t("loginSteps")}</p>
                    <a
                      href={codex.login.verificationUrl}
                      target="_blank"
                      rel="noopener noreferrer"
                      class="device-link">{codex.login.verificationUrl} ↗</a
                    >
                    <div class="code-line" dir="ltr">
                      <code>{codex.login.userCode}</code><button
                        class="secondary"
                        on:click={async () => {
                          try {
                            await navigator.clipboard.writeText(
                              codex.login.userCode,
                            );
                            notice = t("copied");
                          } catch {
                            failure = "Select and copy the displayed code.";
                          }
                        }}>{t("copyCode")}</button
                      >
                    </div>
                    <button
                      class="text-button"
                      disabled={busy}
                      on:click={() => connection("logout")}
                      >{t("cancel")}</button
                    >
                  </div>{/if}{#if codex?.error}<p class="error-text">
                    {codex.error}
                  </p>{/if}
                <p class="hint">{t("loginHelp")}</p>{:else}<p class="hint">
                  {t("admin")}: {t("codex")}
                </p>{/if}
            </section>
            <section class="panel">
              <div class="section-head">
                <h2>{t("security")}</h2>
                <span>◎</span>
              </div>
              <p>{t("mfaHint")}</p>
              <a class="secondary inline-button" href="/my-profile/settings"
                >{t("profile")} ↗</a
              >
              <div class="license-note">
                KHETT · AGPLv3<br /><small
                  >CISO Assistant Community v4.1.3</small
                ><br /><a href="/source/khett-source.tar.gz"
                  >{t("sourceCode")} ↗</a
                >
              </div>
            </section>
          </div>
          <section class="panel members-panel">
            <div class="section-head">
              <div>
                <h2>{t("members")}</h2>
                <p>{t("memberHint")}</p>
              </div>
            </div>
            {#if org.role === "admin"}<form
                class="member-form"
                on:submit|preventDefault={() =>
                  mutate(async () => {
                    await api(`${org.id}/members/`, "POST", {
                      email: memberEmail,
                      role: memberRole,
                    });
                    memberEmail = "";
                    notice = t("success");
                  })}
              >
                <label
                  >{t("email")}<input
                    type="email"
                    bind:value={memberEmail}
                    required
                  /></label
                ><label
                  >{t("role")}<select bind:value={memberRole}
                    >{#each ["admin", "analyst", "auditor", "viewer"] as r}<option
                        value={r}>{t(r)}</option
                      >{/each}</select
                  ></label
                ><button class="primary" disabled={busy}
                  >{t("addMember")}</button
                >
              </form>{/if}
            <div class="table-wrap">
              <table role="table">
                <thead role="rowgroup"
                  ><tr role="row"
                    ><th scope="col" role="columnheader">{t("email")}</th><th
                      scope="col"
                      role="columnheader">{t("role")}</th
                    ></tr
                  ></thead
                ><tbody role="rowgroup"
                  >{#each members as m}<tr role="row"
                      ><td role="cell" data-label={t("email")}>{m.email}</td><td
                        role="cell"
                        data-label={t("role")}
                        ><span class="pill">{t(m.role)}</span></td
                      ></tr
                    >{/each}</tbody
                >
              </table>
            </div>
          </section>
        {:else}
          <div class="toolbar">
            <div class="filters">
              <div class="search-field">
                <Icon name="search" size={18} /><input
                  type="search"
                  aria-label={t("search")}
                  class="search"
                  placeholder={t("search")}
                  bind:value={search}
                />
              </div>
              {#if ["controls", "evidence", "findings"].includes(tab)}<select
                  aria-label={t("domain")}
                  bind:value={selectedDomain}
                  on:change={refresh}
                  ><option value="">{t("allDomains")}</option
                  >{#each domains as d}<option value={d.id}
                      >{domainName(d)}</option
                    >{/each}</select
                >{/if}
            </div>
            <div class="toolbar-actions">
              {#if canEdit && ["controls", "evidence", "findings"].includes(tab)}<button
                  class="primary"
                  disabled={busy || !selectedDomain}
                  on:click={analyze}
                  ><Icon name="spark" size={18} />{t("analyze")}</button
                >{/if}<button
                class="secondary icon-button"
                aria-label={t("refresh")}
                disabled={loading}
                on:click={refresh}><Icon name="refresh" size={18} /></button
              >
            </div>
          </div>
          {#if dash.jobs.some( (j: any) => ["queued", "running"].includes(j.status) )}<div
              class="alert info"
              role="status"
            >
              ◌ {t("running")}
            </div>{/if}
          {#if loading && rows.length === 0}<div
              class="panel loading-state"
              role="status"
              aria-busy="true"
            >
              <span class="spinner"></span>{t("loading")}
            </div>
          {:else if !filtered.length}<section class="panel empty">
              <span class="empty-icon">▤</span>
              <h2>{t(search || selectedDomain ? "noResults" : "noData")}</h2>
              <p>
                {t(search || selectedDomain ? "noResultsHint" : "noDataHint")}
              </p>
              {#if search || selectedDomain}<button
                  class="secondary"
                  on:click={(event) => {
                    search = "";
                    selectedDomain = "";
                    refresh();
                  }}>{t("clearFilters")}</button
                >{/if}
            </section>
          {:else if tab === "findings"}<div class="finding-list">
              {#each filtered as f}<article class="panel finding-card">
                  <div class="finding-heading">
                    <div>
                      <span class="eyebrow"
                        >{f.control_code} · {f.severity}</span
                      >
                      <h3>{f.title}</h3>
                    </div>
                    <span class:warn={f.status === "draft"} class="pill"
                      >{status(f.status)}</span
                    >
                  </div>
                  <p>{f.description}</p>
                  <div class="recommendation">
                    <strong>{t("recommendation")}</strong>
                    <p>{f.recommendation}</p>
                  </div>
                  {#if f.citations?.length}<details>
                      <summary>{t("source")} · {f.citations.length}</summary
                      >{#each f.citations as citation}<blockquote>
                          <p>“{citation.quote}”</p>
                          <a
                            href={`/fe-api/khett/${org.id}/evidence/${citation.evidence_id}/download/`}
                            >{t("sourcePage")}
                            {citation.page} · {citation.evidence_id.slice(0, 8)} ↗</a
                          >
                        </blockquote>{/each}
                    </details>{/if}{#if f.review_note}<p class="hint">
                      {t("reviewNote")}: {f.review_note}
                    </p>{/if}
                  <div class="card-actions">
                    {#if canReview}<button
                        class="secondary"
                        on:click={(event) => {
                          edit = { ...f, status: "accepted", review_note: "" };
                          openModal("review", event.currentTarget);
                        }}>{t("review")}</button
                      >{/if}{#if canEdit}<button
                        class="text-button"
                        on:click={(event) => openAction(f, event.currentTarget)}
                        ><Icon name="plus" size={18} />{t("addAction")}</button
                      >{/if}
                  </div>
                </article>{/each}
            </div>
          {:else}<section class="panel table-panel">
              <div class="table-wrap">
                <table role="table">
                  <thead role="rowgroup"
                    ><tr role="row"
                      >{#if tab === "audit"}<th scope="col" role="columnheader"
                          >{t("event")}</th
                        ><th scope="col" role="columnheader">{t("actor")}</th
                        ><th scope="col" role="columnheader">{t("when")}</th
                        >{:else}<th scope="col" role="columnheader"
                          >{t("title")}</th
                        ><th scope="col" role="columnheader"
                          >{tab === "controls"
                            ? t("reference")
                            : tab === "actions"
                              ? t("owner")
                              : t("domain")}</th
                        ><th scope="col" role="columnheader">{t("status")}</th
                        ><th scope="col" role="columnheader"
                          >{tab === "actions"
                            ? t("due")
                            : tab === "evidence"
                              ? t("when")
                              : t("owner")}</th
                        ><th scope="col" role="columnheader"
                          ><span class="sr-only">{t("operations")}</span></th
                        >{/if}</tr
                    ></thead
                  ><tbody role="rowgroup"
                    >{#each filtered as r}<tr role="row"
                        >{#if tab === "audit"}<td
                            role="cell"
                            data-label={t("event")}
                            ><strong>{r.action}</strong><small class="row-small"
                              >{r.target}</small
                            ></td
                          ><td role="cell" data-label={t("actor")}
                            >{r.actor_email}</td
                          ><td role="cell" data-label={t("when")}
                            >{date(r.created_at)}</td
                          >{:else}<td role="cell" data-label={t("title")}
                            ><strong>{r.title}</strong><small class="row-small"
                              >{r.code || r.filename || ""}</small
                            ></td
                          ><td
                            role="cell"
                            data-label={tab === "controls"
                              ? t("reference")
                              : tab === "actions"
                                ? t("owner")
                                : t("domain")}
                            >{tab === "controls"
                              ? r.framework
                              : tab === "actions"
                                ? r.owner
                                : domainName(
                                    domains.find(
                                      (d: any) => d.id === r.domain,
                                    ) || { name: r.domain },
                                  )}</td
                          ><td role="cell" data-label={t("status")}
                            ><span
                              class:warn={[
                                "failed",
                                "open",
                                "not_assessed",
                              ].includes(r.status)}
                              class="pill">{status(r.status)}</span
                            >{#if r.error}<small class="error-text"
                                >{r.error}</small
                              >{/if}</td
                          ><td
                            role="cell"
                            data-label={tab === "actions"
                              ? t("due")
                              : tab === "evidence"
                                ? t("when")
                                : t("owner")}
                            >{tab === "actions"
                              ? r.due_date
                              : tab === "evidence"
                                ? date(r.created_at)
                                : r.owner || "—"}</td
                          ><td role="cell" class="row-actions"
                            >{#if tab === "evidence"}<a
                                class="text-button"
                                href={`/fe-api/khett/${org.id}/evidence/${r.id}/download/`}
                                aria-label={`${t("download")} · ${r.title}`}
                                ><Icon name="download" size={18} />{t(
                                  "download",
                                )}</a
                              >{:else if canEdit}<button
                                class="text-button"
                                on:click={(event) => {
                                  edit = { ...r };
                                  openModal(
                                    tab === "controls" ? "control" : "action", event.currentTarget
                                  );
                                }}>{t("edit")} ↗</button
                              >{/if}</td
                          >{/if}</tr
                      >{/each}</tbody
                  >
                </table>
              </div>
              <div class="table-footer">{filtered.length} {t("count")}</div>
            </section>{/if}
        {/if}
      {/if}
      <footer>
        <span>KHETT</span><span>{t("tagline")}</span><span
          >© {new Date().getFullYear()} · AGPLv3</span
        >
      </footer>
    </main>
  </div>
  {#if modal}<div class="modal-backdrop" role="presentation">
      <section
        class="modal"
        use:focusDialog
        role="dialog"
        aria-modal="true"
        aria-label={t(
          modal === "upload"
            ? "upload"
            : modal === "control"
              ? "changeControl"
              : modal === "review"
                ? "review"
                : modal === "organization"
                  ? "newOrg"
                  : "addAction",
        )}
        tabindex="-1"
      >
        <div class="section-head">
          <h2>
            {t(
              modal === "upload"
                ? "upload"
                : modal === "control"
                  ? "changeControl"
                  : modal === "review"
                    ? "review"
                    : modal === "organization"
                      ? "newOrg"
                      : "addAction",
            )}
          </h2>
          <button
            type="button"
            class="theme"
            disabled={busy}
            on:click={() => (modal = "")}
            aria-label={t("close")}>×</button
          >
        </div>
        {#if failure}<div class="alert error" role="alert">{failure}</div>{/if}
        <form
          on:submit|preventDefault={() =>
            modal === "upload"
              ? upload()
              : modal === "organization"
                ? mutate(async () => {
                    const o = await api("organizations/", "POST", {
                      name: orgName,
                    });
                    modal = "";
                    await goto("/workspace?org=" + o.id, {
                      invalidateAll: true,
                    });
                    dash = data.dashboard;
                    await navigate("overview");
                  })
                : save()}
        >
          {#if modal === "organization"}<p>{t("newOrgHint")}</p>
            <label
              >{t("name")}<input
                bind:value={orgName}
                required
                maxlength="180"
              /></label
            >
          {:else if modal === "upload"}<p>{t("uploadHint")}</p>
            <label
              >{t("title")}<input
                bind:value={edit.title}
                maxlength="250"
              /></label
            ><label
              >{t("domain")}<select bind:value={edit.domain}
                >{#each domains as d}<option value={d.id}
                    >{domainName(d)}</option
                  >{/each}</select
              ></label
            ><label class="file-input"
              >{t("file")}<input
                type="file"
                accept=".pdf,.docx,.txt,.md,.csv,.xlsx"
                required
                on:change={(e) =>
                  (selectedFile = e.currentTarget.files?.[0] || null)}
              /><small>{t("fileHint")}</small></label
            >
          {:else if modal === "control"}<p>{edit.code} · {edit.title}</p>
            <label
              >{t("owner")}<input
                bind:value={edit.owner}
                maxlength="180"
              /></label
            ><label
              >{t("status")}<select bind:value={edit.status}
                >{#each ["not_assessed", "in_progress", "implemented", "not_applicable"] as s}<option
                    value={s}>{status(s)}</option
                  >{/each}</select
              ></label
            >
          {:else if modal === "review"}<p>{edit.title}</p>
            <label
              >{t("status")}<select bind:value={edit.status}
                ><option value="accepted">{t("accept")}</option><option
                  value="dismissed">{t("dismiss")}</option
                ><option value="remediated">{t("remediate")}</option></select
              ></label
            ><label
              >{t("reviewNote")}<textarea
                rows="4"
                bind:value={edit.review_note}
                required
              ></textarea></label
            >
          {:else}<label
              >{t("actionTitle")}<input
                bind:value={edit.title}
                maxlength="250"
                required
              /></label
            >
            <div class="form-columns">
              <label
                >{t("owner")}<input
                  bind:value={edit.owner}
                  maxlength="180"
                  required
                /></label
              ><label
                >{t("due")}<input
                  type="date"
                  bind:value={edit.due_date}
                  required
                /></label
              >
            </div>
            <label
              >{t("status")}<select bind:value={edit.status}
                >{#each ["open", "in_progress", "done"] as s}<option value={s}
                    >{status(s)}</option
                  >{/each}</select
              ></label
            ><label
              >{t("notes")}<textarea
                rows="3"
                bind:value={edit.notes}
                required={edit.status === "done"}
              ></textarea></label
            >{/if}
          <div class="modal-actions">
            <button
              type="button"
              class="secondary"
              disabled={busy}
              on:click={() => (modal = "")}>{t("cancel")}</button
            ><button class="primary" disabled={busy}
              >{busy
                ? "…"
                : t(
                    modal === "upload"
                      ? "upload"
                      : modal === "organization"
                        ? "create"
                        : "save",
                  )}</button
            >
          </div>
        </form>
      </section>
    </div>{/if}
</div>

<style>
  /* Fluid layout: desktop navigation, tablet drawer, phone record cards. */
  :global(body) {
    margin: 0;
  }
  .khett {
    --bg: #f5f6f2;
    --card: #fff;
    --text: #24372d;
    --muted: #66736a;
    --line: #dfe5dd;
    --soft: #f0f3ed;
    --copper: #965631;
    --green: #315d46;
    --shadow: 0 4px 20px #24372d05;
    font-family: Inter, "Segoe UI", Tahoma, Arial, sans-serif;
    background: var(--bg);
    color: var(--text);
    min-height: 100dvh;
    font-size: 14px;
    line-height: 1.6;
    overflow-wrap: anywhere;
    color-scheme: light;
  }
  .khett.night {
    --bg: #131c17;
    --card: #1c2921;
    --text: #eef3ed;
    --muted: #adbaaf;
    --line: #34473a;
    --soft: #25372b;
    --copper: #edb58c;
    --green: #a8d3b5;
    --shadow: 0 4px 20px #0001;
    color-scheme: dark;
  }
  .khett :global(*) {
    box-sizing: border-box;
  }
  .khett button,
  .khett input,
  .khett select,
  .khett textarea {
    font: inherit;
  }
  .khett button,
  .khett a,
  .khett select {
    cursor: pointer;
    touch-action: manipulation;
  }
  .khett button:disabled {
    cursor: not-allowed;
    opacity: 0.5;
  }
  .khett a {
    color: inherit;
    text-decoration: none;
  }
  .khett :is(button, a, input, select, textarea, summary):focus-visible {
    outline: 3px solid var(--copper);
    outline-offset: 3px;
  }
  .khett :is(main, h1):focus {
    outline: none;
  }
  .khett :is(button, a) {
    -webkit-tap-highlight-color: transparent;
  }
  .khett :global(svg) {
    flex-shrink: 0;
  }
  .sr-only {
    position: absolute;
    width: 1px;
    height: 1px;
    clip-path: inset(50%);
    overflow: hidden;
  }
  .skip-link {
    position: fixed;
    inset-block-start: 8px;
    inset-inline-start: 16px;
    transform: translateY(-200%);
    background: var(--card);
    padding: 12px 20px;
    border: 2px solid var(--green);
    border-radius: 8px;
    z-index: 120;
  }
  .skip-link:focus {
    transform: translateY(0);
  }
  .khett aside {
    position: fixed;
    inset-block: 0;
    inset-inline-start: 0;
    width: 264px;
    background: #20372b;
    color: #d8e3d9;
    display: flex;
    flex-direction: column;
    padding: 28px 18px 20px;
    z-index: 60;
    overflow-y: auto;
    overscroll-behavior: contain;
    scrollbar-width: thin;
    scrollbar-color: #536856 transparent;
  }
  .brand {
    display: block;
    margin: 0 14px 25px;
    flex-shrink: 0;
  }
  .brand img {
    width: 164px;
    height: 60px;
    object-fit: contain;
    margin-inline-start: -9px;
  }
  .brand span {
    display: block;
    font-size: 12px;
    color: #b7c7ba;
    margin-top: -4px;
  }
  .org-switch {
    display: flex;
    align-items: center;
    gap: 10px;
    background: #2c4635;
    border: 1px solid #4a604e;
    border-radius: 10px;
    padding: 12px;
    margin-bottom: 26px;
  }
  .org-icon {
    font-size: 24px;
    color: #dfb893;
    flex-shrink: 0;
  }
  .org-switch label {
    min-width: 0;
    flex: 1;
  }
  .org-switch small {
    display: block;
    font-size: 10px;
    letter-spacing: 1px;
    color: #bdcbbb;
  }
  .khett .org-switch select {
    background: transparent;
    color: #fff;
    border: 0;
    width: 100%;
    min-height: 36px;
    font-size: 13px;
    padding: 3px 0;
    min-width: 0;
  }
  .org-switch option {
    background: #283e2f;
    color: white;
  }
  .nav-caption {
    font-size: 10px;
    font-weight: 600;
    letter-spacing: 1.7px;
    color: #a8bcab;
    margin: 0 14px 10px;
  }
  nav {
    display: flex;
    flex-direction: column;
    gap: 4px;
    margin-bottom: 25px;
  }
  nav button {
    border: 0;
    background: transparent;
    color: #cfdbce;
    padding: 12px 14px;
    text-align: start;
    display: flex;
    align-items: center;
    gap: 12px;
    font-size: 13px;
    min-height: 46px;
    border-radius: 8px;
    line-height: 1.4;
  }
  nav button:hover {
    background: #304c39;
    color: #fff;
  }
  nav button.active {
    background: #e9e7da;
    color: #20372b;
    font-weight: 600;
    box-shadow: 0 2px 6px #0001;
  }
  .nav-icon {
    display: flex;
    color: inherit;
  }
  nav b {
    margin-inline-start: auto;
    background: #d1bfaa;
    border-radius: 5px;
    font-size: 11px;
    min-width: 23px;
    padding: 1px 5px;
    text-align: center;
  }
  .core-links {
    border-top: 1px solid #465c4b;
    padding: 18px 14px 0;
    display: flex;
    flex-direction: column;
    gap: 2px;
  }
  .core-links small {
    font-size: 10px;
    letter-spacing: 1.4px;
    color: #a8bcab;
    margin-bottom: 6px;
    text-transform: uppercase;
  }
  .core-links a {
    font-size: 12px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    min-height: 38px;
  }
  .core-links a:hover {
    color: #edc19b;
  }
  .sidebar-bottom {
    margin-top: auto;
    padding-top: 24px;
  }
  .user {
    display: flex;
    align-items: center;
    gap: 10px;
    padding: 16px 8px;
    border-top: 1px solid #465c4b;
  }
  .avatar {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    background: #e8dfce;
    color: #5d4c32;
    width: 38px;
    height: 38px;
    border-radius: 50%;
    font-weight: 600;
    font-size: 14px;
    flex-shrink: 0;
  }
  .user strong {
    font-size: 13px;
    color: #fff;
    display: block;
  }
  .user small {
    font-size: 12px;
    color: #b4c5b2;
    display: block;
  }
  .user > span:last-child {
    margin-inline-start: auto;
  }
  .bottom-links {
    display: flex;
    gap: 8px;
    justify-content: space-between;
    font-size: 11px;
    color: #bacbb9;
  }
  .bottom-links a {
    padding: 10px 2px;
  }
  .body {
    margin-inline-start: 264px;
    min-width: 0;
  }
  .topbar {
    height: 80px;
    border-bottom: 1px solid var(--line);
    background: var(--card);
    display: flex;
    gap: 16px;
    align-items: center;
    justify-content: space-between;
    padding: 0 clamp(24px, 3vw, 52px);
    position: sticky;
    top: 0;
    z-index: 30;
  }
  .breadcrumbs {
    display: flex;
    gap: 16px;
    font-size: 13px;
    align-items: center;
    min-width: 0;
  }
  .breadcrumbs > span:first-of-type {
    color: var(--muted);
    letter-spacing: 2px;
    font-size: 11px;
    font-weight: 700;
  }
  .slash {
    color: var(--muted);
  }
  .breadcrumbs strong {
    font-weight: 500;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .top-actions {
    display: flex;
    align-items: center;
    gap: 14px;
    flex-shrink: 0;
  }
  .khett .top-actions select {
    background: transparent;
    border: 0;
    font-size: 13px;
    width: 104px;
    padding: 8px;
    min-height: 44px;
  }
  .theme,
  .mobile-toggle {
    display: inline-flex;
    align-items: center;
    justify-content: center;
    border: 1px solid var(--line);
    background: var(--card);
    color: var(--text);
    border-radius: 9px;
    width: 44px;
    height: 44px;
    flex-shrink: 0;
    font-size: 24px;
  }
  .small-avatar {
    width: 38px;
    height: 38px;
    font-size: 13px;
  }
  .mobile-toggle,
  .drawer-close {
    display: none;
  }
  main {
    max-width: 1660px;
    padding: 38px clamp(24px, 3vw, 52px) 0;
    margin: auto;
    min-width: 0;
  }
  .page-heading {
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 24px;
    margin-bottom: 30px;
  }
  .page-heading > div:first-child {
    min-width: 0;
  }
  .eyebrow {
    font-size: 11px;
    font-weight: 600;
    letter-spacing: 1.5px;
    text-transform: uppercase;
    color: var(--muted);
    display: flex;
    align-items: center;
    flex-wrap: wrap;
    gap: 10px;
    margin-bottom: 10px;
  }
  .demo {
    font-size: 11px;
    letter-spacing: 0;
    font-weight: 500;
    text-transform: none;
    color: var(--copper);
    background: var(--card);
    border: 1px solid var(--line);
    padding: 3px 9px;
    border-radius: 6px;
  }
  h1 {
    font-size: clamp(27px, 2.6vw, 38px);
    line-height: 1.2;
    font-weight: 600;
    letter-spacing: -1.1px;
    margin: 0 0 12px;
    text-wrap: balance;
  }
  p {
    margin: 0;
    color: var(--muted);
    font-size: 14px;
    line-height: 1.75;
  }
  .page-heading p {
    max-width: 700px;
  }
  .heading-actions {
    display: flex;
    gap: 8px;
    flex-shrink: 0;
    flex-wrap: wrap;
  }
  .primary,
  .secondary {
    display: inline-flex;
    justify-content: center;
    align-items: center;
    gap: 9px;
    min-height: 44px;
    border: 1px solid transparent;
    border-radius: 8px;
    padding: 10px 16px;
    font-size: 13px;
    font-weight: 600;
    line-height: 1.5;
    text-align: center;
  }
  .primary {
    background: #315a42;
    color: #fff;
    box-shadow: 0 2px 3px #0000000a;
  }
  .primary:hover {
    background: #254a35;
  }
  .night .primary {
    background: #c5d9b8;
    color: #183323;
  }
  .night .primary:hover {
    background: #dce9d3;
  }
  .secondary {
    background: var(--card);
    color: var(--text);
    border-color: var(--line);
  }
  .secondary:hover {
    border-color: var(--copper);
    background: var(--soft);
  }
  .inline-button {
    margin-top: 20px;
  }
  .stats {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 18px;
    margin-bottom: 34px;
  }
  .stats article {
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 12px;
    padding: 20px 22px;
    box-shadow: var(--shadow);
    min-width: 0;
  }
  .stats article > div:first-child {
    display: flex;
    gap: 8px;
    justify-content: space-between;
    align-items: center;
    font-size: 12px;
    color: var(--muted);
  }
  .stat-icon {
    display: flex;
    align-items: center;
    justify-content: center;
    border-radius: 8px;
    color: var(--copper);
    background: var(--soft);
    padding: 8px;
  }
  .stats strong {
    font-size: 36px;
    font-weight: 600;
    display: block;
    line-height: 1.4;
    margin: 10px 0 5px;
    letter-spacing: -1.2px;
    font-variant-numeric: tabular-nums;
  }
  .stats strong small {
    font-size: 17px;
    color: var(--muted);
    font-weight: 400;
    letter-spacing: 0;
  }
  .stats button {
    background: none;
    border: 0;
    color: var(--green);
    font-size: 12px;
    min-height: 36px;
    padding: 4px 0;
    text-align: start;
  }
  .mini-track {
    height: 5px;
    background: var(--soft);
    border-radius: 5px;
    overflow: hidden;
  }
  .mini-track i {
    display: block;
    background: #8b9f78;
    height: 100%;
    border-radius: 5px;
  }
  .stats .mini-track {
    margin-top: 22px;
    margin-bottom: 14px;
  }
  .section-head {
    display: flex;
    justify-content: space-between;
    align-items: center;
    gap: 16px;
    margin-bottom: 20px;
  }
  .section-head > div {
    min-width: 0;
  }
  h2 {
    font-size: 18px;
    font-weight: 600;
    letter-spacing: -0.3px;
    margin: 0;
    line-height: 1.45;
  }
  .section-head p {
    font-size: 13px;
    margin-top: 5px;
  }
  .pill {
    display: inline-flex;
    align-items: center;
    max-width: 100%;
    font-size: 11px;
    line-height: 1.5;
    background: var(--soft);
    color: var(--green);
    border: 1px solid var(--line);
    padding: 5px 9px;
    border-radius: 6px;
    font-weight: 500;
  }
  .pill.warn {
    color: var(--copper);
  }
  .section-head > .pill {
    flex-shrink: 0;
  }
  .pill.neutral {
    color: var(--muted);
  }
  .pill.online {
    background: var(--soft);
    color: var(--green);
  }
  .domain-grid {
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 18px;
    margin-bottom: 32px;
  }
  .domain-card {
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 12px;
    padding: 22px;
    text-align: start;
    transition:
      transform 0.15s,
      border-color 0.15s,
      box-shadow 0.15s;
    color: var(--text);
    min-width: 0;
    box-shadow: var(--shadow);
  }
  .domain-card:hover {
    transform: translateY(-3px);
    border-color: #b99d83;
    box-shadow: 0 8px 24px #24372d0c;
  }
  .domain-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 22px;
  }
  .domain-number {
    font-size: 12px;
    color: var(--copper);
    font-family: monospace;
    background: var(--soft);
    border: 1px solid var(--line);
    padding: 5px 9px;
    border-radius: 6px;
  }
  .arrow {
    display: flex;
    color: var(--muted);
  }
  .khett[dir="rtl"] .arrow {
    transform: scaleX(-1);
  }
  h3 {
    font-size: 16px;
    font-weight: 600;
    line-height: 1.45;
    margin: 0 0 14px;
    text-wrap: pretty;
  }
  .domain-card h3 {
    min-height: 46px;
  }
  .domain-meta {
    display: flex;
    flex-wrap: wrap;
    gap: 5px 12px;
    font-size: 12px;
    color: var(--muted);
    margin-bottom: 19px;
  }
  .domain-footer {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 4px 10px;
    margin-top: 12px;
    font-size: 11px;
    color: var(--muted);
  }
  .copper {
    color: var(--copper);
  }
  .lower-grid {
    display: grid;
    grid-template-columns: minmax(0, 1.7fr) minmax(0, 1fr);
    gap: 22px;
  }
  .panel {
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 12px;
    padding: 26px;
    min-width: 0;
    box-shadow: var(--shadow);
  }
  .text-button {
    display: inline-flex;
    align-items: center;
    gap: 7px;
    justify-content: center;
    border: 0;
    background: none;
    color: var(--green);
    font-size: 13px;
    min-height: 44px;
    padding: 8px 2px;
  }
  .job-row {
    display: flex;
    align-items: flex-start;
    justify-content: space-between;
    padding: 17px 0;
    border-top: 1px solid var(--line);
    gap: 16px;
  }
  .job-row > span:first-child {
    min-width: 0;
  }
  .job-row > .pill {
    flex-shrink: 0;
  }
  .job-row strong {
    font-size: 14px;
    font-weight: 500;
    display: block;
  }
  .job-row small {
    font-size: 12px;
    color: var(--muted);
  }
  .job-row p {
    font-size: 12px;
    margin-top: 7px;
  }
  .readiness-panel {
    border: 1px solid #d8dfcd;
    background: #eaf0e1;
    color: #35462e;
    border-radius: 12px;
    padding: 28px;
    text-align: center;
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
  }
  .night .readiness-panel {
    background: #283d2a;
    border-color: #415a3e;
    color: #e3eddc;
  }
  .readiness-panel .eyebrow {
    font-size: 10px;
    justify-content: center;
  }
  .ring {
    --progress: 0deg;
    width: 140px;
    height: 140px;
    border-radius: 50%;
    margin: 22px auto;
    background: conic-gradient(#879d70 var(--progress), #d0dbc5 0);
    display: grid;
    place-items: center;
  }
  .ring > span {
    display: flex;
    align-items: baseline;
    justify-content: center;
    padding-top: 28px;
    width: 120px;
    height: 120px;
    border-radius: 50%;
    background: #eaf0e1;
    font-size: 38px;
    font-weight: 500;
  }
  .night .ring > span {
    background: #283d2a;
  }
  .ring small {
    font-size: 16px;
    margin-inline-start: 3px;
  }
  .readiness-panel h3 {
    margin-bottom: 8px;
  }
  .readiness-panel p {
    font-size: 12px;
    max-width: 270px;
    margin: 0 auto 22px;
  }
  .readiness-panel .secondary {
    background: transparent;
    border-color: #9fae90;
  }
  .empty {
    text-align: center;
    padding: 56px 24px;
    color: var(--muted);
  }
  .empty h2,
  .empty h3 {
    color: var(--text);
    margin-bottom: 8px;
  }
  .empty p {
    margin-bottom: 22px;
  }
  .empty.compact {
    padding: 22px;
  }
  .empty-icon {
    display: block;
    font-size: 30px;
    color: var(--copper);
    margin-bottom: 14px;
  }
  .toolbar {
    display: flex;
    flex-wrap: wrap;
    justify-content: space-between;
    gap: 14px;
    align-items: center;
    margin-bottom: 22px;
  }
  .filters,
  .toolbar-actions {
    display: flex;
    gap: 10px;
    min-width: 0;
  }
  .filters {
    flex: 1;
    flex-wrap: wrap;
  }
  .filters > select {
    flex: 1;
    min-width: 170px;
    max-width: 320px;
  }
  .khett input,
  .khett select,
  .khett textarea {
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 8px;
    padding: 11px 12px;
    font-size: 14px;
    line-height: 1.5;
    color: var(--text);
    max-width: 100%;
    min-width: 0;
    min-height: 44px;
  }
  .khett input::placeholder {
    color: var(--muted);
    opacity: 1;
  }
  .search-field {
    position: relative;
    display: flex;
    align-items: center;
    flex: 1;
    min-width: 200px;
    max-width: 340px;
  }
  .search-field > :global(svg) {
    position: absolute;
    inset-inline-start: 14px;
    pointer-events: none;
    color: var(--muted);
  }
  .khett .search {
    width: 100%;
    padding-inline-start: 42px;
  }
  .icon-button {
    width: 44px;
    padding: 10px;
    flex-shrink: 0;
  }
  .table-panel {
    padding: 0;
    overflow: hidden;
  }
  .table-wrap {
    overflow-x: auto;
    max-width: 100%;
    overscroll-behavior-inline: contain;
  }
  table {
    width: 100%;
    border-collapse: collapse;
    text-align: start;
    font-size: 13px;
  }
  th {
    text-align: start;
    font-size: 11px;
    font-weight: 600;
    color: var(--muted);
    background: var(--soft);
    padding: 15px 20px;
  }
  td {
    padding: 18px 20px;
    border-top: 1px solid var(--line);
    font-size: 13px;
    max-width: 350px;
    overflow-wrap: anywhere;
    vertical-align: top;
  }
  td strong {
    font-weight: 500;
    font-size: 14px;
  }
  tbody tr:hover {
    background: var(--soft);
  }
  td small {
    display: block;
  }
  .row-small {
    font-size: 11px;
    color: var(--muted);
    margin-top: 5px;
  }
  .row-actions .text-button {
    white-space: nowrap;
  }
  .table-footer {
    font-size: 12px;
    color: var(--muted);
    padding: 14px 20px;
    border-top: 1px solid var(--line);
  }
  .report-grid {
    display: grid;
    grid-template-columns: repeat(3, minmax(0, 1fr));
    gap: 20px;
  }
  .report-card {
    display: flex;
    flex-direction: column;
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 12px;
    padding: 24px;
    min-width: 0;
    box-shadow: var(--shadow);
  }
  .report-top {
    display: flex;
    justify-content: space-between;
    align-items: center;
    margin-bottom: 26px;
  }
  .report-top small {
    color: var(--muted);
    font-family: monospace;
    font-size: 12px;
  }
  .document-icon {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 48px;
    height: 48px;
    background: var(--soft);
    border-radius: 10px;
    color: var(--copper);
  }
  .report-card h3 {
    min-height: 48px;
    margin-bottom: 24px;
  }
  .export-options {
    border-top: 1px solid var(--line);
    padding-top: 14px;
    margin-top: auto;
    display: grid;
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 6px;
  }
  .export-options a {
    display: flex;
    justify-content: center;
    align-items: center;
    gap: 5px;
    min-height: 44px;
    font-size: 10px;
    color: var(--green);
    font-weight: 600;
    border: 1px solid transparent;
    border-radius: 6px;
  }
  .export-options a:hover {
    background: var(--soft);
    border-color: var(--line);
  }
  .settings-grid {
    display: grid;
    grid-template-columns: minmax(0, 1.5fr) minmax(0, 1fr);
    gap: 22px;
    margin-bottom: 22px;
  }
  .codex-panel > .section-head {
    flex-wrap: wrap;
  }
  .codex-panel > p {
    margin-bottom: 22px;
  }
  .codex-title {
    display: flex;
    align-items: center;
    gap: 12px;
  }
  .codex-icon {
    font-size: 28px;
    color: var(--copper);
  }
  .device-flow {
    padding: 20px;
    background: var(--soft);
    border: 1px solid var(--line);
    border-radius: 8px;
    margin-top: 20px;
  }
  .device-flow h3 {
    margin-bottom: 8px;
  }
  .device-link {
    font-size: 14px !important;
    color: var(--green) !important;
    text-decoration: underline !important;
    display: block;
    margin: 14px 0;
    overflow-wrap: anywhere;
    padding-block: 6px;
  }
  .code-line {
    display: flex;
    align-items: center;
    gap: 15px;
    margin-bottom: 16px;
    flex-wrap: wrap;
  }
  .code-line code {
    letter-spacing: 4px;
    font-size: 26px;
    font-family: monospace;
    color: var(--text);
    background: none;
  }
  .hint {
    font-size: 12px !important;
    margin-top: 16px;
  }
  .license-note {
    margin-top: 30px;
    border-top: 1px solid var(--line);
    padding-top: 20px;
    font-size: 13px;
    color: var(--muted);
    line-height: 2;
  }
  .license-note a {
    color: var(--green);
    display: inline-block;
    padding-block: 6px;
  }
  .connected-account {
    display: flex;
    align-items: center;
    gap: 12px;
    padding: 18px 0;
  }
  .connected-account strong {
    font-size: 14px;
    display: block;
  }
  .connected-account small {
    font-size: 12px;
    color: var(--muted);
  }
  .member-form {
    display: flex;
    flex-wrap: wrap;
    align-items: flex-end;
    gap: 12px;
    margin-bottom: 28px;
  }
  .member-form label:first-child {
    flex: 1;
    min-width: 200px;
  }
  .khett label {
    font-size: 13px;
    font-weight: 500;
    display: block;
  }
  .khett label > input,
  .khett label > select,
  .khett label > textarea {
    display: block;
    width: 100%;
    margin-top: 8px;
  }
  .finding-list {
    display: flex;
    flex-direction: column;
    gap: 20px;
  }
  .finding-heading {
    display: flex;
    justify-content: space-between;
    gap: 18px;
    align-items: flex-start;
  }
  .finding-heading h3 {
    font-size: 18px;
  }
  .finding-heading > .pill {
    flex-shrink: 0;
  }
  .finding-card > p {
    color: var(--text);
    font-size: 14px;
  }
  .recommendation {
    background: var(--soft);
    border-inline-start: 3px solid #b89b7d;
    padding: 16px 20px;
    margin-top: 20px;
    border-radius: 0 8px 8px 0;
  }
  .recommendation strong {
    font-size: 12px;
    color: var(--copper);
  }
  .recommendation p {
    font-size: 13px;
    margin-top: 5px;
  }
  details {
    margin-top: 17px;
    font-size: 13px;
  }
  summary {
    cursor: pointer;
    color: var(--green);
    padding-block: 10px;
    min-height: 44px;
  }
  blockquote {
    margin: 12px 0 0;
    padding: 16px 20px;
    border: 1px solid var(--line);
    border-radius: 8px;
  }
  blockquote p {
    white-space: pre-wrap;
    font-size: 13px;
  }
  blockquote a {
    display: inline-block;
    margin-top: 10px;
    color: var(--green) !important;
    font-size: 12px;
    padding-block: 8px;
  }
  .card-actions {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    margin-top: 22px;
  }
  .alert {
    padding: 14px 16px;
    border-radius: 8px;
    margin-bottom: 20px;
    font-size: 14px;
    display: flex;
    align-items: center;
    justify-content: space-between;
    gap: 15px;
    overflow-wrap: anywhere;
  }
  .alert button {
    border: 0;
    background: none;
    font-size: 24px;
    min-width: 44px;
    min-height: 44px;
    flex-shrink: 0;
  }
  .alert.error {
    background: #fff1e9;
    color: #853723;
    border: 1px solid #eac7b7;
  }
  .alert.success {
    background: #edf5e8;
    color: #38603d;
    border: 1px solid #c6ddc0;
  }
  .night .alert.error {
    background: #412d25;
    color: #ffcbaf;
    border-color: #705044;
  }
  .night .alert.success {
    background: #243e2b;
    color: #c0e1bb;
    border-color: #4b6545;
  }
  .alert.info {
    background: var(--card);
    color: var(--green);
    border: 1px solid var(--line);
  }
  .error-text {
    color: var(--copper) !important;
    font-size: 12px;
  }
  .modal-backdrop {
    position: fixed;
    inset: 0;
    z-index: 100;
    background: #102019b3;
    backdrop-filter: blur(4px);
    display: flex;
    align-items: center;
    justify-content: center;
    padding: 24px;
    overscroll-behavior: contain;
  }
  .modal {
    background: var(--card);
    border: 1px solid var(--line);
    border-radius: 16px;
    width: 580px;
    max-width: 100%;
    max-height: calc(100dvh - 48px);
    overflow-y: auto;
    overscroll-behavior: contain;
    padding: 28px;
    box-shadow: 0 30px 100px #0003;
    scroll-padding-block: 20px;
  }
  .modal form > label {
    margin-top: 20px;
  }
  .modal form > p {
    margin-bottom: 12px;
  }
  .modal textarea {
    resize: vertical;
  }
  .modal-actions {
    display: flex;
    justify-content: flex-end;
    gap: 10px;
    margin-top: 28px;
    padding-top: 20px;
    border-top: 1px solid var(--line);
  }
  .form-columns {
    display: grid;
    grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
    gap: 15px;
    margin-top: 20px;
  }
  .file-input {
    padding: 18px;
    background: var(--soft);
    border: 1px dashed #aeb8a3;
    border-radius: 8px;
  }
  .file-input small {
    display: block;
    font-size: 12px;
    color: var(--muted);
    margin-top: 10px;
  }
  .file-input input {
    background: transparent !important;
    border: 0 !important;
    padding: 12px 0 !important;
  }
  footer {
    display: flex;
    flex-wrap: wrap;
    gap: 12px;
    align-items: center;
    border-top: 1px solid var(--line);
    margin-top: 40px;
    padding: 24px 0 max(24px, env(safe-area-inset-bottom));
    font-size: 11px;
    color: var(--muted);
  }
  footer span:first-child {
    font-weight: 700;
    letter-spacing: 2px;
    color: var(--copper);
  }
  footer span:last-child {
    margin-inline-start: auto;
  }
  .loading-state {
    display: flex;
    align-items: center;
    justify-content: center;
    gap: 14px;
    min-height: 220px;
    color: var(--muted);
  }
  .spinner {
    width: 24px;
    height: 24px;
    border: 2px solid var(--line);
    border-top-color: var(--green);
    border-radius: 50%;
    animation: spin 0.8s linear infinite;
  }
  @keyframes spin {
    to {
      transform: rotate(360deg);
    }
  }
  @media (min-width: 1600px) {
    main {
      padding-top: 48px;
    }
    .domain-card {
      padding: 26px;
    }
    .stats article {
      padding: 24px;
    }
    .page-heading {
      margin-bottom: 38px;
    }
  }
  @media (max-width: 1279px) {
    .domain-grid,
    .stats {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .report-grid {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .settings-grid {
      grid-template-columns: 1fr;
    }
    .page-heading {
      align-items: flex-start;
      flex-wrap: wrap;
    }
    .domain-card h3 {
      min-height: 24px;
    }
    .lower-grid {
      grid-template-columns: minmax(0, 1.4fr) minmax(0, 1fr);
    }
  }
  @media (max-width: 1023px) {
    .khett aside {
      width: 300px;
      max-width: calc(100vw - 48px);
      visibility: hidden;
      transform: translateX(-100%);
      padding-top: 32px;
      transition:
        transform 0.2s,
        visibility 0.2s;
      z-index: 60;
    }
    .khett[dir="rtl"] aside {
      transform: translateX(100%);
    }
    .khett aside.mobile-open {
      visibility: visible;
      transform: translateX(0);
      box-shadow: 10px 0 48px #0003;
    }
    .body {
      margin-inline-start: 0;
    }
    .mobile-toggle {
      display: inline-flex;
      border: 0;
      background: var(--soft);
    }
    .drawer-close {
      display: inline-flex;
      position: absolute;
      inset-inline-end: 14px;
      top: 16px;
      background: #304c39;
      color: #fff;
      border-color: #5d7361;
    }
    .nav-backdrop {
      position: fixed;
      inset: 0;
      background: #0e1e16a8;
      border: 0;
      z-index: 50;
      backdrop-filter: blur(3px);
    }
    .topbar {
      height: 72px;
      padding-inline: 24px;
    }
    .brand {
      margin-inline-start: 8px;
    }
    .brand img {
      width: 148px;
    }
    .breadcrumbs > span:first-of-type,
    .breadcrumbs .slash {
      display: none;
    }
    .org-switch select {
      width: 100%;
    }
    main {
      padding: 30px 24px 0;
    }
    .core-links a {
      min-height: 44px;
    }
  }
  @media (max-width: 767px) {
    .topbar {
      padding-inline: 16px;
      gap: 10px;
      height: 68px;
    }
    .breadcrumbs {
      gap: 10px;
      font-size: 12px;
    }
    .top-actions {
      gap: 4px;
    }
    .khett .top-actions select {
      width: 90px;
      font-size: 12px;
      padding-inline: 4px;
    }
    .small-avatar {
      display: none;
    }
    main {
      padding: 26px 16px 0;
    }
    .page-heading {
      flex-direction: column;
      gap: 20px;
      margin-bottom: 24px;
    }
    h1 {
      font-size: 29px;
      letter-spacing: -0.8px;
    }
    .heading-actions {
      width: 100%;
    }
    .heading-actions > button {
      flex: 1;
    }
    .stats {
      gap: 12px;
      margin-bottom: 28px;
    }
    .stats article {
      padding: 16px;
    }
    .stats article > div:first-child {
      font-size: 12px;
      align-items: flex-start;
    }
    .stat-icon {
      padding: 0;
      background: none;
    }
    .stat-icon :global(svg) {
      width: 18px;
      height: 18px;
    }
    .stats strong {
      font-size: 30px;
      margin-top: 14px;
    }
    .stats button {
      font-size: 12px;
      min-height: 44px;
    }
    .stats .mini-track {
      margin-top: 26px;
      margin-bottom: 18px;
    }
    .section-head {
      gap: 12px;
    }
    .domain-grid {
      gap: 12px;
    }
    .domain-card {
      padding: 18px;
    }
    .domain-card h3 {
      font-size: 15px;
      min-height: 44px;
    }
    .domain-meta {
      flex-direction: column;
      gap: 2px;
    }
    .domain-footer {
      font-size: 11px;
    }
    .lower-grid,
    .settings-grid {
      grid-template-columns: 1fr;
    }
    .report-grid {
      gap: 14px;
    }
    .report-card {
      padding: 20px;
    }
    .export-options {
      grid-template-columns: repeat(2, minmax(0, 1fr));
    }
    .export-options a {
      font-size: 12px;
      background: var(--soft);
    }
    .panel {
      padding: 20px;
    }
    .toolbar,
    .filters,
    .toolbar-actions {
      width: 100%;
    }
    .filters {
      display: grid;
      grid-template-columns: 1fr;
    }
    .search-field,
    .filters > select {
      max-width: none;
      min-width: 0;
      width: 100%;
    }
    .toolbar-actions .primary {
      flex: 1;
    }
    .khett input,
    .khett select,
    .khett textarea {
      font-size: 16px;
    }
    .member-form label {
      width: 100%;
    }
    .member-form .primary {
      width: 100%;
    }
    .finding-heading {
      flex-wrap: wrap;
    }
    .finding-heading h3 {
      font-size: 17px;
    }
    .finding-heading .eyebrow {
      font-size: 10px;
    }
    .card-actions {
      gap: 8px;
    }
    .card-actions > button {
      flex: 1;
    }
    /* Keep semantic table roles and headers while presenting records as phone cards. */
    .table-panel {
      padding: 0;
    }
    .table-wrap {
      overflow: visible;
    }
    table,
    tbody {
      display: block;
    }
    thead {
      position: absolute;
      width: 1px;
      height: 1px;
      clip-path: inset(50%);
      overflow: hidden;
    }
    tbody tr {
      display: block;
      padding: 16px 20px;
      border-bottom: 1px solid var(--line);
    }
    tbody tr:last-child {
      border-bottom: 0;
    }
    td {
      display: block;
      width: 100%;
      max-width: none;
      border: 0;
      padding: 7px 0;
      font-size: 13px;
    }
    td[data-label]:not(:first-child) {
      display: grid;
      grid-template-columns: minmax(90px, 34%) minmax(0, 1fr);
      gap: 4px 12px;
      align-items: start;
    }
    td[data-label]:not(:first-child)::before {
      content: attr(data-label);
      font-size: 12px;
      font-weight: 500;
      color: var(--muted);
    }
    td:first-child {
      padding-bottom: 10px;
    }
    td strong {
      font-size: 15px;
      font-weight: 600;
    }
    td .pill {
      justify-self: start;
    }
    td .error-text {
      grid-column: 2;
    }
    .row-actions {
      border-top: 1px solid var(--line);
      margin-top: 9px;
      padding-top: 9px;
      text-align: end;
    }
    .row-actions .text-button {
      background: var(--soft);
      border: 1px solid var(--line);
      padding: 8px 14px;
      border-radius: 8px;
    }
    .members-panel tbody tr {
      padding-inline: 0;
    }
    .modal-backdrop {
      padding: 12px;
    }
    .modal {
      padding: 22px;
      max-height: calc(100dvh - 24px);
      border-radius: 14px;
    }
    .form-columns {
      grid-template-columns: 1fr;
    }
    .modal-actions {
      position: sticky;
      bottom: -22px;
      background: var(--card);
      padding-bottom: 22px;
      margin-bottom: -22px;
    }
    .modal-actions > button {
      flex: 1;
    }
    footer {
      font-size: 10px;
    }
    footer span:nth-child(2) {
      display: none;
    }
  }
  @media (max-width: 479px) {
    .domain-grid,
    .report-grid {
      grid-template-columns: 1fr;
    }
    .domain-card {
      display: grid;
      grid-template-columns: 1fr auto;
      gap: 0 12px;
      padding: 20px;
    }
    .domain-top {
      grid-column: 1/-1;
      margin-bottom: 15px;
    }
    .domain-card h3 {
      grid-column: 1/-1;
      min-height: 0;
      font-size: 17px;
      margin-bottom: 10px;
    }
    .domain-meta {
      grid-column: 1/-1;
      flex-direction: row;
      gap: 12px;
      margin-bottom: 15px;
    }
    .domain-card .mini-track,
    .domain-footer {
      grid-column: 1/-1;
    }
    .report-card h3 {
      min-height: 0;
      font-size: 17px;
    }
    .report-top {
      margin-bottom: 18px;
    }
    .export-options {
      grid-template-columns: repeat(4, minmax(0, 1fr));
      gap: 4px;
    }
    .export-options a {
      font-size: 10px;
      gap: 4px;
    }
    .device-flow {
      padding: 14px;
    }
    .code-line code {
      font-size: 23px;
      letter-spacing: 2px;
    }
  }
  @media (max-width: 359px) {
    .topbar {
      padding-inline: 10px;
    }
    .khett .top-actions select {
      width: 77px;
    }
    .stats article {
      padding: 12px;
    }
    .stats article > div:first-child {
      font-size: 11px;
    }
    .stat-icon {
      display: none;
    }
    .stats strong small {
      font-size: 14px;
    }
    .eyebrow {
      font-size: 10px;
    }
    .demo {
      font-size: 10px;
    }
    .modal {
      padding: 18px;
    }
    .modal-actions {
      bottom: -18px;
      padding-bottom: 18px;
      margin-bottom: -18px;
    }
    .primary,
    .secondary {
      padding-inline: 12px;
    }
  }
  @media (prefers-reduced-motion: reduce) {
    .domain-card,
    .khett aside {
      transition: none;
    }
    .domain-card:hover {
      transform: none;
    }
    .spinner {
      animation: none;
    }
  }
</style>
