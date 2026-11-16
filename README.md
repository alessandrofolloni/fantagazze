# FantaGazze · Gazze Bulls

App di scommesse a punti per le Gazze Bulls, Prima Divisione maschile di Reggio Emilia.
Ogni compagno si registra, scommette punti gratuiti su giocatori e risultati delle nostre partite e scala la classifica interna.
Si usa per una sola squadra e un solo campionato, impostati in `backend/.env` con `TEAM_NAME` e `LEAGUE_NAME`.

## Regole decise

- **Solo punti gratuiti**: niente soldi veri, così non serve nessuna concessione ADM.
- Tutti partono con **1.000 punti**. Dopo ogni partita chiusa chi ha partecipato riceve **100 punti di bonus**, così chi va a secco può rientrare. Ha partecipato chi ha fatto una giocata, una multipla o anche solo il pronostico, che è gratis. Chi non gioca non prende il bonus: altrimenti, visto che in media le scommesse perdono un po' (quota = 0,95 / probabilità), chi non gioca mai potrebbe finire primo.
- Ogni scommessa ha la sua **quota**: se indovini ricevi puntata × quota, se sbagli perdi la puntata. Puntata minima 10, una giocata per opzione.
- La **classifica** conta il saldo più i punti ancora in gioco.
- Le puntate si chiudono all'orario di inizio della partita. Da lì in poi tutti vedono chi ha giocato cosa.
- C'è **un solo admin centrale**, che crea le partite, inserisce il referto e chiude la giornata.

## Come vengono create le scommesse

Per ogni giocatore l'admin indica solo **ruolo** (palleggiatore, opposto, schiacciatore, centrale o libero) e se è **titolare presunto**. Tutto il resto l'app lo impara dalle partite. Nella rosa va anche l'**allenatore**, per le scommesse su cambi, timeout e cartellini.

Anche ogni avversario ha una **forza** da 1 a 5.

Quando crei una partita, o tocchi **🔄 Nuove scommesse**, le scommesse le prepara il **calcolo statistico** ([backend/app/generator.py](backend/app/generator.py)). È gratis e non serve nessun servizio esterno.

- **Simulazione:** simula la partita 3.000 volte partendo da forza delle squadre, campo, chi gioca davvero e statistiche vere per set di ogni giocatore. Le statistiche vere pesano sempre di più man mano che si giocano partite.
- **Varietà:** a ogni generazione escono 30 scommesse diverse, almeno una per ogni giocatore e per l'allenatore. Cambiano soglie e combinazioni, e vengono penalizzate quelle uscite nelle ultime 2 giornate.
- **Impara dagli esiti:** per ogni tipo di scommessa confronta le probabilità date con quante sono uscite davvero nelle giornate chiuse. Se gli ace escono più del previsto, la loro quota scende; se le vittorie escono meno, la quota sale. Con pochi dati la correzione resta piccola e cresce con le giornate.
- **Cosa scarta:** le scommesse sotto il 5% o sopra il 90%.
- **Quota:** è sempre `0,95 / probabilità`, tra 1,05 e 20.

**AI (facoltativa, a pagamento).** Se in `backend/.env` metti una chiave `ANTHROPIC_API_KEY`, scommesse e quote le decide Claude Haiku 5.5 ([backend/app/ai_bets.py](backend/app/ai_bets.py)) ragionando su dati ed esiti, con una riga di spiegazione 🤖 per ogni scommessa, e compaiono le proposte dei compagni. Il calcolo statistico resta come riserva. Senza chiave l'app funziona tutta, gratis.

In bozza puoi rigenerare le scommesse, correggere testo e quota, eliminarle o aggiungerne di tue. Quelle scritte a mano le risolvi tu a fine partita.

## Giornata tipo (admin)

1. **Admin → Partite → Nuova partita**: scegli l'avversario e l'orario. Le scommesse vengono generate in automatico.
2. Controlla le scommesse e tocca **Pubblica**.
3. Durante la partita chi è abilitato fa lo **scout** dal menu laterale (vedi sotto). In alternativa, a fine partita inserisci il **referto** a mano: set vinti e persi e, per ogni giocatore, se è entrato, punti, ace, muri, battute sbagliate e cartellino giallo.
4. Controlla gli esiti calcolati, correggi quelli sbagliati e tocca **Chiudi giornata e paga**. Le vincite e il bonus vengono accreditati.

## Scout live

Dal pannello **Utenti** l'admin abilita allo scout uno o più compagni con **Abilita scout**. Loro trovano **Scout partite** nel menu laterale (☰); l'admin lo vede sempre. La schermata funziona su telefono e su tablet: in orizzontale o su schermo largo, il tabellino e le ultime azioni stanno sulla destra.

- **Inizio set:** tocchi i 6 in campo e il libero. Viene proposta la formazione del set prima, oppure al primo set i titolari indicati dall'admin.
- **Ogni azione:** premi **+1 Noi** o **+1 Loro**, poi scegli come e chi.
  - Per un nostro punto: attacco, ace o muro, toccando il giocatore. Oppure errore loro.
  - Per un loro punto: punto loro, oppure un nostro errore (battuta, attacco, **murata presa** o altro) e chi l'ha fatto.
  - "Non so" tiene giusto il punteggio anche quando non hai visto chi.
- **Cambi:** tengono aggiornato chi è in campo. Per ogni set vedi quanti ne restano, fino a 6.
- **Timeout:** l'app chiede chi l'ha chiamato: il nostro allenatore, un nostro giocatore (il capitano) o gli avversari. Ogni squadra ne ha 2 per set. Le scommesse sul coach contano solo quelli chiamati dall'allenatore.
- **Cartellini:** prima scegli il tipo, poi a chi va, anche all'allenatore.
  - Giallo: avvertimento.
  - Rosso: penalità, e il punto agli avversari viene segnato da solo.
  - Espulsione: giallo e rosso insieme.
  - Squalifica: giallo e rosso separati.

  Dopo un'espulsione o una squalifica segna il cambio.
- **Fine set:** i set si chiudono da soli a 25, o a 15 al quinto, con 2 punti di scarto. Poi viene chiesta la formazione del set dopo. Al terzo set vinto da una delle due squadre la partita è finita: prima di segnare quel punto l'app chiede conferma, mostrando il risultato finale.
- **PDF dallo scout:** in alto a destra c'è **📄 PDF** appena è stata segnata un'azione. A partita finita c'è anche nel riquadro di fine partita.
- **Annulla:** toglie l'ultima azione, qualunque sia.
- **Azioni senza punto:** **Attacco in gioco** e **Battuta in gioco** segnano un attacco o una battuta che non ha chiuso lo scambio. Il punteggio non cambia, ma così si conoscono i tentativi e il riepilogo calcola l'efficienza. Senza queste azioni l'efficienza resta vuota.
- **Battuta automatica:** con le posizioni (P1-P6) l'app sa chi batte. Se battiamo noi e lo scambio non finisce con un ace o una battuta sbagliata, la battuta in campo di chi è in P1 si conta da sola. Ace e battuta sbagliata senza giocatore vanno a chi batte. Un avviso rapido in basso dice cosa è stato fatto in automatico.
- **Campetto (dentro lo scout):** si accende in Admin → Funzioni. Dopo attacchi e battute si trascina col dito la freccia, da dove parte la palla a dove arriva, anche fuori dalle linee. Nel riepilogo le direzioni si filtrano per fondamentale, giocatore ed esito; il PDF le ha divise tra attacchi e battute.
- **Inizio scambio, un tocco:** con le posizioni l'app sa chi batte. Se battiamo noi compare la barra **Battuta di …** (Ace, Errore e, con la qualità accesa, ++ torna, +, −); se battono loro la riga **Ricezione** con ++, +, − ed Err (ace loro). Le azioni impossibili spariscono: niente "Ace" nostro o "Battuta sbagliata" quando battono loro.
- **Cosa mostra lo scout** si sceglie in Admin → Funzioni, sotto Scout: Azioni in campo, Qualità di attacchi e battute (+, −, murato ma coperto; ++ torna, +, −), Ricezione, Difesa (con «Difesa mancata» tra i punti loro), Formazione avversari per posizione (P1-P6: l'app segue la loro rotazione e dice chi batte), Campetto. Quello che è spento non compare.
- **Ricezione, difesa e qualità** finiscono nel riepilogo e nel PDF (Tot e % positiva) e si possono scrivere anche nel referto a mano.
- **Più scout:** tutti gli scout vedono la stessa partita, aggiornata ogni 5 secondi. Uno può iniziare e un altro continuare dal suo telefono, ripartendo da dove era arrivato il primo. Se due segnano insieme, l'app lo segnala: non segnate lo stesso punto in due.
- **Partita di prova:** in Partite e referti, **🧪 Partita di prova per lo scout** crea una partita finta già iniziata contro «Avversario di prova». Non ha scommesse, i compagni non la vedono, non si chiude e non entra nelle statistiche. Quando hai finito la elimini dalla sua pagina.
- **In diretta:** i compagni vedono punteggio set per set e tabellino nella pagina della partita.
- **Fine partita:** l'admin trova tutto già nel referto, con punti dei set e statistiche, controlla e chiude la giornata. Finché nessuna squadra è arrivata a 3 set la giornata non si può chiudere.

## Statistiche per fondamentale

Scout, referto a mano, riepilogo e PDF usano le stesse colonne, raggruppate per fondamentale. Si segnano solo le singole azioni: totali, punti e percentuali li calcola l'app.

| Gruppo | Si segna | Si calcola |
|---|---|---|
| Attacco | punto, in campo, errore, murato (murata presa) | **Tot** = somma; **% pt** = punto ÷ Tot; **Eff.** = (punto − errore − murato) ÷ Tot |
| Battuta | ace, in campo, errore | **Tot** = somma |
| Muro | punto | |
| Altro | errori (invasioni, doppie…) | |
| | | **Punti** = attacchi punto + ace + muri |

- **Nello scout:** punto con **+1 Noi**, errore e murata presa con **+1 Loro**, attacco o battuta rimasti in campo con **🏐 Attacco in campo** e **🎯 Battuta in campo**, che non cambiano il punteggio.
- **Nel referto a mano:** spunta **Giocato** e scrivi le azioni. Le colonne grigie (Punti e Tot) si aggiornano mentre scrivi.
- **In rosso:** gli errori, l'efficienza sotto il 28% per tutti e la % punto in attacco sotto il 50% per l'opposto, il 46% per gli schiacciatori e il 60% per i centrali. Le soglie stanno in `backend/app/report.py`.
- **Esempio:** opposto con 18 punti, 13 in campo, 3 errori e 3 murate: Tot 37, % pt 48,6%, Eff. 32,4%.
- Se nessuno segna gli attacchi o le battute "in campo", l'efficienza risulta più alta del vero: il riepilogo lo scrive sotto la tabella.

## Multiple, pronostici, badge e notifiche

- **Multiple:** tocchi una scommessa e scegli "🧩 Aggiungi alla multipla". In basso compare la barra della multipla, da 2 a 10 scommesse; dalla quinta diventa una **🚀 super multipla**. Le quote si moltiplicano, fino a un massimo di 500, e vinci solo se escono tutte. I limiti si cambiano in `backend/.env` con `MULTIPLE_MAX_LEGS`, `SUPER_MULTIPLE_LEGS` e `MULTIPLE_MAX_ODDS`.
  - Una scommessa annullata conta come quota 1; se sono tutte annullate la puntata torna indietro.
  - Non si possono mettere insieme due scommesse sul risultato della stessa partita, né due dello stesso tipo sullo stesso giocatore.
  - Se l'admin rigenera o toglie le scommesse, le multiple coinvolte vengono rimborsate.
- **Pronostico del risultato esatto:** nella pagina della partita scegli 3-0, 3-1, … 0-3. È gratis e si può cambiare fino all'inizio. Chi indovina prende 150 punti (`PREDICTION_PRIZE` in `.env`). A scommesse chiuse si vedono i pronostici di tutti.
- **La tua giornata:** nelle partite chiuse c'è il riepilogo personale, con punti guadagnati, giocate vinte, posizione e di quante posizioni sei salito o sceso. Ci sono anche il re della giornata, il colpo più fortunato, chi ha indovinato il risultato e il miglior marcatore. In home c'è un richiamo all'ultima giornata.
- **Classifica:** il grafico dell'andamento dopo ogni giornata (tocca un nome per evidenziarlo), gli obiettivi più rari sbloccati accanto ai nomi e i record della lega.
- **Obiettivi (☰ → 🏅 Obiettivi):** 20 traguardi da sbloccare, divisi per difficoltà:
  - 🥉 **Facili:** prima giocata, prima vittoria, 25 giocate, una puntata da 500;
  - 🥈 **Medi:** 5 vinte di fila, una vincita a quota 8 o più, una multipla vinta, un risultato esatto, 1.000 punti guadagnati in una giornata, re della giornata, 5 giornate di fila giocate;
  - 🥇 **Difficili:** 100 giocate, 3.000 punti in classifica, primo dopo una giornata, rimonta di 3 posizioni, 3 risultati esatti, multipla da 4 vinta;
  - 💎 **Leggendari:** 10 vinte di fila, una vincita a quota 20 o più, re della giornata 3 volte.

  Ogni obiettivo ha la barra di avanzamento e dice quanti l'hanno già sbloccato. Quando se ne sblocca uno compare un popup con medaglia e coriandoli, nel colore della sua difficoltà.
- **Squadra:** la scheda "Classifiche" ha miglior marcatore, punti a set, re degli ace, muri, meno errori a set e battute sbagliate. "⚖️ Confronta" mette due giocatori fianco a fianco ed evidenzia il migliore in ogni voce.
- **Notifiche sul telefono:** si attivano dal Profilo, o dall'invito in home. Arrivano tre avvisi:
  - all'apertura di una giornata;
  - quando mancano meno di 3 ore alla chiusura, solo a chi non ha ancora giocato;
  - a giornata chiusa, con il risultato personale e la posizione.

  Sono gratis, con le chiavi create da sole da `avvia.sh` e da `installa.sh`. Su iPhone funzionano solo con l'app aggiunta alla schermata Home (iOS 16.4 o successivo). Il piano gratuito di PythonAnywhere può contattare i server delle notifiche di Google, Apple e Mozilla.
- **Per l'admin:**
  - nella pagina di una partita aperta o chiusa c'è "📣 Condividi nel gruppo", con il messaggio pronto (apertura, oppure risultato con re, colpo grosso e classifica) da mandare su WhatsApp o copiare;
  - in Utenti c'è "💾 Copia di sicurezza", che scarica tutto il database.

## Classifiche della squadra

In Squadra → Classifiche ogni statistica (punti, attacchi punto, ace, muri, attacchi e battute in campo, errori in attacco, murate prese, errori in battuta, altri errori, errori in tutto) ha la classifica del **totale** e quella **a set**; per gli errori vince chi ne fa meno. «A set» conta chi ha giocato almeno 3 set; % punto ed efficienza in attacco contano chi ha almeno 20 attacchi. I set giocati arrivano dallo scout o dalla colonna **Set** del referto a mano.

## Bustine in regalo e profili

- In Admin → Utenti si elimina **qualsiasi account** (due tocchi), anche chi ha già giocato: spariscono giocate, multiple, movimenti, pronostici, figurine, bustine e scambi. Le giornate già chiuse non cambiano.
- **Bustine:** di base 3 figurine di giocatori diversi; in Admin → Funzioni dell'app → «Contenuto delle bustine» l'admin sceglie le carte (1–6), le probabilità di ogni rarità per ogni carta e la probabilità della maglia diamante (di base circa 1 su 150). Sulla bustina il pulsante «ℹ️ Probabilità» mostra i numeri veri, comprese carte speciali e maglie diamante.
- **Figurine extra:** in Admin → Giocatori → «Figurine extra» l'admin crea versioni speciali fisse (non a tempo), come le maglie diamante: nome, scritta, immagine (lo sfondo verde o a tinta unita si toglie da solo), probabilità per bustina (0–20%) e, volendo, un giocatore di cui sono la versione speciale (bonus delle carte speciali). Escono in più nelle bustine normali (al massimo due per bustina), stanno nell'album in «Figurine extra» e nel pulsante «ℹ️ Probabilità».
- **Bonus figurine:** bronzo +5%, argento +10%, oro +15%, platino +25% sulle scommesse sul giocatore. Le carte speciali (Team of the Week, edizioni) aggiungono +5% alla figurina normale più rara. Se trovi una figurina dopo aver giocato, le quote delle giocate e delle multiple ancora aperte si aggiornano e arriva una notifica.
- **Multiple:** una scommessa già giocata da sola non può stare in una multipla e viceversa.
- **Figurine cercate:** con «♥ Cerco» nell'album si segna una figurina che manca; i compagni la vedono negli scambi.
- **Scout:** con il campetto acceso, un interruttore «Frecce» sullo schermo dello scout le spegne e riaccende.
- In Admin → Utenti ogni persona ha il menu **Giocatore collegato**: l'admin sceglie la sua scheda della rosa (un giocatore può essere collegato a una sola persona, «Nessuno» scollega). Chi è collegato trova nel **Profilo** la sezione **Le mie statistiche**: totali, medie, ultime partite e la scheda completa. A chi non è collegato non compare niente.
- In Admin → Utenti, **🎁 Regala bustine**: a tutti oppure a una persona (pulsante sulla sua riga), da 1 a 20 a testa, con il motivo. Chi le riceve ha una notifica.
- In Classifica, toccando un nome si apre il **profilo** del compagno: punti, obiettivi sbloccati e il suo album di figurine (solo da guardare), con il collegamento agli scambi.

## Giocatori assenti

In Admin → Giocatori, **🩹 Segna assente** (o la spunta "Assente per un periodo" nel modulo) serve per chi non gioca per un po', per esempio per un infortunio: niente scommesse su di lui e non compare nello scout, ma resta in rosa, in Squadra con l'etichetta "assente" e nelle figurine. Con **✅ È rientrato** torna tutto come prima.

## Figurine

Ogni giocatore e l'allenatore hanno una figurina in 4 rarità, sempre più difficili da trovare: **bronzo**, **argento**, **oro** e **platino**. Le cornici sono di metallo diverso; oro e platino hanno anche bagliori e scintille.

- **Bustine in attesa:** al massimo 4 da aprire. Oltre, la bustina del giorno e quelle speciali delle espansioni non arrivano finché non se ne apre una, e i giorni saltati non si recuperano. Quelle delle giocate vinte, in regalo dall'admin e di benvenuto arrivano sempre (il limite è `MAX_PENDING_PACKS` in `backend/app/stickers.py`).
- **Bustine:** alla prima apertura una bustina di benvenuto in regalo (una sola per persona); poi una al giorno, che compare alla mezzanotte italiana, più una per ogni giocata vinta (singola o multipla) quando si chiude la giornata. Ogni bustina ha 2 figurine di 2 giocatori diversi: la prima con bronzo 60%, argento 30%, oro 9,5%, platino 0,5%; la seconda con bronzo 55%, argento 25%, oro 15%, platino 5%. Le probabilità stanno in `backend/app/stickers.py` (`SLOT_ODDS`). Nella pagina **Bustine** si aprono a tutto schermo; se non ce ne sono, c'è il conto alla rovescia per la prossima.
- **Album:** nella pagina **Album figurine** si vede cosa si è trovato, per giocatore o per rarità, con i doppioni.
- **Scambi tra compagni:** nella pagina **🤝 Scambi** (dall'album o dal menu) si offre un proprio doppione per un doppione di un compagno della **stessa rarità**; chi riceve la proposta (con notifica) accetta o rifiuta, chi propone può ritirarla. Lo scambio avviene solo se entrambi hanno ancora il doppione, quindi nessuno perde una figurina dall'album. Al massimo 5 proposte in attesa a testa.
- **Scambio con l'app:** con 10 doppioni della stessa rarità si sblocca una figurina nuova di quella rarità, a caso tra quelle che mancano (di ogni giocatore resta sempre almeno una copia).
- **Obiettivi:** 8 obiettivi in più sulla collezione, dalla prima bustina all'album completo.
- **Avatar** (Admin → Giocatori):
  - **📷 Foto:** una foto dal telefono, ritagliata col dito; diventa un ritratto leggermente cartonizzato.
  - **📦 Carica tutti gli avatar insieme:** si scelgono tutte le immagini in un colpo; ogni file si abbina al giocatore dal nome, cioè il numero di maglia (`14.png`) o il nome come in rosa (`Rossi.png`). Lo sfondo verde (green screen) o a tinta unita viene tolto da solo.
  - **🎨 Avatar pronto:** un'immagine già fatta, usata così com'è. Il modo migliore è un avatar "da videogioco" fatto con un'AI per immagini (Gemini, ChatGPT…) partendo dalla foto del giocatore e da una foto della maglia; **Copia testo** copia il testo da dare all'AI con il numero già inserito. Prima di caricare la foto di un compagno su un servizio esterno, chiedigli il permesso.
  - **Scontorno sul Mac:** `strumenti/figurine.py` toglie lo sfondo da una cartella di foto (con la funzione "solleva soggetto" di macOS, gratis), le ritocca e salva i PNG trasparenti da caricare come avatar pronto:
    `backend/.venv/bin/python strumenti/figurine.py cartella-foto cartella-avatar`
  - Senza foto la figurina resta grigia.
- Le figurine si spengono in Admin → Funzioni.

### Carte Icon

Una rarità in più, le **leggende**: in Admin → Giocatori, riquadro **👑 Carte Icon**, si scrive il **nome** (non deve essere un giocatore attuale) e si carica l'**avatar**. La carta si crea da sola:

- **grafica Icon:** fondo crema e oro con motivo a losanghe, cornice perlata con gemme dorate e un riflesso che scorre, marchio **ICON** in alto a sinistra e fascia chiara con il nome e «★ LEGGENDA ★»;
- **avatar in bianco e nero** (con un velo caldo appena percettibile): lo sfondo verde o a tinta unita si toglie da solo e la maglia che c'è nell'avatar resta quella, senza sovrapporne altre. Una foto con lo sfondo pieno riempie la carta, sempre in bianco e nero;
- **probabilità** scelta dall'admin (di base 0,3% a bustina, al massimo 20%): escono **in più** delle figurine normali, al massimo una Icon per bustina, con il walkout e una sezione «Icon» nell'album.

### Bonus sulle scommesse

Chi ha la figurina di un giocatore vede le scommesse su di lui con la **quota maggiorata**: bronzo +5%, argento +10%, oro +15%, platino +25%. Conta solo la figurina migliore. Le carte delle edizioni speciali e del Team of the Week valgono come un oro (+15%). La quota maggiorata compare già nella pagina della partita e nella schedina, e resta fissata al momento della giocata. Le percentuali stanno in `backend/app/stickers.py` (`BOOST_PCT`).

### Team of the Week

A giornata chiusa l'app propone i **2 migliori della partita** dal referto. Il voto conta i punti fatti, toglie gli errori (attacco 1, battuta, murate prese e altri ½) e aggiunge le ricezioni e difese buone (++ ½, + ¼); il rosso toglie 3. All'admin arriva una notifica: in Admin → **Espansioni**, sezione Team of the Week, vede i due con il perché, può cambiarli scegliendo dalla classifica della partita e poi preme **Pubblica**. Prima della conferma non si trova niente.

- Da pubblicato la carta (cornice **nera lucente**, avatar normale del giocatore) si trova **nelle bustine normali**, in più alle 2 figurine: **10%** a bustina, si cambia per ogni Team of the Week.
- Si chiude da solo **all'inizio della partita dopo**. Con «Trovabile» l'admin lo può forzare sempre aperto o chiuso, e rimetterlo in automatico.
- Chi entra nel Team of the Week più volte ha il numero sulla carta (★2, ★3…); la prima volta niente numero.
- Se si corregge il referto prima della conferma, la proposta si ricalcola. Si può proporre anche a mano da una partita chiusa.

### Espansioni a tempo limitato

In Admin → **Espansioni** si creano edizioni speciali come quelle dei videogiochi. Per ognuna si sceglie:

- **nome**, **tema** (Natale, Carnevale, Pasqua, Team of the Season, Halloween, Estate, Playoff, Speciale) e **date** (fine compresa);
- **bustine speciali al giorno** (da 0 a 10) e **carte per bustina** (da 1 a 10; le carte di una bustina sono diverse);
- **% nelle bustine normali**: la possibilità che in una bustina normale esca in più una carta dell'edizione (0 = mai);
- le **carte**: i giocatori, ognuno con un titolo facoltativo («Babbo Rossi») e un'**immagine speciale**. Lo sfondo verde o a tinta unita si toglie da solo. Senza immagine la carta usa l'avatar normale.

Nel periodo ognuno riceve **in più** le bustine speciali, oltre a quella del giorno. Le carte compaiono nell'album, nella sezione dell'espansione. Finito il periodo non si trovano più, ma chi le ha le tiene. Tutto si cambia anche dopo: date, bustine, carte in più. Una carta già trovata da qualcuno non si toglie. Un'espansione già trovata non si cancella, si **sospende**.

## Sicurezza dei dati
- Chi guarda le chiamate nel browser vede solo quello che serve a lui: niente email né dati di altri, e i compagni compaiono con **codici non indovinabili** (`backend/app/publicid.py`, derivati da `SECRET_KEY`) invece dei numeri del database.
- Prima dell'accesso `/api/rules` dà solo nome squadra e campionato; le risposte `/api/*` hanno `Cache-Control: no-store`; il sito pubblicato non ha mappe del codice né messaggi di debug.
- Le chiamate che l'app fa restano visibili nel browser (è inevitabile per qualsiasi sito): la protezione è che servono l'accesso, controllano sempre i permessi e restituiscono il minimo.

## Calendario, scommesse manuali, Home e moneta
- **Calendario**: una partita nuova compare subito in *Partite* (con palestra e indirizzo, mappa al tocco) ma **senza quote**: le crei dall'admin con «Genera le scommesse» quando vuoi.
- **Scommesse manuali**: in bozza o a partita aperta (prima dell'inizio) puoi aggiungere un evento con la quota che vuoi; a fine partita lo segni vero, falso o annullato.
- **Home**: in alto la carta più preziosa di ogni utente (`/api/stickers/best`: Icon › maglia › extra › Team of the Week › normali per rarità).
- **Nome dei punti e moneta**: Admin → Funzioni; il nome (es. «Bullini») e un'immagine per la moneta, salvati come impostazioni della squadra.
- **Controllo bustine**: `flask controlla-bustine` (parte da solo a ogni aggiornamento) verifica una bustina per ogni giocata vinta e rimedia a quelle mancanti.

## Correggere un referto a giornata chiusa

Nella pagina admin della partita chiusa c'è **Correggi il referto**. Modifichi e salvi il referto, controlli gli esiti, poi premi **Ricalcola esiti e punti**. Chi aveva giocato una scommessa che cambia esito riceve o restituisce la differenza (movimento «Correzione referto»), lo stesso per multiple e pronostici. Il bonus di giornata e le bustine già date non cambiano.

## Novità per tutti

Quando esce una versione nuova (una voce in cima a `frontend/src/changelog.js`), la prima volta che ognuno riapre l'app compare un riquadro con le novità. Le voci con `admin: true` le vede solo l'admin. Chi si è appena registrato vede la guida iniziale e non anche le novità.

## Riepilogo partita e PDF

- **Riepilogo:** a scommesse chiuse, nella pagina di ogni partita c'è il riepilogo, che si aggiorna in diretta durante lo scout. Contiene:
  - punti fatti e subiti, e i nostri errori;
  - come sono arrivati i punti: i nostri da attacco, ace, muro o errori loro; i loro da punti loro, nostri errori in battuta, in attacco e altri, cartellini rossi;
  - cambi e timeout;
  - il tabellino;
  - il dettaglio set per set.
- **Tabellino:** si scelgono le colonne da vedere: set giocati, punti, punti in attacco, ace, muri, errori in battuta, errori in attacco, murate prese, altri errori ed efficienza. Gli errori sono in rosso e il telefono ricorda la scelta.
- **Referto a mano:** oltre a punti, ace, muri ed errori in battuta si scrivono anche errori in attacco, murate prese, altri errori, attacchi e battute rimasti in gioco. Se c'è lo scout arrivano già compilati.
- **PDF:** appena la partita inizia e ci sono dei dati compare il pulsante **📄 PDF**, in alto a destra nel riepilogo della pagina della partita. Finché la partita non è finita il PDF è segnato «In corso (parziale)». Contiene tutto il riepilogo con lo stemma. Il link è firmato: si apre anche senza accesso, quindi si può girare nel gruppo, ma non si può indovinare quello di un'altra partita.

## Scheda del giocatore

In **Squadra** si tocca un giocatore per aprire la sua scheda. I compagni vedono nome, numero, ruolo e statistiche; i titolari presunti restano visibili solo all'admin. La scheda contiene:
- **Numeri principali:** punti a set, punti a partita, punti totali, errori a set.
- **Percentuali:** quota dei punti della squadra fatti da lui, set giocati da titolare, e come fa punti (attacco, ace, muri).
- **Medie:** totale, a partita e a set di punti, attacco, ace, muri e dei tre tipi di errore; più punti per ogni errore, saldo medio (punti meno errori) e miglior partita.
- **Andamento:** un grafico dei punti partita per partita.
- **Elenco delle partite** con tutti i numeri. Ogni partita si tocca per aprirla.

Titolarità ed errori in attacco contano solo le partite fatte con lo scout.

## Cambiare idea prima della partita

In **Le mie giocate** ogni giocata ha **Modifica** e **Cancella** finché la partita non inizia. Modificando cambia la puntata, e la quota diventa quella attuale della scommessa. Cancellando la puntata torna indietro. Le multiple si cancellano finché nessuna delle loro partite è iniziata. All'orario d'inizio tutto si blocca.

## Correggere una quota sballata

Da admin, nella pagina della partita, ogni scommessa ha il pulsante **Quota** anche dopo la pubblicazione, finché la giornata non è chiusa. Scrivi la quota nuova e salva. Se qualcuno l'aveva già giocata, chiede conferma: quelle giocate, e le multiple che la contengono, vengono rimborsate, così nessuno resta con la quota vecchia. Gli altri possono rigiocarla alla quota nuova finché la partita non inizia.

Le quote di risultato dipendono molto dalla **forza dell'avversario** (Avversari, da 1 a 5): una squadra segnata troppo forte fa salire parecchio le quote delle nostre vittorie.

## Eliminare una partita

Da admin, nella pagina della partita, **🗑 Elimina partita** funziona anche se è pubblicata o in corso, per esempio se l'hai inserita male. Chiede due tocchi, rimborsa le giocate e cancella scout, statistiche e proposte. Una giornata già chiusa e pagata non si elimina: per correggere i punti si usa Utenti → Punti ±.

## Premi e grafica

- **Premi:** in classifica c'è il riquadro dei premi di fine girone di ritorno, il 31 gennaio 2027. Il primo vince una cena offerta al Ghigiu Risto Pub, l'ultimo porta le paste all'allenamento. Il riquadro mostra il conto alla rovescia e chi è in testa e in fondo in quel momento. Testi e data si cambiano in `backend/.env` con `PRIZE_FIRST`, `PRIZE_LAST` e `SEASON_END`.
- **Chi può vincere la cena:** servono almeno 10 giocate in tutto (singole o multiple) e almeno una giocata in metà delle giornate chiuse, arrotondata per eccesso. Il pronostico gratuito da solo non conta. Chi non ha i requisiti resta in classifica ma la cena va al primo tra chi li ha; sotto il suo nome vede cosa gli manca. Le soglie si cambiano in `backend/.env` con `PRIZE_MIN_BETS` e `PRIZE_MIN_MATCH_SHARE` (0.5 = metà).
- **Colori:** bordeaux e oro dello stemma, in tutta l'app e anche in modalità scura.
- **Loghi:** vanno in `frontend/public/brand/`.
  - `logo.png` è lo stemma della squadra. Compare in testata e nella pagina di accesso, e al primo avvio diventa anche l'icona dell'app: lo script `strumenti/icone.py`, lanciato da solo da `./avvia.sh` e `./pubblica.sh`, la ritaglia a cerchio su fondo bordeaux.
  - `ghigiu.png` è il logo del ristorante, accanto al premio del primo posto.
  - Finché i file mancano, l'app usa le icone di prima.

## Giocate proposte dai compagni (AI)

Nella pagina di ogni partita, finché le scommesse sono aperte, c'è il riquadro **💡 Proponi una giocata**. Il compagno scrive la giocata come gli viene, per esempio "il coach chiama time out prima del 10 pari", e Claude:
- controlla che abbia senso, cioè che riguardi la partita, si possa verificare a fine gara, non sia offensiva e non sia già presente;
- se non va bene, spiega perché e suggerisce come riscriverla;
- la riscrive nello stile delle altre, in italiano corretto, e stima una quota.

La quota è sempre quella ragionata dall'AI. Se la giocata corrisponde a una scommessa che l'app sa calcolare, per esempio "Verdi fa almeno 2 ace", l'esito si calcola da solo dal referto. Altrimenti lo decide l'admin a fine partita.

Il compagno vede l'anteprima e, se gli va bene, tocca **Pubblica per tutti**: la giocata compare nella sezione "Proposte dai compagni" con il suo nome.

**Limiti**
- Ogni utente può far valutare 8 proposte per partita e pubblicarne 3. Si cambiano in `backend/.env` con `PROPOSALS_PER_MATCH` e `PUBLISHED_PER_MATCH`.
- "Nuove scommesse" non tocca le proposte.
- L'admin può togliere una proposta finché la partita non inizia; chi l'aveva giocata viene rimborsato.

**Attivazione**
Serve una chiave API di Anthropic, che si crea su https://console.anthropic.com.
- Va messa in `ANTHROPIC_API_KEY` dentro `backend/.env`.
- Online, apri `fantavolley/backend/.env` dalla scheda Files di PythonAnywhere, aggiungi la riga e premi Reload. Il piano gratuito di PythonAnywhere può contattare `api.anthropic.com`.
- Senza chiave il riquadro non compare.
- Ogni valutazione è una chiamata a Claude Haiku 5.5, il modello più leggero: costa meno di un decimo di centesimo e va sul tuo account Anthropic.

## Quote e titolari

- **Quota:** è `0,95 / probabilità`, compresa tra 1,05 e 20.
- **Probabilità:** il generatore simula la partita 3.000 volte e conta quante volte la scommessa si avvera. La simulazione usa:
  - forza nostra e dell'avversario;
  - ruolo e minutaggio di ogni giocatore;
  - le statistiche vere delle partite chiuse.
- **Titolari:** l'admin indica per ogni giocatore i **titolari presunti** con il campo **utilizzo**. Dalle formazioni e dai cambi segnati nello scout l'app calcola poi in quanti set ognuno parte in campo e in quanti gioca. Dopo circa 3 partite scoutate i dati veri pesano quanto l'indicazione dell'admin, poi sempre di più.
  - Chi per l'app è riserva riceve scommesse come "entra in campo" o "entra e fa almeno N punti".
  - In **Giocatori** l'admin vede cosa ha imparato l'app per ognuno.
- **Rendimento:** i punti, gli ace e i muri reali per set sostituiscono pian piano le stime legate al ruolo.
- **Allenatore:** cambi e timeout segnati nello scout, o scritti nel referto, danno scommesse come "Il coach fa almeno N cambi" o "chiama almeno N timeout". La partenza è di 2 cambi e 1 timeout per set; poi conta quello che fa davvero. Il limite è di 6 cambi e 2 timeout per set.
- **Scommesse di squadra:** con i punti dei set ci sono anche "Facciamo almeno N punti", "Concediamo al massimo N punti", "Vinciamo il primo set", "Almeno un set ai vantaggi" e "Sbagliamo al massimo N battute". Se manca il punteggio dei set, l'esito di queste scommesse lo decide l'admin.

## Avvio

Serve Python 3.11+ e Node 20+. Dalla cartella del progetto:

```bash
./avvia.sh
```

Al primo avvio installa tutto da solo, e ci mette un paio di minuti. Se `backend/.env` non esiste chiede l'email dell'admin e lo crea. Poi apre il browser e stampa l'indirizzo da aprire dal telefono sulla stessa Wi-Fi.

Il database parte vuoto, in `backend/instance/fanta.db`. Chi si registra con l'email in `ADMIN_EMAILS` diventa admin: al primo accesso trova la guida introduttiva e la lista dei **primi passi**:
1. censire la rosa, anche incollandola tutta insieme;
2. inserire le squadre del girone;
3. creare e pubblicare la prima partita;
4. invitare i compagni;
5. scegliere chi fa lo scout.

## Provare con dati finti

```bash
./avvia.sh prova
```

Apre l'app su http://localhost:5050 con un database separato, `backend/instance/prova.db`. Contiene una rosa finta con titolari e allenatore, 4 avversari, una partita già iniziata da scoutare subito e una della settimana dopo su cui scommettere. Entri subito come admin, senza password; in alto una striscia gialla ricorda che è la prova. L'accesso automatico esiste solo in questa modalità. Il database vero non viene toccato. Per ripartire da zero cancella `prova.db`.

## I dati e gli aggiornamenti

Tutti i dati stanno in `backend/instance/fanta.db`: utenti, rosa, partite, scommesse e scout.
- **Aggiornamenti:** quando aggiorni il codice dell'app il database resta com'è. Le colonne nuove vengono aggiunte da sole all'avvio, senza cancellare niente.
- **Copie di sicurezza:** a ogni avvio `./avvia.sh` fa una copia del database in `backend/instance/backup/` e tiene le ultime 10.
- **Ripristino:** per tornare a una copia, ferma l'app e copia il file che ti serve al posto di `fanta.db`.
- **Online:** con Docker il database deve stare su un volume persistente (vedi sotto).
- **Novità:** nel pannello admin la sezione *Novità* racconta cosa cambia a ogni rilascio. Il testo sta in `frontend/src/changelog.js`: a ogni rilascio si aggiunge una voce in cima con numero di versione, data e novità. Finché l'admin non la apre, nel menu compare un pallino rosso.

## Sviluppo in locale

Per lavorare sul codice con il ricaricamento automatico del frontend:

```bash
cd backend
python3 -m venv .venv && .venv/bin/pip install -r requirements.txt
cp .env.example .env                      # metti la tua email in ADMIN_EMAILS
.venv/bin/flask --app wsgi run --port 5001
```

In un altro terminale:

```bash
cd frontend
npm install
npm run dev          # http://localhost:5173 (le chiamate /api vanno a Flask)
```

Test del backend:

```bash
cd backend && .venv/bin/python -m pytest -q
```

Se ti sei registrato prima di impostare `ADMIN_EMAILS`, puoi diventare admin con `flask --app wsgi make-admin tua@email.it`.

## Metterla online (PythonAnywhere, gratis)

Il pacchetto e la cartella sul server si chiamano ancora `fantavolley`, il vecchio nome dell'app. Vanno lasciati così: sul server il database sta in `~/fantavolley`, e cambiando nome l'app ripartirebbe vuota.

L'app sta su PythonAnywhere: è gratis, sempre accesa e con HTTPS. Il link è del tipo `https://NOMEUTENTE.pythonanywhere.com`, e lo condividi con i compagni insieme al codice squadra.

**La prima volta**
1. Crea un account gratuito "Beginner" su https://www.pythonanywhere.com. Il nome utente diventa il link: per esempio `gazzebulls` dà `gazzebulls.pythonanywhere.com`.
2. Scheda **Web** → **Add a new web app** → **Manual configuration** → **Python 3.11**.
3. Sul computer, nella cartella del progetto, lancia:
   ```bash
   ./pubblica.sh
   ```
   Fa girare i test, compila l'app e crea `pubblicazione/fantavolley.zip`.
4. Scheda **Files**: carica `fantavolley.zip` nella cartella home.
5. Scheda **Consoles** → **Bash**, e incolla:
   ```bash
   unzip -o fantavolley.zip -d fantavolley && bash fantavolley/installa.sh
   ```
6. Scheda **Web**: attiva **Force HTTPS**.

Alla prima installazione partono online anche i dati che hai sul computer, cioè il tuo account e la rosa. Le impostazioni (admin, codice squadra, nome squadra) vengono da `backend/.env`, con una chiave segreta nuova creata sul server. Per partire online da zero, crea il pacchetto con `SENZA_DATI=1 ./pubblica.sh`.

**Per aggiornare**
Ripeti i passi 3, 4 e 5.
- Database e impostazioni del server non vengono toccati.
- Prima di ogni aggiornamento viene fatta una copia di sicurezza del database, e restano le ultime 10.
- La web app si riavvia da sola.

**Da sapere**
- Il piano gratuito va rinnovato ogni 3 mesi: PythonAnywhere manda una mail, e basta entrare e premere il pulsante nella scheda Web.
- Per cambiare un'impostazione online, apri `fantavolley/backend/.env` dalla scheda Files, modificalo e premi **Reload** nella scheda Web.

In alternativa va bene qualsiasi servizio che esegue il `Dockerfile`, come Railway, Render o Fly.io. In quel caso il database deve stare su un volume persistente:

```bash
docker build -t fantavolley .
docker run -p 8000:8000 --env-file backend/.env -v fantavolley-data:/app/backend/instance fantavolley
```

In futuro, per pubblicarla sugli store, si può impacchettare con Capacitor senza riscrivere il frontend.

## Struttura

- `backend/app/models.py`: utenti, giocatori, avversari, partite, statistiche, scommesse, movimenti punti.
- `backend/app/generator.py`: simulazione e scelta delle scommesse.
- `backend/app/settlement.py`: esiti, vincite, bonus e rimborsi.
- `backend/app/ai_bets.py`: scommesse e quote di ogni partita decise da Claude.
- `backend/app/report.py`: riepilogo partita e PDF.
- `backend/app/stats.py`: andamento della classifica, riepilogo di giornata, badge, record e classifiche della squadra.
- `backend/app/push.py`: notifiche push.
- `backend/app/proposals.py`: valutazione delle giocate proposte con Claude.
- `backend/app/livescore.py`: regole del set e ricostruzione di punteggio, formazioni e statistiche dagli eventi dello scout.
- `backend/app/routes/scout.py`: API dello scout live.
- `avvia.sh`: avvio con un solo comando.
- `strumenti/icone.py`: icone dell'app dallo stemma.
- `pubblica.sh` e `deploy/pythonanywhere/installa.sh`: pacchetto e installazione su PythonAnywhere.
- `backend/app/routes/`: API per autenticazione, giocatori e admin.
- `frontend/src/`: app Vue 3 (PWA), con le schermate admin in `views/admin/`.
