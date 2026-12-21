<script lang="ts">
  export let name = "overview";
  export let size = 20;
  const paths: Record<string, string> = {
    overview: "M3 3h7v7H3z M14 3h7v7h-7z M3 14h7v7H3z M14 14h7v7h-7z",
    controls: "M12 3 3 7v5c0 5 9 9 9 9s9-4 9-9V7z M8 12l3 3 5-6",
    evidence: "M14 2H5v20h14V7z M14 2v6h5 M8 12h8 M8 16h6",
    findings: "M5 21V3 M5 3h13l-3 5 3 5H5",
    actions:
      "M9 5h11 M9 12h11 M9 19h11 M3 5l1 1 2-2 M3 12l1 1 2-2 M3 19l1 1 2-2",
    reports: "M4 3h16v18H4z M8 16v-3 M12 16V8 M16 16v-5",
    audit: "M3 12a9 9 0 1 0 3-6 M3 3v6h6 M12 7v5l3 2",
    settings: "M4 7h16 M4 17h16 M8 4v6 M16 14v6",
    menu: "M4 6h16 M4 12h16 M4 18h16",
    close: "M6 6l12 12 M18 6 6 18",
    upload: "M12 16V3 M7 8l5-5 5 5 M4 15v6h16v-6",
    arrow: "M5 12h14 M13 6l6 6-6 6",
    search: "M21 21l-5-5 M18 10a8 8 0 1 1-16 0 8 8 0 0 1 16 0",
    sun: "M12 2v2 M12 20v2 M2 12h2 M20 12h2 M5 5l1 1 M18 18l1 1 M5 19l1-1 M18 6l1-1 M16 12a4 4 0 1 1-8 0 4 4 0 0 1 8 0",
    moon: "M21 13a9 9 0 1 1-10-10 7 7 0 0 0 10 10",
    plus: "M12 5v14 M5 12h14",
    download: "M12 3v12 M7 10l5 5 5-5 M4 16v5h16v-5",
    refresh: "M20 7a9 9 0 0 0-16 0 M20 3v5h-5 M4 17a9 9 0 0 0 16 0 M4 21v-5h5",
    spark: "m12 3 3 6 6 3-6 3-3 6-3-6-6-3 6-3z",
  };
</script>

<svg
  width={size}
  height={size}
  viewBox="0 0 24 24"
  fill="none"
  stroke="currentColor"
  stroke-width="1.7"
  stroke-linecap="round"
  stroke-linejoin="round"
  aria-hidden="true"
  focusable="false"><path d={paths[name] || paths.overview} /></svg
>
