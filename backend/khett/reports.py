"""Snapshot reports; every finding keeps evidence citations and human-review state."""
import csv
import io
from html import escape
from django.utils import timezone
from .models import Control, Evidence, Finding, Action
from .catalog import REPORTS, DOMAINS

REPORT_I18N = {
'ar': ['تقييم فجوات حوكمة تقنية المعلومات','نتائج ضوابط الهوية والوصول','تقييم ضوابط البنية التحتية','تقييم جاهزية استمرارية الأعمال','سجل مخاطر الموردين','نتائج ضوابط إدارة الأصول','تقييم إدارة التغيير','تقييم حوكمة حماية البيانات','تقرير تدقيق الحوكمة الموحد','الملخص التنفيذي للتدقيق','خطة الإجراءات التصحيحية والمعالجة','تقرير أدلة التدقيق وحالة الامتثال'],
'fr': ['Évaluation des écarts de gouvernance informatique','Constats des contrôles des identités et des accès','Évaluation des contrôles d’infrastructure','Évaluation de la continuité des activités','Registre des risques fournisseurs','Constats des contrôles de gestion des actifs','Évaluation de la gestion des changements','Évaluation de la gouvernance de protection des données','Rapport consolidé d’audit de gouvernance','Synthèse exécutive d’audit','Plan d’actions correctives et de remédiation','Rapport des preuves d’audit et de conformité']}
LABELS={
'en': ['Record','Domain / reference','Title','Status','Owner / due date','Detail / source','Advisory assessment. Evidence coverage is not proof of compliance. Draft findings require human review.','Controls','Evidence','Findings','Actions'],
'ar': ['السجل','المجال / المرجع','العنوان','الحالة','المسؤول / الموعد','التفاصيل / المصدر','تقييم استرشادي. وجود الأدلة لا يثبت الامتثال. تتطلب النتائج الأولية مراجعة بشرية.','الضوابط','الأدلة','النتائج','الإجراءات'],
'fr': ['Enregistrement','Domaine / référence','Titre','Statut','Responsable / échéance','Détail / source','Évaluation indicative. La présence de preuves ne garantit pas la conformité. Les constats provisoires nécessitent une revue humaine.','Contrôles','Preuves','Constats','Actions']}

def safe_cell(value):
    value=str(value)
    return "'"+value if value.lstrip().startswith(('=','+','-','@','\t','\r')) else value

def report_data(org,key,lang):
    lang=lang if lang in LABELS else 'en'
    label=LABELS[lang]
    idx=[k for k,_ in REPORTS].index(key)
    title=REPORT_I18N.get(lang,[v for _,v in REPORTS])[idx]
    controls=Control.objects.filter(organization=org)
    evidence=Evidence.objects.filter(organization=org)
    findings=Finding.objects.filter(organization=org).select_related('control')
    actions=Action.objects.filter(organization=org).select_related('finding__control')
    if key in {d[0] for d in DOMAINS}:
        controls=controls.filter(domain=key); evidence=evidence.filter(domain=key)
        findings=findings.filter(control__domain=key); actions=actions.filter(finding__control__domain=key)
    rows=[]
    if key=='executive':
        for domain_id,en,ar,fr in DOMAINS:
            scoped=controls.filter(domain=domain_id)
            pending=findings.filter(control__domain=domain_id,status='draft').count()
            accepted=findings.filter(control__domain=domain_id,status='accepted').count()
            name={'en':en,'ar':ar,'fr':fr}[lang]
            rows.append([label[7],domain_id,name,f'{scoped.filter(status="implemented").count()}/{scoped.count()}', '',f'{label[8]}: {evidence.filter(domain=domain_id).count()} · {label[9]}: {pending} draft / {accepted} accepted'])
        for f in findings.filter(status='accepted',severity__in=['critical','high']).order_by('created_at')[:10]:
            rows.append([label[9],f.control.code,f.title,f.severity,'',f.recommendation])
    if key not in ['remediation','evidence','executive']:
        for c in controls.order_by('domain','code'):
            rows.append([label[7],c.code,c.title,c.status,c.owner,c.framework])
        for f in findings.order_by('control__domain','created_at'):
            citations='\n'.join(f"{c.get('evidence_id')} / page {c.get('page')}: {c.get('quote')}" for c in f.citations)
            rows.append([label[9],f.control.code,f.title,f.status+' / '+f.severity,'',f.description+'\n'+f.recommendation+'\n'+citations+'\nReview: '+f.review_note])
    if key in ['evidence','consolidated'] or key in {d[0] for d in DOMAINS}:
        for e in evidence.order_by('created_at'):
            rows.append([label[8],e.domain,e.title,e.status,'',f'{e.id}\nSHA-256: {e.sha256}\n{e.filename}'])
    if key in ['vendors','assets','continuity','consolidated']:
        # Match the organization's upstream folder exactly. A cross-tenant related
        # object must never be pulled into an export through an unscoped relation.
        if key in ['vendors','consolidated']:
            from tprm.models import Entity, EntityAssessment
            for vendor in Entity.objects.filter(folder=org.folder).select_related('tier').order_by('name'):
                assessment=EntityAssessment.objects.filter(entity=vendor,folder=org.folder).order_by('-created_at').first()
                detail=vendor.description or ''
                if assessment:
                    detail+=f'\nAssessment: {assessment.name}\nMaturity: {assessment.maturity}; dependency: {assessment.dependency}; penetration: {assessment.penetration}\n{assessment.description or ""}'
                rows.append([{'en':'Vendor','ar':'المورد','fr':'Fournisseur'}[lang],vendor.ref_id or str(vendor.id),vendor.name,assessment.conclusion or assessment.status if assessment else 'not_assessed',str(vendor.tier or ''),detail])
        if key in ['assets','continuity','consolidated']:
            from core.models import Asset
            import json
            for asset in Asset.objects.filter(folder=org.folder).order_by('name'):
                detail=asset.description or ''
                if key=='continuity':
                    detail+='\nRecovery objectives: '+json.dumps(asset.disaster_recovery_objectives,ensure_ascii=False)+'\nRecovery capabilities: '+json.dumps(asset.recovery_capabilities,ensure_ascii=False)
                rows.append([{'en':'Asset','ar':'الأصل','fr':'Actif'}[lang],asset.ref_id or str(asset.id),asset.name,asset.get_type_display(),'',detail])
    if key not in ['evidence']:
        selected_actions=actions.exclude(status='done') if key=='executive' else actions
        selected_actions=selected_actions.order_by('due_date')
        if key=='executive': selected_actions=selected_actions[:10]
        for a in selected_actions:
            rows.append([label[10],a.finding.control.code if a.finding else '',a.title,a.status,f'{a.owner} / {a.due_date}',a.notes])
    summary=f'{controls.filter(status="implemented").count()}/{controls.count()} {label[7]} · {evidence.count()} {label[8]} · {findings.count()} {label[9]} · {actions.exclude(status="done").count()} {label[10]}'
    return title,label,rows,summary

def render_report(org,key,fmt,lang='en'):
    title,labels,rows,summary=report_data(org,key,lang)
    now=timezone.now().isoformat(timespec='seconds')
    subtitle=f'{org.name} · {now}'+(' · DEMONSTRATION DATA' if org.is_demo else '')
    if fmt=='csv':
        stream=io.StringIO(); writer=csv.writer(stream)
        writer.writerow(['KHETT',title]); writer.writerow([safe_cell(subtitle)]); writer.writerow([labels[6]]); writer.writerow([summary]); writer.writerow(labels[:6])
        writer.writerows([[safe_cell(c) for c in row] for row in rows])
        return stream.getvalue().encode('utf-8-sig'),'text/csv; charset=utf-8'
    stream=io.BytesIO()
    if fmt=='xlsx':
        from openpyxl import Workbook
        from openpyxl.styles import Font, PatternFill, Alignment
        book=Workbook(); sheet=book.active; sheet.title='KHETT'
        sheet.sheet_view.rightToLeft=lang=='ar'
        for row in [[title],[subtitle],[labels[6]],[summary],labels[:6],*rows]:
            sheet.append([safe_cell(c) for c in row])
        for c in sheet[5]: c.font=Font(bold=True,color='FFFFFF'); c.fill=PatternFill('solid',fgColor='9B5F3D')
        for col,width in zip('ABCDEF',[20,25,50,25,35,100]): sheet.column_dimensions[col].width=width
        for row in sheet.iter_rows():
            for c in row: c.alignment=Alignment(wrap_text=True,vertical='top')
        sheet.freeze_panes='A6'; book.save(stream)
        return stream.getvalue(),'application/vnd.openxmlformats-officedocument.spreadsheetml.sheet'
    if fmt=='docx':
        from docx import Document
        from docx.oxml import OxmlElement
        doc=Document(); doc.add_heading('KHETT',0); doc.add_heading(title,1)
        doc.add_paragraph(subtitle); doc.add_paragraph(labels[6]); doc.add_paragraph(summary)
        for row in rows:
            doc.add_heading(row[2],2)
            for label,value in zip(labels[:6],row): doc.add_paragraph(f'{label}: {value}')
        if lang=='ar':
            for p in doc.paragraphs:
                bidi=OxmlElement('w:bidi'); p._p.get_or_add_pPr().append(bidi)
        doc.save(stream)
        return stream.getvalue(),'application/vnd.openxmlformats-officedocument.wordprocessingml.document'
    from weasyprint import HTML
    content=''.join('<section><h2>'+escape(row[2])+'</h2>'+''.join(f'<p><b>{escape(k)}:</b> {escape(str(v)).replace(chr(10),"<br>")}</p>' for k,v in zip(labels[:6],row))+'</section>' for row in rows)
    html=f'''<!doctype html><html lang="{lang if lang in LABELS else 'en'}" dir="{'rtl' if lang=='ar' else 'ltr'}"><meta charset="utf-8"><style>@page {{size:A4; margin:20mm; @bottom-center {{content:"KHETT · " counter(page);}}}} body {{font:11px 'DejaVu Sans',sans-serif; color:#252b2d}} h1 {{color:#9b5f3d}} h2 {{font-size:15px}} section {{border-top:1px solid #ddd; padding:10px 0; overflow-wrap:anywhere}} p {{line-height:1.6}} </style><h1>KHETT</h1><h2>{escape(title)}</h2><p>{escape(subtitle)}</p><p>{escape(labels[6])}</p><p>{escape(summary)}</p>{content}</html>'''
    return HTML(string=html,url_fetcher=lambda url,*args,**kwargs: (_ for _ in ()).throw(ValueError('External resources disabled'))).write_pdf(),'application/pdf'
