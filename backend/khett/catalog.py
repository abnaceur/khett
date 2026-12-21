"""Original KHETT assessment prompts, not reproductions of licensed standards."""
DOMAINS = [
    ('it-governance', 'IT Governance', 'حوكمة تقنية المعلومات', 'Gouvernance informatique'),
    ('iam', 'Identity and Access Management', 'إدارة الهوية والوصول', 'Gestion des identités et des accès'),
    ('infrastructure', 'Infrastructure and Security', 'البنية التحتية والأمن', 'Infrastructure et sécurité'),
    ('continuity', 'Business Continuity', 'استمرارية الأعمال', 'Continuité des activités'),
    ('vendors', 'Vendor Management', 'إدارة الموردين', 'Gestion des fournisseurs'),
    ('assets', 'Asset Management', 'إدارة الأصول', 'Gestion des actifs'),
    ('changes', 'Change Management', 'إدارة التغيير', 'Gestion des changements'),
    ('data-protection', 'Data Protection', 'حماية البيانات', 'Protection des données'),
]
REPORTS = [
    ('it-governance', 'IT Governance Gap Assessment'),
    ('iam', 'Identity and Access Control Findings'),
    ('infrastructure', 'Infrastructure Control Assessment'),
    ('continuity', 'Business Continuity Readiness Assessment'),
    ('vendors', 'Vendor Risk Register'),
    ('assets', 'Asset Management Control Findings'),
    ('changes', 'Change Management Assessment'),
    ('data-protection', 'Data Protection Governance Assessment'),
    ('consolidated', 'Consolidated Governance Audit Report'),
    ('executive', 'Executive Audit Summary'),
    ('remediation', 'Corrective Action and Remediation Plan'),
    ('evidence', 'Audit Evidence and Compliance Status Report'),
]
# Mapping identifiers are references only; these original prompts are not a certification checklist.
CONTROLS = {
 'it-governance': [('GOV-01','Approved governance charter','governance charter accountability board approval','NIST CSF 2.0 GV.OV'),('GOV-02','Policy review and ownership','policy owner review approval annual','ISO 27001:2022 A.5.1'),('GOV-03','Risk oversight and reporting','risk committee register oversight reporting','NIST CSF 2.0 GV.RM')],
 'iam': [('IAM-01','Joiner, mover and leaver lifecycle','joiner mover leaver access termination revocation','ISO 27001:2022 A.5.18'),('IAM-02','Privileged access review','privileged access review administrator quarterly','NIST CSF 2.0 PR.AA'),('IAM-03','Strong authentication','multi-factor authentication password identity','ISO 27001:2022 A.8.5')],
 'infrastructure': [('INF-01','Vulnerability remediation','vulnerability scan patch remediation deadline','NIST CSF 2.0 ID.RA'),('INF-02','Security monitoring','logging monitoring alert incident response','ISO 27001:2022 A.8.16'),('INF-03','Network protection','network firewall segmentation configuration','ISO 27001:2022 A.8.20')],
 'continuity': [('BCM-01','Business impact analysis','business impact analysis recovery objectives critical','ISO 27001:2022 A.5.30'),('BCM-02','Recovery exercises','disaster recovery test exercise restore results','NIST CSF 2.0 RC.RP'),('BCM-03','Backup assurance','backup restore retention encrypted offsite','ISO 27001:2022 A.8.13')],
 'vendors': [('VEN-01','Supplier due diligence','supplier vendor due diligence risk assessment','ISO 27001:2022 A.5.19'),('VEN-02','Contractual security requirements','contract supplier security requirements agreement','ISO 27001:2022 A.5.20'),('VEN-03','Ongoing supplier review','vendor performance monitoring review exit','NIST CSF 2.0 GV.SC')],
 'assets': [('AST-01','Accountable asset inventory','asset inventory owner classification register','ISO 27001:2022 A.5.9'),('AST-02','Acceptable use','acceptable use asset policy responsibility','ISO 27001:2022 A.5.10'),('AST-03','Secure asset disposal','disposal sanitization media destruction certificate','ISO 27001:2022 A.7.14')],
 'changes': [('CHG-01','Change authorization','change request approval authorization testing','ISO 27001:2022 A.8.32'),('CHG-02','Rollback and validation','rollback deployment validation testing plan','NIST CSF 2.0 PR.PS'),('CHG-03','Emergency change review','emergency change retrospective review approval','ISO 27001:2022 A.8.32')],
 'data-protection': [('DAT-01','Data classification and handling','data classification personal information handling','ISO 27001:2022 A.5.12'),('DAT-02','Retention and deletion','retention deletion personal data schedule','ISO 27001:2022 A.8.10'),('DAT-03','Privacy risk assessment','privacy impact assessment processing lawful purpose','ISO 27001:2022 A.5.34')],
}
