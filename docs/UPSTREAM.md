# Upstream provenance

CISO Assistant Community: https://github.com/intuitem/ciso-assistant-community
Release: v4.1.3 (stable, published 2026-10-17)
Commit: af1eee4f2a7fb2e3cc8b44532eda6cd1194ed550

The upstream checkout is an exact pinned Git submodule. KHETT overlays are stored
outside it and applied during the image build. Do not initialize production from main.
No code from upstream/enterprise is copied into KHETT images.

`backend/patch_upstream.py` qualifies the upstream IAM, serializer and object
permission lookups by content type. KHETT and upstream both define Evidence, so looking up
`view_evidence` by codename alone is ambiguous. The build-time patch preserves
permission records, role grants and folder scoping; a regression test checks both
namespaces and rejects foreign-organization controls, evidence writes and related evidence.
The overlay also requires an authorized folder for filtering-label creation and
removes the upstream exception permitting label creation in any folder. The
frontend overlay exposes that folder field. Native serializer creation logs only
the model name, not submitted document contents. Organization bootstrap preserves
an existing real workspace after it is renamed.

Upstream community license: AGPLv3; upstream/enterprise has a separate commercial
license. Retain upstream LICENSE.md and LICENSE-AGPL.txt. KHETT modifications are
provided under AGPL-3.0-only. Operators must offer the complete corresponding source
(including overlays and build scripts) to network users. The workspace includes a
source download link; generate the archive with scripts/package-source.sh.

Framework inspection: upstream's ISO/IEC 27001:2022 library is an outline and retains
a notice linking to purchase of the full ISO standard. NIST CSF 2.0 retains its
public-information/copyright-exception notice. KHETT does not bundle a purchased
ISO standard or imply that an outline substitutes for it.
