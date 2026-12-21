<script lang="ts">
  import { run } from "svelte/legacy";
  import { onMount } from "svelte";

  import SuperForm from "$lib/components/Forms/Form.svelte";
  import TextField from "$lib/components/Forms/TextField.svelte";
  import { loginSchema } from "$lib/utils/schemas";

  import { page } from "$app/state";
  import { redirectToProvider } from "$lib/allauth.js";
  import { getSecureRedirect } from "$lib/utils/helpers";
  import { zod4 as zod } from "sveltekit-superforms/adapters";
  import MfaAuthenticateModal from "./mfa/components/MFAAuthenticateModal.svelte";
  import { m } from "$paraglide/messages";
  import {
    getModalStore,
    type ModalComponent,
    type ModalSettings,
    type ModalStore,
  } from "$lib/components/Modals/stores";

  interface Props {
    data: any;
    form: any;
  }

  let { data, form }: Props = $props();

  const modalStore: ModalStore = getModalStore();

  function modalMFAAuthenticate(): void {
    const mfaTypes: string[] = form?.mfaFlow?.types ?? ["totp"];
    const modalComponent: ModalComponent = {
      ref: MfaAuthenticateModal,
      props: {
        _form: data.mfaAuthenticateForm,
        formAction: "?/mfaAuthenticate",
        mfaTypes,
      },
    };
    const modal: ModalSettings = {
      type: "component",
      component: modalComponent,
      // Data
      title: m.mfaAuthenticateTitle(),
      body: m.enterCodeGeneratedByApp(),
    };
    modalStore.trigger(modal);
  }

  run(() => {
    form && form.mfaFlow ? modalMFAAuthenticate() : null;
  });

  function getSSOCallbackURL(callbackURL: string): string {
    const url = new URL(callbackURL);
    const next = getSecureRedirect(page.url.searchParams.get("next")) || "/";

    url.pathname = "/sso/authenticate";
    url.search = "";
    url.searchParams.set("next", next);
    return url.toString();
  }

  function triggerSSO(): void {
    redirectToProvider(
      data.SSOInfo.sp_entity_id,
      getSSOCallbackURL(data.SSOInfo.callback_url),
      "login",
    );
  }

  // `/login?sso` (optionally with `&next=`) skips the form and goes straight to
  // the identity provider. Excluded users (keep_local_login) can still reach the
  // form via plain `/login`.
  const autoSSO = $derived(
    data.SSOInfo?.is_enabled && page.url.searchParams.has("sso"),
  );

  onMount(() => {
    if (autoSSO) triggerSSO();
  });
</script>

<div class="khett-login-card">
  <div data-testid="login" class="flex flex-col w-full items-center space-y-4">
    {#if autoSSO}
      <div class="login-symbol">
        <i class="fa-solid fa-circle-notch fa-spin"></i>
      </div>
      <p class="text-center text-surface-600-400 text-sm">{m.loginSSO()}…</p>
    {:else}
      <div class="login-symbol">
        <i class="fa-solid fa-right-to-bracket"></i>
      </div>
      <h3 class="login-title">
        {m.logIntoYourAccount()}
      </h3>
      <p class="text-center text-surface-600-400 text-sm">
        {m.youNeedToLogIn()}
      </p>
      <div class="w-full">
        <!-- SuperForm with dataType 'form' -->
        <SuperForm
          class="flex flex-col space-y-3"
          data={data?.form}
          dataType="form"
          validators={zod(loginSchema)}
          action="?/login&next={page.url.searchParams.get('next') || '/'}"
        >
          {#snippet children({ form })}
            <TextField type="email" {form} field="username" label={m.email()} />
            <TextField
              type="password"
              {form}
              field="password"
              label={m.password()}
            />
            <div class="flex flex-row justify-end">
              <a
                href="/password-reset"
                class="flex items-center space-x-2 text-primary-800-200 hover:text-primary-600-400"
                data-testid="forgot-password-btn"
              >
                <p class="">{m.forgtPassword()}?</p>
              </a>
            </div>
            <p class="">
              <button
                class="btn preset-filled-primary-500 font-semibold w-full"
                data-testid="login-btn"
                type="submit">{m.login()}</button
              >
            </p>
          {/snippet}
        </SuperForm>
      </div>
      {#if data.SSOInfo.is_enabled}
        <div class="flex items-center justify-center w-full space-x-2">
          <hr class="w-64 items-center bg-surface-200-800 border-0" />
          <span class="flex items-center text-surface-600-400 text-sm"
            >{m.or()}</span
          >
          <hr class="w-64 items-center bg-surface-200-800 border-0" />
        </div>
        <button
          class="btn preset-filled-primary-500 font-semibold w-full"
          onclick={triggerSSO}>{m.loginSSO()}</button
        >
      {/if}
    {/if}
  </div>
</div>

<style>
  .khett-login-card {
    background: #fff;
    border: 1px solid #dfe5d8;
    border-radius: 18px;
    padding: 36px;
    box-shadow: 0 16px 60px #24372d08;
    color: #253c2d;
  }
  .login-symbol {
    display: flex;
    align-items: center;
    justify-content: center;
    width: 52px;
    height: 52px;
    border-radius: 14px;
    background: #edf1e6;
    color: #88603e;
    font-size: 21px;
  }
  .login-title {
    font-size: 25px;
    line-height: 1.3;
    font-weight: 600;
    letter-spacing: -0.5px;
    text-align: center;
    color: inherit;
  }
  .khett-login-card :global([data-testid="login-btn"]) {
    background: #315a42;
    color: #fff;
    border: 1px solid #315a42;
    border-radius: 8px;
  }
  .khett-login-card :global([data-testid="forgot-password-btn"]) {
    min-height: 44px;
    font-size: 13px;
    align-items: center;
  }
  :global(.dark) .khett-login-card {
    background: #203027;
    border-color: #3b5140;
    color: #edf1e6;
  }
  :global(.dark) .login-symbol {
    background: #304736;
    color: #e6b78b;
  }
  @media (max-width: 767px) {
    .khett-login-card {
      padding: 26px 22px;
      border-radius: 14px;
    }
    .login-title {
      font-size: 23px;
    }
  }
  @media (max-width: 359px) {
    .khett-login-card {
      padding: 22px 16px;
    }
  }
</style>
