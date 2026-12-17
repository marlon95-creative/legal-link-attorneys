/* ---------- Domain constants ---------- */
export const MATTER_TYPES = [
  ['Litigation', 'LIT'], ['Mortgage / Conveyancing', 'MTG'], ['Corporate & Commercial', 'COM'], ['Land & Property', 'LND'],
  ['Family & Succession', 'FAM'], ['Employment & Labour', 'EMP'], ['Notarial Services', 'NOT'],
];
export const TYPE_CODE = Object.fromEntries(MATTER_TYPES);
export const MORTGAGE_TYPE = 'Mortgage / Conveyancing';
export const MATTER_STATUSES = ['Conflict Check', 'Consultation', 'Engagement', 'Active', 'Hearing', 'Judgment', 'Appeal', 'Closed'];
export const LEAD_STAGES = ['Enquiry', 'Conflict Check', 'Qualification', 'Consultation', 'Proposal', 'Engagement', 'Matter Creation'];
export const DOC_FLOW = ['Draft', 'In Review', 'Approved', 'Signed', 'Filed'];
export const PRIORITIES = ['Low', 'Normal', 'High', 'Urgent'];
export const PRACTICE_AREAS = [
  ['Banking & Securities (Mortgages, Debentures, Charges)', 'Drafting and perfection of security documents for banks and financial institutions: mortgages, debentures, charges, deeds of hypothecation, guarantees and all types of variations.'],
  ['Commercial & Corporate Law', 'Company formation and compliance, shareholder and commercial agreements, business law and contracts, and general commercial advice.'],
  ['Litigation & Dispute Resolution', 'Representation before courts and tribunals, recovery of debts, settlement negotiations and appeals.'],
  ['Land Law & Conveyancing', 'Land transactions, title due diligence, transfers, registration and land disputes.'],
  ['Landlord & Tenant', 'Lease agreements, rent and possession disputes and advice for landlords and tenants.'],
  ['Insolvency, Receiverships & Bankruptcies', 'Appointments as receiver and manager, recovery from defaulting borrowers, and insolvency and bankruptcy matters.'],
  ['Arbitration & Mediation', 'Arbitration and mediation as alternatives to court proceedings.'],
  ['Labour & Employment Law', 'Employment contracts, workplace disputes and advice for employers and employees.'],
  ['Tax Law', 'Tax advice and tax-related legal matters.'],
  ['Insurance Law', 'Advice and representation on insurance claims and for insurers, including demand notes and settlement with third-party claimants.'],
  ['International Investments', 'Legal support for investors and investment structures in Tanzania.'],
  ['Environmental Law', 'Advice on compliance with environmental laws and regulations.'],
  ['Family, Children & Women\'s Rights, Wills & Estates', 'Family matters, children and women\'s rights, preparation and custody of wills, probate and administration of estates.'],
  ['Maritime & Transportation Law', 'Maritime law and legal issues in transportation.'],
  ['Education Sector Law', 'Laws relating to the education system in Tanzania and advice for schools.'],
  ['Notary Public & Commissioner for Oaths', 'Notarisation, certification of documents, affidavits and statutory declarations.'],
];
export const MORTGAGE_FOLDERS = [
  { key: 'Form 99', req: true }, { key: 'Form 29', req: true }, { key: 'Form 30', req: true }, { key: 'Form 54', req: true }, { key: 'Form 40', req: true },
  { key: 'Debenture', req: true }, { key: 'Specific Debenture', req: true }, { key: 'Variations', req: false },
  { key: 'Title Documents & Searches', req: true }, { key: 'Consents & Approvals', req: true }, { key: 'Valuation & Due Diligence', req: true },
  { key: 'Execution & Registration', req: true }, { key: 'Correspondence', req: false }, { key: 'Fees, Receipts & Disbursements', req: false },
  { key: 'Other Supporting Documents', req: false },
];
export const MORTGAGE_FIELDS = {
  Parties: [['borrower', 'Borrower / Mortgagor'], ['lender', 'Lender / Mortgagee'], ['idNumber', 'National ID or company registration number'], ['tin', 'TIN (where applicable)'], ['contacts', 'Addresses / contact details'], ['signatories', 'Authorised representatives / signatories']],
  Property: [['propAddress', 'Address / location'], ['plot', 'Plot number'], ['block', 'Block number'], ['titleNo', 'Title number'], ['registry', 'Land registry'], ['tenure', 'Tenure'], ['owner', 'Registered owner'], ['propDesc', 'Description and size'], ['valuation', 'Valuation amount'], ['valuationDate', 'Valuation date']],
  'Loan and security': [['facility', 'Facility amount'], ['currency', 'Currency'], ['interest', 'Interest rate and terms'], ['term', 'Loan term and repayment schedule'], ['purpose', 'Purpose'], ['securityType', 'Security type and scope'], ['encumbrances', 'Existing encumbrances / prior charges'], ['guarantors', 'Guarantors / additional security']],
  'Legal and registration': [['consents', 'Consents / approvals'], ['titleSearch', 'Title search and due diligence status'], ['drafting', 'Drafting / execution status'], ['witnessing', 'Witnessing / attestation'], ['stampDuty', 'Stamp duty / registration fee status'], ['lodgement', 'Lodgement date'], ['regRef', 'Registration reference and registered instrument'], ['conditions', 'Missing documents / conditions']],
  Administration: [['stage', 'Current stage'], ['expected', 'Expected completion'], ['instructions', 'Client instructions / notes'], ['feesStatus', 'Fees / disbursements / payment status'], ['nextAction', 'Next action'], ['nextDeadline', 'Next deadline']],
};
/* Two roles only: the Super Admin and staff. Staff all have the same access, and neither their role nor any permission list is ever sent to
   their browser. The only role information the app receives is the `admin` flag on the signed-in user. */
export const STAFF_ROLE_LABELS = { superadmin: 'Super Admin', staff: 'Staff' };
export const LAWYER_KINDS = ['Advocate', 'Lawyer', 'Associate', 'Notary'];
export const DOC_FOLDERS = ['Letters', 'Opinions', 'Pleadings', 'Evidence', 'Contracts', 'Instructions', 'Correspondence', 'Court orders', 'Corporate', 'Other'];
