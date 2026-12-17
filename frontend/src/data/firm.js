/* Public facts about the firm, taken from the company profile documents (certificate of incorporation papers,
   business licence and advocates' practising certificates). Contact numbers are NOT in those documents, so they are
   read from the deployment settings (.env) and shown only when set. Nothing here is a secret. */
const env = import.meta.env || {};
const digits = (s) => String(s || '').replace(/[^\d]/g, '');
const phone = String(env.VITE_FIRM_PHONE || '').trim();
const whatsapp = digits(env.VITE_FIRM_WHATSAPP || '');

export const FIRM = {
  name: 'Legal Link Attorneys Limited',
  shortName: 'Legal Link Attorneys',
  tagline: 'Notaries Public & Commissioner for Oaths',
  email: String(env.VITE_FIRM_EMAIL || 'legallinkattorneys@gmail.com').trim(),
  phone, phoneHref: phone ? 'tel:' + phone.replace(/[^\d+]/g, '') : '',
  whatsapp, whatsappHref: whatsapp ? `https://wa.me/${whatsapp}` : '',
  address: ['Ufukoni Road, Sea View Street', 'Plot 2346/4, Appt No. 001, Block 03', 'Kivukoni Ward, Dar es Salaam, Tanzania'],
  postal: 'P.O. Box 14277, Dar es Salaam',
  incorporated: '10 September 2024',
  incorporatedUnder: 'the Companies Act, Cap. 212 of 2002 (Tanzania), as a company limited by shares',
  continuesBusiness: 'Legal Link Attorneys',
  licence: 'Licensed by the Dar es Salaam City Council to carry on the business of lawyers.',
  advocates: [
    { name: 'Peter Joseph Swai', roll: '686', role: 'Advocate of the High Court of Tanzania; founding director' },
    { name: 'Karoli Valerian Tarimo', roll: '1126', role: 'Advocate of the High Court of Tanzania; founding director' },
    { name: 'Happyness Caroli Tarimo', roll: '10245', role: 'Advocate of the High Court of Tanzania' },
    { name: 'Victoria Gregory', roll: '1746', role: 'Advocate of the High Court of Tanzania' },
  ],
  practisingUntil: '31 December 2026',
  /* Services listed in the company's memorandum of association (its objects), beyond the practice areas. */
  objects: [
    'Transactional advice, notarial services and dispute resolution', 'Negotiation, restructurings, mergers and acquisitions', 'Insolvency practice and tax advisory',
    'Telecommunications, investment, oil and gas, mining and agriculture', 'Legal due diligence and general legal advice',
    'Company secretarial services: meetings, minutes and resolutions, annual returns, and notices to the Registrar of Companies',
    'Advisory services and intermediation in the sale of real estate and other assets', 'Acting as legal representative of local and foreign companies, organisations and individuals in Tanzania',
  ],
};
