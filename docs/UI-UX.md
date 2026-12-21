# Responsive KHETT interface

The KHETT workspace uses a shared forest-green, copper and warm-neutral palette,
consistent line icons, readable type, visible keyboard focus and light/dark themes.
The sign-in screen uses the same identity while retaining upstream authentication,
password-reset, SSO and MFA flows.

## Layout behavior

- At 1024 CSS pixels and above, the workspace keeps its navigation beside the
  content. The navigation scrolls independently on short laptop screens.
- Below 1024 pixels, navigation opens as a drawer. Background content is inert,
  focus stays inside the drawer, Escape/outside click dismiss it, and focus returns
  to the trigger. The linked upstream GRC pages use the same mobile behavior.
- Dashboard and report grids adapt to available width. Below 480 pixels, domain
  and report cards use a single column, preserving readable titles and metadata.
- Below 768 pixels, workspace records use labeled card layouts. Semantic table
  roles and column headers remain available to assistive technology. Upstream
  GRC tables can scroll within their content area.
- Main actions and icon controls have at least 44-pixel hit areas. Mobile form
  fields use 16-pixel text. Dialogs use dynamic viewport height, scroll internally,
  retain reachable actions, and expose submission errors inside the dialog.
- English, Arabic and French labels share the responsive layout. The workspace
  uses logical spacing and mirrors its navigation for Arabic. Long titles,
  identifiers and filenames wrap without widening the page.
- Theme preference persists across the workspace, GRC pages and sign-in screen;
  the initial theme follows the device preference.
  Reduced-motion preference disables decorative movement.

## Regression checks

Run against the local Compose deployment:

```sh
npm ci --prefix tests
(cd tests && npx playwright install --with-deps chromium firefox webkit)
node tests/responsive-browser.mjs
KHETT_BROWSER=firefox node tests/responsive-browser.mjs
KHETT_BROWSER=webkit node tests/responsive-browser.mjs
node tests/security-browser.mjs
```

The responsive suite creates a disposable administrator restricted to the demo
organization. Credentials are generated randomly and stored only in a private
runtime fixture. The fixture, test uploads and corrective actions are removed in
`finally`; audit records retain their history. It does not use the real
administrator password or change a Codex connection.

Chromium checks all eight workspace views at 320, 360, 390, 480, 768, 844, 1024,
1280, 1440 and 1920 pixel widths, including short landscape orientation. Firefox
and WebKit use phone, tablet and desktop sizes. Additional checks cover Arabic and
French, long unbroken values, login, mobile source and report downloads, search,
empty results, submission retry, action creation/editing, theme persistence,
keyboard focus, and the framework/risk/compliance/control/profile routes.

Axe scans target WCAG 2 A/AA and 2.1 AA rules on login, representative workspace
views, Arabic reports and a modal. JSON results and screenshots are private local
artifacts under `.runtime/ui/`. Automated scans and emulated viewports do not
replace testing on physical devices or a manual screen-reader accessibility audit.
See `ACCEPTANCE.md` for the verified deployment results and remaining limits.

The proxy advertises HTTP/1.1 and HTTP/2 because the Compose configuration publishes
TCP ports. Advertising HTTP/3 without publishing its UDP port caused Firefox to
stall on the local HTTPS deployment. Re-enable HTTP/3 only with working UDP routing.
