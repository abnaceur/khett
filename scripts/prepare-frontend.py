#!/usr/bin/env python3
"""Apply the tracked KHETT overlay to a fresh community frontend copy."""
from pathlib import Path
import shutil
import sys
root=Path(__file__).resolve().parent.parent
out=Path(sys.argv[1]) if len(sys.argv)>1 else root/'.build/frontend'
if out.exists(): shutil.rmtree(out)
shutil.copytree(root/'upstream/frontend',out,ignore=shutil.ignore_patterns('node_modules','.svelte-kit','build','.env','.env.*'))
for folder in ['src','messages']:
    for p in (out/folder).rglob('*'):
        if p.is_file() and p.suffix in ['.svelte','.ts','.js','.json','.html']:
            text=p.read_text()
            text=text.replace('/favicon.ico', '/khett.svg')
            text=text.replace('CISO Assistant','KHETT').replace('Ciso Assistant','KHETT').replace('Ciso-assistant icon','KHETT logo')
            p.write_text(text)
for p in (root/'frontend/overlay').rglob('*'):
    if p.is_file():
        target=out/p.relative_to(root/'frontend/overlay'); target.parent.mkdir(parents=True,exist_ok=True); shutil.copy2(p,target)
# Keep all upstream routes available while making KHETT the authenticated landing.
p=out/'src/routes/(app)/+page.server.ts'
p.write_text("import { redirect } from '@sveltejs/kit';\nexport const load = () => redirect(302, '/workspace');\n")
p=out/'src/routes/(authentication)/login/+page.server.ts'; p.write_text(p.read_text().replace("'/analytics'","'/workspace'"))
p=out/'src/lib/components/SideBar/SideBarHeader.svelte'; p.write_text(p.read_text().replace('/analytics','/workspace'))
shutil.copy2(root/'branding/khett.svg',out/'src/lib/assets/ciso.svg')
shutil.copy2(root/'branding/khett.svg',out/'static/khett.svg')
# Preserve upstream styles; replace the primary accent with KHETT copper.
p=out/'ciso-theme.css'; text=p.read_text()
import re
palette={50:'#faf2eb',100:'#f1e0d1',200:'#e5c3a7',300:'#d5a37f',400:'#c08358',500:'#a9643d',600:'#8f4e2d',700:'#753e27',800:'#603525',900:'#4e2d22',950:'#29150f'}
for level,color in palette.items(): text=re.sub(r'(--color-primary-'+str(level)+r':)[^;]+;',r'\g<1> '+color+';',text)
p.write_text(text)

# Labels must be placed in an authorized organization folder like other records.
p=out/'src/lib/utils/schemas.ts'
text=p.read_text()
old="export const FilteringLabelSchema = z.object({\n\tlabel: z.string()\n});"
new="export const FilteringLabelSchema = z.object({\n\tlabel: z.string(),\n\tfolder: z.string()\n});"
assert text.count(old)==1, 'Review upstream label schema before updating the overlay.'
p.write_text(text.replace(old,new))
p=out/'src/app.html'; p.write_text(p.read_text().replace('%sveltekit.assets%/favicon.ico','%sveltekit.assets%/khett.svg'))
print('Prepared KHETT frontend overlay at',out)

# Keep the upstream table toolbar in view while wide records scroll independently.
p=out/'src/lib/components/ModelTable/ModelTable.svelte'
text=p.read_text()
marker='<table class="table caption-bottom {classesTable}" class:table-interactive={interactive}>'
assert text.count(marker)==1 and text.count('</table>')==1, 'Review upstream table structure before updating the overlay.'
text=text.replace('<script lang="ts">', '<script lang="ts">\n\timport { copy as khettCopy } from \'$lib/khett/i18n\';',1)
text=text.replace(marker, '<div class="khett-data-scroll" tabindex="0" role="region" aria-label={(khettCopy[getLocale()] || khettCopy.en).recordsTable}>'+marker)
text=text.replace('</table>', '</table></div>')
p.write_text(text)
