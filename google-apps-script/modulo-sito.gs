/**
 * La Charmerie – richieste dal sito -> foglio "LA CHARMERIE | LEADS", scheda CONTATTI.
 *
 * Installazione (una volta sola, dall'account Google proprietario del foglio):
 *  1. script.google.com -> Nuovo progetto (oppure dal foglio: Estensioni -> Apps Script).
 *  2. Incolla tutto questo file al posto del contenuto e salva.
 *  3. Esegui una volta la funzione "prova" (menu in alto) e autorizza l'accesso:
 *     aggiunge una riga di TEST nel foglio, che poi puoi cancellare.
 *  4. Esegui il deploy: Deploy -> Nuovo deployment -> tipo "App web"
 *     Esegui come: Me    |    Chi ha accesso: Chiunque
 *  5. Copia l'URL che finisce con /exec e mettilo in src/data/site.json -> "sheet_endpoint".
 */

var SPREADSHEET_ID = '1VWosBs_zV3cttmbOWUfzLSG2ZzdGR4JTqgriqN-BYUU';
var SHEET_NAME = 'CONTATTI';
var REFERRAL = 'SITO';
var NOTIFY = 'lacharmeriegallarate@gmail.com';

function doPost(e) {
  var data = {};
  try {
    data = JSON.parse(e.postData.contents);
  } catch (err) {
    data = e.parameter || {};
  }
  // antispam: il campo nascosto deve restare vuoto
  if (data._honey) return json_({ success: true });
  var nome = clean_(data.Nome), tel = clean_(data.Telefono);
  if (!nome || !tel) return json_({ success: false, error: 'dati mancanti' });

  saveLead_(data);
  try { notify_(data); } catch (err) { console.error(err); }
  return json_({ success: true });
}

function doGet() {
  return json_({ ok: true });
}

function saveLead_(data) {
  var lock = LockService.getScriptLock();
  lock.waitLock(20000);
  try {
    var sh = SpreadsheetApp.openById(SPREADSHEET_ID).getSheetByName(SHEET_NAME);
    var row = firstFreeRow_(sh);
    var note = [clean_(data.Messaggio), data.Pagina ? 'Pagina: ' + clean_(data.Pagina) : '']
      .filter(String).join(' – ');
    var values = [
      clean_(data.Nome),                 // A NOME
      clean_(data.Cognome),              // B COGNOME
      clean_(data.email),                // C EMAIL
      "'" + clean_(data.Telefono).replace(/\s+/g, ''), // D NUMERO (testo, mantiene lo 0 iniziale)
      clean_(data.Citta),                // E CITTÀ
      clean_(data.Orario),               // F ORARIO PREFERITO
      Utilities.formatDate(new Date(), 'Europe/Rome', 'yyyy-MM-dd HH:mm:ss'), // G DATA
      clean_(data.Tipologia),            // H TRATTAMENTO
      '',                                // I NECESSITÀ
      false, false, false, false, false, false, // J-O spunte
      '',                                // P MOTIVO NON INTERESSA
      false, false,                      // Q PRENOTATO, R NO-SHOW
      '',                                // S CONVERSIONE
      note,                              // T NOTE AGGIUNTIVE
      REFERRAL                           // U REFERRAL
    ];
    // stesse caselle di controllo / formati della riga sopra
    if (row > 2) {
      var prev = sh.getRange(row - 1, 1, 1, values.length);
      var target = sh.getRange(row, 1, 1, values.length);
      prev.copyTo(target, SpreadsheetApp.CopyPasteType.PASTE_FORMAT, false);
      prev.copyTo(target, SpreadsheetApp.CopyPasteType.PASTE_DATA_VALIDATION, false);
    }
    sh.getRange(row, 1, 1, values.length).setValues([values]);
  } finally {
    lock.releaseLock();
  }
}

// prima riga dopo l'ultima con nome, email, telefono o data compilati
function firstFreeRow_(sh) {
  var last = sh.getLastRow();
  var vals = sh.getRange(1, 1, last, 7).getValues();
  for (var i = vals.length - 1; i >= 0; i--) {
    var r = vals[i];
    if (String(r[0]).trim() || String(r[2]).trim() || String(r[3]).trim() || String(r[6]).trim()) return i + 2;
  }
  return 2;
}

function notify_(data) {
  var body = [
    'Nuova richiesta dal sito lacharmerie.com',
    '',
    'Nome: ' + clean_(data.Nome) + ' ' + clean_(data.Cognome),
    'Telefono: ' + clean_(data.Telefono),
    'Email: ' + clean_(data.email),
    'Città: ' + clean_(data.Citta),
    'Orario preferito: ' + (clean_(data.Orario) || 'indifferente'),
    'Interesse: ' + clean_(data.Tipologia),
    'Messaggio: ' + clean_(data.Messaggio),
    'Pagina: ' + clean_(data.Pagina),
    '',
    'La richiesta è già nel foglio LEADS (referral SITO).'
  ].join('\n');
  var opts = {};
  if (data.email) opts.replyTo = clean_(data.email);
  MailApp.sendEmail(NOTIFY, 'Nuova richiesta dal sito – ' + clean_(data.Nome) + ' ' + clean_(data.Cognome), body, opts);
}

function clean_(v) {
  v = String(v == null ? '' : v).trim().slice(0, 2000);
  // evita che un testo venga interpretato come formula dal foglio
  return /^[=+\-@]/.test(v) && !/^- Tra/.test(v) ? "'" + v : v;
}

function json_(obj) {
  return ContentService.createTextOutput(JSON.stringify(obj)).setMimeType(ContentService.MimeType.JSON);
}

// Prova manuale dall'editor: aggiunge una riga di TEST
function prova() {
  saveLead_({ Nome: 'TEST', Cognome: 'SITO', email: 'test@example.com', Telefono: '0000000000',
              Citta: 'Gallarate', Orario: '- Tra le 9 e le 12', Tipologia: 'Trattamenti viso',
              Messaggio: 'riga di prova, si può cancellare', Pagina: '/contact/' });
}
