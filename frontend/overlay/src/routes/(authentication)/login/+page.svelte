<script lang="ts">
  import { onMount } from "svelte";
  import { initThemeFromUser } from "$lib/utils/theme";
  import type { ActionData, PageData } from "./$types";
  import FormCard from "./FormCard.svelte";
  import Icon from "$lib/khett/Icon.svelte";
  import { copy } from "$lib/khett/i18n";
  import { getLocale } from "$paraglide/runtime";
  import { m } from "$paraglide/messages";
  interface Props {
    data: PageData;
    form: ActionData;
  }
  let { data, form }: Props = $props();
  const text = $derived(copy[getLocale()] || copy.en);
  onMount(() => initThemeFromUser(undefined));

</script>

<svelte:head><title>KHETT · {m.login()}</title></svelte:head>
<main class="login-shell" dir={getLocale() === "ar" ? "rtl" : "ltr"}>
  <section class="story" aria-label="KHETT">
    <a class="login-brand" href="/login"
      ><img src="/khett.svg" alt="KHETT" /><span>{text.tagline}</span></a
    >
    <div class="story-content">
      <p class="login-eyebrow">{text.loginEyebrow}</p>
      <h1>{text.loginTitle}</h1>
      <p class="intro">{text.loginBody}</p>
      <div class="journey" aria-hidden="true">
        <span><Icon name="evidence" size={26} /></span><i></i><span
          ><Icon name="controls" size={26} /></span
        ><i></i><span><Icon name="reports" size={26} /></span>
      </div>
      <ul>
        <li>{text.loginFeature1}</li>
        <li>{text.loginFeature2}</li>
        <li>{text.loginFeature3}</li>
      </ul>
    </div>
    <p class="story-foot">{text.loginFoot}</p>
  </section>
  <section class="sign-in" aria-label={m.login()}>
    <div class="form-container"><FormCard {data} {form} /></div>
    <p class="sign-in-foot">KHETT <span>·</span> {text.tagline}</p>
  </section>
</main>

<style>
  .login-shell {
    display: grid;
    grid-template-columns: minmax(0, 1.05fr) minmax(0, 1fr);
    min-height: 100dvh;
    font-family: Inter, "Segoe UI", Tahoma, Arial, sans-serif;
    background: #f6f7f2;
    color: #253c2d;
    overflow-wrap: anywhere;
  }
  .login-shell :global(*) {
    box-sizing: border-box;
  }
  .story {
    background: #20372b;
    color: #edf1e6;
    display: flex;
    flex-direction: column;
    justify-content: space-between;
    padding: clamp(32px, 5vw, 80px);
    position: relative;
    overflow: hidden;
  }
  .story::after {
    content: "";
    position: absolute;
    width: 580px;
    height: 580px;
    border: 1px solid #9cba9b20;
    border-radius: 50%;
    inset-inline-end: -320px;
    bottom: -350px;
    box-shadow:
      0 0 0 60px #9cba9b08,
      0 0 0 120px #9cba9b05;
    pointer-events: none;
  }
  .login-brand {
    width: fit-content;
    color: #c1cebe;
    text-decoration: none;
    display: block;
    font-size: 12px;
    position: relative;
    z-index: 1;
  }
  .login-brand img {
    width: 180px;
    height: 68px;
    object-fit: contain;
    margin-inline-start: -9px;
  }
  .login-brand span {
    display: block;
    margin-top: -3px;
  }
  .story-content {
    max-width: 590px;
    padding: 72px 0;
  }
  .login-eyebrow {
    font-size: 11px;
    letter-spacing: 2px;
    color: #d4b38e;
    font-weight: 600;
    margin: 0 0 24px;
  }
  h1 {
    font-size: clamp(34px, 4vw, 62px);
    font-weight: 500;
    letter-spacing: -1.8px;
    line-height: 1.12;
    margin: 0 0 28px;
    text-wrap: balance;
  }
  .intro {
    font-size: 16px;
    line-height: 1.8;
    color: #c2d0bf;
    max-width: 450px;
    margin: 0;
  }
  .journey {
    display: flex;
    align-items: center;
    gap: 12px;
    max-width: 350px;
    margin: 42px 0 20px;
  }
  .journey span {
    width: 58px;
    height: 58px;
    border: 1px solid #829a744f;
    border-radius: 14px;
    display: flex;
    align-items: center;
    justify-content: center;
    color: #dfbb95;
    background: #2c4634;
  }
  .journey i {
    flex: 1;
    height: 1px;
    background: #60785c;
  }
  ul {
    list-style: none;
    padding: 0;
    margin: 0;
    display: flex;
    flex-wrap: wrap;
    gap: 12px 22px;
    font-size: 11px;
    color: #c2d0bf;
  }
  li::before {
    content: "✓";
    margin-inline-end: 6px;
    color: #ddbd96;
  }
  .story-foot {
    font-size: 12px;
    color: #bacab6;
    position: relative;
    z-index: 1;
    margin: 0;
  }
  .sign-in {
    display: flex;
    flex-direction: column;
    align-items: center;
    justify-content: center;
    padding: 48px clamp(24px, 4vw, 64px);
    min-width: 0;
  }
  .form-container {
    width: 100%;
    max-width: 450px;
  }
  .sign-in-foot {
    font-size: 12px;
    color: #63715e;
    text-align: center;
    margin: 32px 0 0;
    line-height: 1.8;
  }
  .sign-in-foot span {
    margin: 0 8px;
  }
  .login-shell :global(input) {
    font-size: 16px !important;
    min-height: 48px;
    border-radius: 8px;
  }
  .login-shell :global(button) {
    min-height: 46px;
  }
  .login-shell :global(a:focus-visible),
  .login-shell :global(button:focus-visible),
  .login-shell :global(input:focus-visible) {
    outline: 3px solid #b97c4f;
    outline-offset: 3px;
  }
  :global(.dark) .login-shell {
    background: #17231b;
    color: #edf1e6;
  }
  :global(.dark) .sign-in-foot {
    color: #b6c8af;
  }
  @media (max-width: 1023px) {
    .story {
      padding: 36px;
    }
    .story-content {
      padding: 48px 0;
    }
    .journey {
      gap: 8px;
    }
    .sign-in {
      padding: 40px 24px;
    }
    h1 {
      font-size: 40px;
    }
    ul {
      flex-direction: column;
      gap: 10px;
    }
  }
  @media (max-width: 767px) {
    .login-shell {
      grid-template-columns: 1fr;
    }
    .story {
      padding: 24px;
    }
    .login-brand img {
      width: 145px;
      height: 52px;
    }
    .login-brand span {
      font-size: 11px;
    }
    .story-content {
      padding: 28px 0 0;
    }
    .login-eyebrow {
      font-size: 10px;
      margin-bottom: 12px;
    }
    h1 {
      font-size: 34px;
      max-width: 480px;
      letter-spacing: -0.8px;
      margin-bottom: 14px;
    }
    .intro {
      font-size: 14px;
      max-width: 520px;
    }
    .journey,
    ul,
    .story-foot {
      display: none;
    }
    .sign-in {
      padding: 30px 20px 24px;
    }
    .sign-in-foot {
      margin-top: 24px;
    }
  }
  @media (max-height: 600px) and (min-width: 768px) {
    .story-content {
      padding: 32px 0;
    }
    .journey,
    ul {
      display: none;
    }
    .sign-in {
      padding-block: 24px;
    }
  }
</style>
