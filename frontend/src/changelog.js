// Novità da un rilascio all'altro, dalla più recente. Si aggiunge una voce in cima a ogni rilascio:
// la sezione "Novità" del pannello admin la mostra e segnala con un pallino quelle non ancora lette.
export const RELEASES = [
  {
    version: '3.7',
    date: '2026-11-16',
    title: 'Più sicura, più bella',
    items: [
      {
        icon: '🔒',
        title: 'Meno dati in giro',
        text: 'I codici dei compagni non sono più numeri progressivi ma codici che non si possono indovinare; prima dell\'accesso l\'app mostra solo lo stretto necessario e le risposte non restano in cache.',
      },
      {
        icon: '✨',
        title: 'Grafica e animazioni nuove',
        text: 'Schede più morbide con ombre leggere, tasti che si premono con un piccolo rimbalzo, ingresso a cascata delle pagine, barra in basso trasparente e testata con sfumatura. Tutto più fluido (e senza animazioni se hai il movimento ridotto).',
      },
      {
        icon: '📋',
        title: 'Scout più semplice',
        admin: true,
        text: 'Le opzioni (frecce, punto loro) stanno chiuse in una riga sola, «Annulla» è sempre nel tabellone, il punteggio fa un piccolo effetto quando cambia e il telefono vibra a ogni tocco.',
      },
    ],
  },
  {
    version: '3.6',
    date: '2026-11-15',
    title: 'Album a pagine, Scout senza internet, calendario e Home personale',
    items: [
      {
        icon: '🎴',
        title: 'La Home mostra la tua carta, grande',
        text: 'In alto c\'è una tua carta, bella grande: scegli tu quale con «Scegli quale mostrare» (anche una non rarissima). Se non scegli, mostra la più preziosa. Toccandola vai all\'album; le sezioni sono scese sotto.',
      },
      {
        icon: '🗂️',
        title: 'Icon, extra e maglie in pagine a parte',
        text: 'Dall\'album apri una pagina per ogni tipo, con carte grandi, il nome sempre visibile e la vista a tutto schermo toccandole.',
      },
      {
        icon: '📅',
        title: 'Calendario completo con palestre e indirizzi',
        text: 'In Partite vedi anche le partite ancora senza quote, con palestra e indirizzo (tocca per aprire la mappa). Le quote si creano solo quando l\'admin lo decide.',
      },
      {
        icon: '🎁',
        title: 'Una bustina per ogni giocata vinta, controllata',
        text: 'Anche dopo una correzione del referto: ognuno riceve esattamente una bustina per ogni giocata vinta, né di più né di meno.',
      },
      {
        icon: '📋',
        title: 'Scout completo anche senza internet',
        admin: true,
        text: 'Lo Scout funziona in tutto senza rete: formazioni, cambi, punti, timeout, cartellini, frecce. Le partite si scaricano sul telefono quando c\'è internet; tutto quello che segni resta lì e parte da solo, nell\'ordine, appena torna la rete. Inoltre: «+1 Loro» in un tocco, interfaccia invertibile, nomi fissi, comandi più grandi.',
      },
      {
        icon: '🎲',
        title: 'Scommesse manuali anche a partita aperta',
        admin: true,
        text: 'Puoi aggiungere una scommessa con la quota che vuoi per eventi fuori dalle statistiche, anche a partita già aperta, e poi segnarla vera o falsa. Nel referto i titolari sono preselezionati come «ha giocato».',
      },
      {
        icon: '🪙',
        title: 'Nome dei punti e moneta personalizzati',
        admin: true,
        text: 'In Admin → Funzioni: scegli come chiamare i punti (es. «Bullini») e carica un\'immagine per la moneta (anche la prima figurina azzurra).',
      },
    ],
  },
  {
    version: '3.5',
    date: '2026-11-13',
    title: 'Carte Icon',
    items: [
      {
        icon: '👑',
        title: 'Le carte Icon',
        text: 'Una nuova rarità: le leggende. Carta crema e oro con cornice perlata, marchio ICON e avatar in bianco e nero. Escono in più nelle bustine normali (al massimo una per bustina), hanno il loro walkout e la loro sezione «Icon» nell\'album.',
      },
      {
        icon: '🔎',
        title: 'Il nome anche sulle carte che mancano',
        text: 'Nell\'album, le carte non ancora trovate mostrano il nome del giocatore sotto il «?»: così sai subito chi ti manca. Vale per tutte: normali, Team of the Week, extra e Icon.',
      },
      {
        icon: '📦',
        title: 'Pagina Bustine sempre ferma',
        text: 'La pagina delle bustine non scorre più: la bustina si adatta allo spazio, su qualsiasi schermo.',
      },
      {
        icon: '🛠️',
        title: 'Crea una Icon con nome e avatar',
        admin: true,
        text: 'In Admin → Giocatori, «Carte Icon»: scrivi il nome, carichi l\'avatar (con sfondo verde o a tinta unita si toglie da solo) e scegli la probabilità. La carta si crea da sola con i colori Icon e l\'avatar diventa in bianco e nero, mantenendo la sua maglia. Non deve essere un giocatore attuale.',
      },
      {
        icon: '🖼️',
        title: 'Figurine extra a tutta carta',
        admin: true,
        text: 'Le illustrazioni piene (con il loro sfondo) riempiono tutta la carta; il nome può andare su due righe. Per le figurine già caricate, ricarica l\'immagine.',
      },
    ],
  },
  {
    version: '3.4',
    date: '2026-11-13',
    title: 'Giocate più chiare e Team of the Week',
    items: [
      {
        icon: '🧩',
        title: 'Singola o multipla, mai tutte e due',
        text: 'Una scommessa già dentro una multipla non si gioca anche da sola, e viceversa. Nella pagina della partita le scommesse bloccate sono grigie e dicono perché; mentre prepari una multipla, «Punta» resta spento per quelle scommesse.',
      },
      {
        icon: '🔔',
        title: 'Giocate doppie annullate in automatico',
        text: 'Se avevi già una scommessa sia da sola sia in una multipla, l\'app annulla quella fatta dopo (se la partita non è ancora iniziata), ti restituisce i punti e ti manda una notifica: puoi rifarla. Lo vedi anche nei movimenti.',
      },
      {
        icon: '🌟',
        title: 'Team of the Week: sempre 2 carte',
        text: 'Ogni settimana i 2 migliori della partita diventano carte del Team of the Week. Nel motivo che vede l\'admin contano solo gli errori veri, senza le murate prese.',
      },
      {
        icon: '📦',
        title: 'Al massimo 4 bustine in attesa',
        text: 'Le bustine regalate ogni giorno si accumulano fino a 4: se ne hai già 4 da aprire, quella nuova non arriva finché non ne apri una. Non si recuperano i giorni saltati. Le bustine per le giocate vinte e quelle in regalo dell\'admin arrivano sempre.',
      },
      {
        icon: '🤝',
        title: 'Scambi anche per il Team of the Week',
        text: 'In Scambi c\'è il nuovo tasto «🌟 TOTW»: un tuo doppione di una carta del Team of the Week per un doppione di un compagno, anche di settimane o giocatori diversi. Le proposte ricevute mostrano la partita e la volta numero quanto. Nell\'album, sulle carte che ti mancano, tocca «♡ Cerco»: i compagni vedono cosa cerchi quando propongono lo scambio.',
      },
      {
        icon: '🎬',
        title: 'Walkout per le carte rare',
        text: 'Quando nella bustina c\'è una carta rara (platino, Team of the Week, edizione speciale, maglia diamante o figurina extra) parte il walkout: buio, raggi di luce, tre indizi (tipo di carta, ruolo, numero), il nome e poi l\'impatto. Tocca per saltarlo.',
      },
      {
        icon: 'ℹ️',
        title: 'Probabilità in un pop-up',
        text: 'Toccando «Probabilità» sulla bustina si apre un pop-up fermo al centro, con le percentuali ben leggibili. La pagina sotto non scorre.',
      },
      {
        icon: '🛠️',
        title: 'Scegli tu il Team of the Week',
        admin: true,
        text: 'In Admin → Espansioni, dopo aver scelto la partita puoi indicare tu i 2 giocatori («Crea con i miei 2») invece della proposta automatica; per pubblicare servono sempre 2 giocatori.',
      },
    ],
  },
  {
    version: '3.3',
    date: '2026-11-13',
    title: 'Figurine più generose e quote che si aggiornano',
    items: [
      {
        icon: '🃏',
        title: 'Bustine con 3 figurine e probabilità visibili',
        text: 'Ogni bustina ha ora 3 figurine di giocatori diversi. Tocca «ℹ️ Probabilità» sulla bustina per vedere cosa può uscire, comprese le carte speciali e le maglie diamante.',
      },
      {
        icon: '🎛️',
        title: 'Bustine configurabili dall\'admin',
        text: 'In Admin → Funzioni dell\'app → «Contenuto delle bustine» scegli quante carte ha una bustina (da 1 a 6) e con che probabilità esce ogni rarità, carta per carta; lì scegli anche la probabilità della maglia diamante (di base circa 1 su 150, 0 la spegne). «Valori di base» ripristina tutto.',
        admin: true,
      },
      {
        icon: '⭐',
        title: 'Carte speciali: +5% in più',
        text: 'Una carta speciale (Team of the Week, edizioni) dà il bonus della tua figurina normale più rara di quel giocatore più il 5%: con l\'argento sono 10% + 5% = 15%. Senza figurine normali vale come un bronzo più 5%.',
      },
      {
        icon: '📈',
        title: 'Le quote seguono le figurine nuove',
        text: 'Se trovi una figurina dopo aver giocato, le quote delle tue giocate ancora aperte (anche le multiple) salgono da sole e ricevi una notifica.',
      },
      {
        icon: '🚫',
        title: 'Una quota, o da sola o in multipla',
        text: 'Una scommessa già giocata da sola non può stare anche in una multipla, e viceversa.',
      },
      {
        icon: '♥',
        title: 'Figurine cercate',
        text: 'Nell\'album tocca una figurina che ti manca e premi «♥ Cerco»: i compagni lo vedono negli scambi e sanno cosa ti serve. Nei doppioni, il pulsante per scambiarli sta in evidenza. Negli scambi scegli il compagno da un menu e vedi cosa ha di doppio (con «ti manca» in evidenza), cosa dei tuoi gli serve e la sua lista dei desideri.',
      },
      {
        icon: '🏹',
        title: 'Frecce dello scout a comando',
        text: 'Con il campetto acceso, lo scout può spegnere e riaccendere le frecce con un tocco quando il gioco è veloce. Resta sul suo telefono.',
      },
      {
        icon: '👋',
        title: 'Guida iniziale rifatta',
        text: 'La guida che vedi al primo accesso è nuova: Home, barra in basso, scommesse, figurine, bonus e scambi. La rivedi da «Come funziona» nel menu.',
      },
      {
        icon: '✨',
        title: 'Figurine extra fisse, come le maglie',
        text: 'In Admin → Giocatori, «Figurine extra»: crei versioni speciali fisse (non a tempo) con nome, immagine e probabilità per bustina. Escono in più nelle bustine normali, come la maglia diamante. Se la leghi a un giocatore, chi la trova ha anche il bonus delle carte speciali su di lui.',
        admin: true,
      },
    ],
  },
  {
    version: '3.2',
    date: '2026-11-12',
    title: 'Le mie statistiche, account e privacy',
    items: [
      {
        icon: '📊',
        title: 'Le mie statistiche',
        text: 'Se l\'admin ti ha collegato al tuo giocatore, nel Profilo trovi le tue statistiche: totali, medie, ultime partite e la scheda completa.',
      },
      {
        icon: '🔗',
        title: 'Collega un utente al suo giocatore',
        text: 'In Admin → Utenti, su ogni persona, il menu «Giocatore collegato» sceglie la sua scheda della rosa. Un giocatore può essere collegato a una sola persona; scegliendo «Nessuno» si scollega.',
        admin: true,
      },
      {
        icon: '🔐',
        title: 'Account, password e privacy',
        text: 'Nel Profilo, «Account, password e privacy»: cambi la password, esci da tutti i dispositivi, scarichi i tuoi dati o elimini l\'account. C\'è anche la pagina Privacy; alla registrazione si accetta l\'informativa.',
      },
      {
        icon: '🛡️',
        title: 'Niente parolacce, niente foto inadatte',
        text: 'Nomi e giocate con parolacce o offese vengono rifiutati, anche scritti con numeri e simboli. Le foto caricate dall\'admin le controlla l\'intelligenza artificiale, se è attiva.',
      },
      {
        icon: '🎁',
        title: 'Scambi: utile anche per l\'altro',
        text: 'Per ogni compagno vedi quanti dei tuoi doppioni gli mancano, oltre a quelli suoi che mancano a te: gli scambi utili a entrambi sono più facili da trovare.',
      },
      {
        icon: '✉️',
        title: 'Email più belle',
        text: 'L\'email per cambiare la password ha una grafica curata, con il logo e un pulsante grande.',
      },
    ],
  },
  {
    version: '3.1',
    date: '2026-11-12',
    title: 'Home nuova e figurine più comode',
    items: [
      {
        icon: '🏠',
        title: 'Home a tessere',
        text: 'La schermata principale ha le tessere per andare subito dove serve (Fanta, Figurine, Squadra…) e la barra in basso animata. Le partite hanno la loro pagina.',
      },
      {
        icon: '🃏',
        title: 'Figurine a sezioni',
        text: 'L\'album si apre subito sulle tue figurine; scambi con i compagni, scambio dei doppioni e altre cose stanno più in basso, in «Altro».',
      },
      {
        icon: '🌟',
        title: 'Raccoglitore del Team of the Week',
        text: 'Tutte le carte del Team of the Week, di tutte le settimane, stanno insieme in un solo raccoglitore. Sotto ogni carta la partita e la volta numero quanto per quel giocatore; dalla seconda il numero è anche sulla carta.',
      },
      {
        icon: '🖼️',
        title: 'Figurine più pulite',
        text: 'Il numero di maglia sta dietro il giocatore e il nome dell\'edizione nella fascia in basso: niente più scritte sopra l\'avatar. Il passaggio tra le pagine è più fluido.',
      },
      {
        icon: '🤝',
        title: 'Scambi più chiari',
        text: 'Prima di proporre uno scambio vedi se il compagno ha già quella figurina (difficile che accetti) e se quella che ricevi ti manca davvero.',
      },
      {
        icon: '🔐',
        title: 'Il tuo account',
        text: 'Nel Profilo, in «Account, password e privacy»: cambi la password, esci da tutti i dispositivi, scarichi i tuoi dati o elimini l\'account, e trovi l\'informativa sulla privacy. Quando le email sono attive, con «Password dimenticata?» ti arriva un link per sceglierne una nuova.',
      },
      {
        icon: '🗄️',
        title: 'Copie notturne del database',
        admin: true,
        text: 'Con «flask --app wsgi backup-db» si salva una copia del database (tiene le ultime 14). Va lanciato ogni notte con un\'attività programmata. L\'app controlla anche che la chiave segreta sia abbastanza lunga.',
      },
      {
        icon: '⏱️',
        title: 'Bustine ogni quante ore',
        admin: true,
        text: 'In Admin → Funzioni si sceglie ogni quante ore arriva la bustina in regalo: 24 è una al giorno, il minimo è 6 ore. Le bustine per le giocate vinte non cambiano.',
      },
      {
        icon: '💎',
        title: 'Maglie con lo sfondo tolto',
        admin: true,
        text: 'Le foto delle maglie diamante perdono da sole lo sfondo verde o a tinta unita e la maglia si mette al centro della carta. Se la maglia è verde, usa uno sfondo magenta.',
      },
      {
        icon: '🗑️',
        title: 'Eliminare un giocatore',
        admin: true,
        text: 'In Admin → Giocatori si elimina per sempre un giocatore inserito per sbaglio: spariscono statistiche, figurine e scambi, e le giocate aperte su di lui vengono rimborsate. Per chi ha solo smesso basta «Togli dalla rosa».',
      },
      {
        icon: '🎁',
        title: 'Bustine in regalo solo dal proprietario',
        admin: true,
        text: 'Le bustine extra le regala solo il proprietario dell\'app (l\'email in ADMIN_EMAILS). Gli altri admin non vedono più il pulsante.',
      },
      {
        icon: '📋',
        title: 'Menu Admin a tendina',
        admin: true,
        text: 'Le pagine dell\'admin si scelgono da un menu a tendina, e nel Profilo admin e scout trovano subito cosa c\'è da fare.',
      },
    ],
  },
  {
    version: '3.0',
    date: '2026-11-12',
    title: 'Maglie diamante, segreti e menu più ordinati',
    items: [
      {
        icon: '💎',
        title: 'Figurine diamante delle maglie',
        text: 'Le maglie da gioco di casa e da trasferta diventano figurine diamante, le più rare di tutte: circa una bustina su 150. L\'admin carica le foto in Admin → Giocatori.',
      },
      {
        icon: '🥚',
        title: 'Tre segreti nascosti',
        text: 'Nell\'app ci sono tre segreti: chi li trova sblocca gli obiettivi rari Curioso e Detective. Un indizio? Lo stemma ha pazienza, il pallone conta fino a sette, la notte porta consiglio.',
      },
      {
        icon: '🧭',
        title: 'Fanta e figurine separati dallo scout',
        text: 'In basso: Partite, Fanta (giocate, classifica, obiettivi), Figurine (album, bustine, scambi), Squadra e Profilo. Il menu laterale è diviso per sezioni, con lo scout e l\'admin a parte.',
      },
      {
        icon: '🛠️',
        title: 'Correzioni',
        text: 'La figurina del coach maggiora tutte le scommesse su di lui (anche cambi e timeout). Con il referto a mano non compare più uno 0% di set da titolare. Team of the Week al 30% nelle bustine. Posizioni e formazione avversari si accendono a parte nello scout.',
      },
    ],
  },
  {
    version: '2.9',
    date: '2026-11-12',
    title: 'Figurine che fanno vincere di più',
    items: [
      {
        icon: '🎯',
        title: 'Bonus sulle scommesse',
        text: 'Se hai la figurina di un giocatore, le scommesse su di lui pagano di più: bronzo +5%, argento +10%, oro +15%, platino +25%. Vale la tua figurina migliore e la quota maggiorata la vedi prima di giocare.',
      },
      {
        icon: '✨',
        title: 'Espansioni a tempo limitato',
        text: 'In certi periodi (Natale, Carnevale, Pasqua, Team of the Season…) arrivano in più le bustine speciali, con carte che si trovano solo in quei giorni. Finito il periodo restano nel tuo album.',
      },
      {
        icon: '🌟',
        title: 'Team of the Week',
        text: 'Dopo ogni partita i 2 migliori diventano carte nere lucenti: si trovano nelle bustine normali (10% a bustina) fino all\'inizio della partita dopo. Chi ci entra più volte ha il numero sulla carta.',
      },
      {
        icon: '🥇',
        title: 'Carte speciali come un oro',
        text: 'Le carte delle edizioni speciali e del Team of the Week danno lo stesso bonus dell\'oro sulle quote: +15%.',
      },
      {
        icon: '🛠️',
        title: 'Espansioni dal pannello',
        admin: true,
        text: 'In Admin → Espansioni: il Team of the Week proposto dal referto da confermare e da aprire o chiudere a mano; per le edizioni nome, tema, date, bustine al giorno, % nelle bustine normali, carte per bustina, carte in più o in meno, titolo e immagine speciale per ogni carta. Tutto si cambia anche dopo.',
      },
      {
        icon: '🗑️',
        title: 'Eliminare qualsiasi account',
        admin: true,
        text: 'In Utenti si elimina anche chi ha già giocato: spariscono giocate, punti, figurine, bustine e scambi. Le giornate chiuse restano com\'erano.',
      },
    ],
  },
  {
    version: '2.8',
    date: '2026-11-11',
    title: 'Scout più completo e più veloce',
    items: [
      {
        icon: '⚡',
        title: 'Inizio scambio con un tocco',
        text: 'Se battiamo noi compare la barra della battuta (ace, errore e qualità); se battono loro la riga della ricezione. Le azioni impossibili spariscono, così nessun passaggio a vuoto.',
      },
      {
        icon: '📥',
        title: 'Ricezioni, difese e qualità',
        text: 'Ricezione e difesa con ++, +, − ed errore; attacchi in campo +, − o murati ma coperti; battute che tornano. Tutto nel riepilogo e nel PDF, con la % positiva.',
      },
      {
        icon: '🔢',
        title: 'Avversari per posizione',
        text: 'I loro numeri da P1 a P6: l\'app segue la loro rotazione e dice chi batte per loro.',
      },
      {
        icon: '🎛️',
        title: 'Scout su misura',
        admin: true,
        text: 'In Funzioni, sotto Scout, si sceglie cosa mostrare (azioni in campo, qualità, ricezione, difesa, avversari, campetto): quello che non si segna non compare.',
      },
      {
        icon: '🎁',
        title: 'Bustine in regalo dall\'admin',
        admin: true,
        text: 'In Utenti si regalano bustine a tutti o a una persona, con il numero e il motivo.',
      },
      {
        icon: '👤',
        title: 'Profilo dei compagni',
        text: 'In Classifica tocca un nome: vedi punti, obiettivi e l\'album di figurine del compagno.',
      },
    ],
  },
  {
    version: '2.7',
    date: '2026-11-11',
    title: 'Figurine e bustine',
    items: [
      {
        icon: '🎴',
        title: 'Le figurine dei compagni',
        text: 'Ogni giocatore e l\'allenatore hanno la loro figurina in 4 rarità: bronzo, argento, oro e platino, sempre più difficili da trovare e con cornici e luccichii diversi.',
      },
      {
        icon: '🎁',
        title: 'Bustina di benvenuto, una al giorno e una per ogni giocata vinta',
        text: 'Per iniziare c\'è una bustina di benvenuto in regalo, oltre a quella del giorno. Nella pagina Bustine trovi quelle da aprire, a tutto schermo; se non ne hai, il conto alla rovescia per la prossima. In ogni bustina 2 figurine di 2 giocatori diversi: la prima quasi sempre di bronzo o d\'argento, la seconda con più possibilità di oro e platino.',
      },
      {
        icon: '🃏',
        title: 'Album e obiettivi della collezione',
        text: 'Nell\'album vedi cosa hai trovato, giocatore per giocatore o per rarità, e i doppioni. Ci sono 8 obiettivi nuovi, fino all\'album completo.',
      },
      {
        icon: '🤝',
        title: 'Scambi tra compagni',
        text: 'Nella pagina Scambi offri un tuo doppione a un compagno in cambio di un suo doppione della stessa rarità: lui accetta o rifiuta, e nessuno perde figurine dall\'album. Ti avvisiamo quando arriva una proposta.',
      },
      {
        icon: '🔁',
        title: 'Scambia i doppioni',
        text: 'Con 10 doppioni della stessa rarità sblocchi una figurina nuova di quella rarità, a caso tra quelle che ti mancano. C\'è anche un obiettivo per il primo scambio.',
      },
      {
        icon: '📊',
        title: 'Classifiche complete della squadra',
        text: 'In Squadra → Classifiche ogni statistica (punti, attacchi, ace, muri, errori, murate…) ha la classifica del totale e quella a set, più % punto ed efficienza in attacco.',
      },
      {
        icon: '🩹',
        title: 'Giocatori assenti',
        admin: true,
        text: 'Chi non gioca per un periodo si segna assente in Giocatori: niente scommesse né scout su di lui, ma resta in rosa e nelle figurine.',
      },
      {
        icon: '🔢',
        title: 'Set giocati nel referto',
        admin: true,
        text: 'Nel referto a mano si scrive in quanti set ha giocato ognuno, così le medie a set sono giuste anche senza scout.',
      },
      {
        icon: '✏️',
        title: 'Referti correggibili a giornata chiusa',
        admin: true,
        text: 'Se mancavano dei dati l\'admin può correggere il referto anche dopo la chiusura: gli esiti si ricalcolano e i punti si sistemano con una «Correzione referto».',
      },
      {
        icon: '📷',
        title: 'Foto e avatar delle figurine',
        admin: true,
        text: 'In Giocatori: foto da ritagliare col dito oppure avatar pronto (per esempio fatto con un\'AI, con il testo da copiare). Senza foto la figurina resta grigia.',
      },
      {
        icon: '✨',
        title: 'Novità per tutti',
        text: 'Da ora, quando l\'app si aggiorna, la prima volta che la apri ti diciamo cosa c\'è di nuovo.',
      },
    ],
  },
  {
    version: '2.6',
    date: '2026-11-11',
    title: 'Battuta automatica e frecce trascinabili',
    items: [
      {
        icon: '🤖',
        title: 'Battuta contata da sola',
        text: 'Con le posizioni l\'app sa chi è in P1: se battiamo noi e lo scambio non finisce con un ace o una battuta sbagliata, la sua battuta in campo si conta da sola. Ace e battuta sbagliata vanno a chi batte con un tocco. Un avviso rapido in basso dice cosa è stato fatto in automatico, compreso il cambio palla.',
      },
      {
        icon: '↗️',
        title: 'Frecce trascinabili, anche per le battute',
        text: 'Sul campetto la freccia si trascina col dito da dove parte la palla a dove arriva, lunga quanto serve e anche fuori dalle linee. Vale per attacchi e battute (ace, in campo, errore).',
      },
      {
        icon: '🔎',
        title: 'Direzioni filtrabili',
        text: 'Nel riepilogo le direzioni si guardano per fondamentale (attacchi o battute), per giocatore e per esito; nel PDF ci sono a parte le direzioni delle battute.',
      },
      {
        icon: '🏐',
        title: 'Campetto più evidente',
        text: 'In cima allo scout si vede se il campetto è acceso; da spento, l\'admin trova il collegamento per accenderlo in Funzioni.',
      },
    ],
  },
  {
    version: '2.5',
    date: '2026-11-11',
    title: 'Posizioni, campetto e funzioni a scelta',
    items: [
      {
        icon: '🔄',
        title: 'Scout con le posizioni',
        text: 'A inizio set basta dire in che posizione parte il palleggiatore e quale banda e quale centrale gli stanno vicino: l\'app mette tutti al loro posto, segue rotazioni e battuta e mette in evidenza chi batte. Nel riepilogo e nel PDF ci sono i punti per rotazione.',
      },
      {
        icon: '🏐',
        title: 'Campetto con le direzioni d\'attacco',
        text: 'Se lo accendi in Admin → Funzioni, dopo ogni attacco si segna con due tocchi da dove parte e dove arriva, anche per gli avversari (con i numeri di maglia in campo). Le frecce si vedono nel riepilogo; quelle degli avversari hanno un PDF a parte.',
      },
      {
        icon: '⚙️',
        title: 'Funzioni a scelta',
        text: 'In Admin → Funzioni accendi o spegni scommesse, scout e campetto. Senza scommesse l\'app resta per seguire partite, risultati e statistiche.',
      },
      {
        icon: '✉️',
        title: 'Segnala un problema, conferma del codice e freccia indietro',
        text: 'Dal menu e dal profilo si manda una segnalazione o un\'idea per email. In registrazione, con il codice giusto, l\'app chiede conferma della squadra. Nelle pagine interne c\'è una freccia per tornare indietro, utile nell\'app installata su iPhone.',
      },
    ],
  },
  {
    version: '2.4',
    date: '2026-11-10',
    title: 'Statistiche per fondamentale',
    items: [
      {
        icon: '🧮',
        title: 'Colonne raggruppate per fondamentale',
        text: 'Scout, referto, riepilogo e PDF hanno le stesse colonne: Attacco (punto, in campo, errore, murato, totale, % punto, efficienza), Battuta (ace, in campo, errore, totale; senza efficienza, che in battuta non serve), Muro e Altri errori.',
      },
      {
        icon: '➕',
        title: 'Totali e punti calcolati da soli',
        text: 'Si segnano solo le singole azioni: i totali di attacco e battuta e i punti (attacchi punto + ace + muri) si calcolano in automatico, anche nel referto a mano mentre scrivi.',
      },
      {
        icon: '📑',
        title: 'Riepilogo per fondamentale',
        text: 'Nel riepilogo si sceglie se vedere tutto o un fondamentale alla volta (Attacco, Battuta, Muro e altro), comodo sul telefono.',
      },
    ],
  },
  {
    version: '2.3',
    date: '2026-11-09',
    title: 'Efficienza, murate e giocate modificabili',
    items: [
      {
        icon: '✏️',
        title: 'Giocate modificabili fino al fischio d\'inizio',
        text: 'In Le mie giocate ognuno può cambiare la puntata o cancellare una giocata (e le multiple) finché la partita non comincia: i punti tornano indietro subito. All\'orario d\'inizio tutto si blocca.',
      },
      {
        icon: '🧱',
        title: 'Murate prese e azioni in gioco',
        text: 'Nello scout, tra i punti loro, c\'è «Murata presa» con chi ha attaccato. I nuovi pulsanti «Attacco in gioco» e «Battuta in gioco» contano i tentativi che non chiudono lo scambio, senza toccare il punteggio.',
      },
      {
        icon: '📐',
        title: 'Efficienza nel riepilogo e nel PDF',
        text: 'Per ogni giocatore: attacchi giocati, % di punti in attacco, efficienza in attacco (punti meno errori e murate, diviso gli attacchi) e in battuta. In rosso l\'efficienza sotto il 28% e la % in attacco sotto la soglia del ruolo: 50% opposto, 46% schiacciatori, 60% centrali.',
      },
      {
        icon: '📄',
        title: 'PDF anche durante la partita e referto completo',
        text: 'Il PDF si scarica appena la partita inizia, segnato come parziale finché non è finita. Nel referto a mano ci sono anche errori in attacco, murate prese, altri errori, attacchi e battute rimasti in gioco: si può calcolare l\'efficienza anche senza scout.',
      },
      {
        icon: '📱',
        title: 'Scout e statistiche comodi su iPhone',
        text: 'Con i nomi lunghi i giocatori in campo non escono più dallo schermo. Tutte le tabelle scorrono di lato col dito tenendo fermo il nome del giocatore; il tabellino dello scout mostra anche errori in attacco, murate prese, attacchi e battute in gioco.',
      },
      {
        icon: '🚀',
        title: 'Super multiple',
        text: 'Le multiple ora arrivano fino a 10 scommesse (prima 4): dalla quinta diventano «super multiple», con la quota totale che può arrivare a 500.',
      },
      {
        icon: '🏁',
        title: 'Conferma prima di chiudere la partita',
        text: 'Quando un punto farebbe vincere (o perdere) il terzo set, lo scout chiede conferma mostrando il risultato finale. Il quinto set resta ai 15. Il PDF si scarica anche dalla schermata dello scout, in alto a destra.',
      },
      {
        icon: '🧪',
        title: 'Partita di prova per lo scout',
        text: 'Da Partite e referti si crea una partita finta già iniziata per provare lo scout: niente scommesse, i compagni non la vedono e non entra nelle statistiche. Poi si elimina.',
      },
      {
        icon: '🔄',
        title: 'Più scout sulla stessa partita',
        text: 'Lo scout si aggiorna ogni 5 secondi: uno può iniziare e un altro continuare dal suo telefono da dove era arrivato.',
      },
    ],
  },
  {
    version: '2.2',
    date: '2026-11-09',
    title: 'Quote correggibili e regole per la cena',
    items: [
      {
        icon: '✏️',
        title: 'Correggere una quota anche a giornata aperta',
        text: 'Se una quota esce sballata, l\'admin la cambia dalla pagina della partita con il pulsante Quota, anche dopo la pubblicazione. Chi l\'aveva già giocata, anche dentro una multipla, riceve indietro la puntata e può rigiocarla alla quota nuova.',
      },
      {
        icon: '🍽️',
        title: 'Per vincere la cena bisogna giocare',
        text: 'Il primo premio va al primo in classifica tra chi ha fatto almeno 10 giocate e ha giocato in almeno metà delle giornate. Chi non ci arriva resta in classifica, ma sotto il nome vede cosa gli manca per entrare in corsa.',
      },
    ],
  },
  {
    version: '2.1',
    date: '2026-11-09',
    title: 'Obiettivi, regole più giuste e questa pagina',
    items: [
      {
        icon: '🏅',
        title: '20 obiettivi da sbloccare',
        text: 'Nel menu c\'è la nuova pagina Obiettivi: venti traguardi divisi in Facili, Medi, Difficili e Leggendari, ognuno con il suo colore e la barra di avanzamento. Quando qualcuno ne sblocca uno compare un popup con medaglia e coriandoli. In classifica, accanto ai nomi, i più rari che ognuno ha conquistato.',
      },
      {
        icon: '⚖️',
        title: 'Bonus di giornata solo a chi partecipa',
        text: 'I 100 punti di fine giornata vanno solo a chi ha fatto almeno una giocata, una multipla o il pronostico (che è gratis). Prima li prendevano tutti, e chi non giocava mai rischiava di vincere la cena senza aver mai scommesso.',
      },
      {
        icon: '🦄',
        title: '«Miracolo» più difficile',
        text: 'L\'obiettivo leggendario Miracolo ora chiede di vincere una giocata a quota 20 o più: la scommessa più improbabile in assoluto, o una multipla molto rischiosa.',
      },
      {
        icon: '📝',
        title: 'Sezione Novità per l\'admin',
        text: 'Questa pagina: ogni rilascio spiegato in breve, con un pallino nel menu quando c\'è qualcosa di nuovo da leggere.',
      },
      {
        icon: '🛠️',
        title: 'Rifiniture',
        text: 'In Utenti il conteggio delle giocate include le multiple; l\'intestazione del pronostico non va più a capo male; l\'app non resta più in attesa se il telefono non è pronto per le notifiche.',
      },
    ],
  },
  {
    version: '2.0',
    date: '2026-11-09',
    title: 'Notifiche, multiple, pronostici e statistiche',
    items: [
      { icon: '🔔', title: 'Notifiche sul telefono', text: 'Avviso quando apre una giornata, promemoria tre ore prima della chiusura solo per chi non ha ancora giocato, e a giornata chiusa il risultato personale con la posizione in classifica. Si attivano dal Profilo; su iPhone serve l\'app aggiunta alla schermata Home.' },
      { icon: '🧩', title: 'Multiple', text: 'Da 2 a 4 scommesse insieme, quote moltiplicate (fino a 100): si vince solo se escono tutte. Niente combinazioni scontate come «Vinciamo» con «Vinciamo 3-0».' },
      { icon: '🔮', title: 'Pronostico del risultato esatto', text: 'Gratis, si cambia fino all\'inizio: chi indovina il risultato in set prende 150 punti.' },
      { icon: '📊', title: 'La tua giornata', text: 'A partita chiusa ognuno vede quanto ha guadagnato, le giocate vinte, di quante posizioni è salito o sceso, il re della giornata e il colpo più fortunato.' },
      { icon: '📈', title: 'Classifica nel tempo e record', text: 'Grafico dell\'andamento dopo ogni giornata e record della lega: quota più alta vinta, vincita più grossa, giornata migliore.' },
      { icon: '👥', title: 'Classifiche della squadra e confronto', text: 'In Squadra: miglior marcatore, punti a set, ace, muri, meno errori; e il confronto fianco a fianco tra due giocatori.' },
      { icon: '📣', title: 'Messaggi per il gruppo', text: 'Nella pagina admin della partita, il testo pronto da mandare su WhatsApp: all\'apertura o con risultato, re della giornata e podio.' },
      { icon: '💾', title: 'Backup dall\'app', text: 'In Utenti il pulsante per scaricare una copia di tutto il database.' },
    ],
  },
  {
    version: '1.5',
    date: '2026-11-08',
    title: 'Riepiloghi, PDF e schede giocatore',
    items: [
      { icon: '📄', title: 'PDF della partita', text: 'A partita finita un PDF con tutte le statistiche dello scout, con link condivisibile anche a chi non ha l\'app.' },
      { icon: '🧮', title: 'Riepilogo completo', text: 'Punti fatti e subiti, come sono arrivati, errori in battuta, in attacco e altri errori, set per set; colonne del tabellino a scelta.' },
      { icon: '🧍', title: 'Scheda del giocatore', text: 'Toccando un giocatore in Squadra: partita per partita, medie, percentuali e grafico dei punti.' },
      { icon: '🗑️', title: 'Eliminare una partita', text: 'L\'admin può eliminare una partita inserita male anche se pubblicata o in corso: le giocate vengono rimborsate.' },
      { icon: '🏷️', title: 'FantaGazze', text: 'Nuovo nome e stemma della squadra come icona dell\'app.' },
    ],
  },
  {
    version: '1.4',
    date: '2026-11-08',
    title: 'Online per tutta la squadra',
    items: [
      { icon: '🌍', title: 'Online su PythonAnywhere', text: 'L\'app è raggiungibile da qualsiasi telefono con il link, gratis, sempre accesa, con HTTPS.' },
      { icon: '🔑', title: 'Codice squadra', text: 'Per registrarsi serve il codice GAZZEBULLS27: entrano solo i compagni.' },
      { icon: '🏆', title: 'Premi di fine girone', text: 'In classifica: cena al Ghigiu per il primo, paste all\'allenamento per l\'ultimo, con il conto alla rovescia al 31 gennaio.' },
      { icon: '🎨', title: 'Colori e loghi', text: 'Bordeaux e oro della squadra in tutta l\'app, stemma e logo del Ghigiu.' },
      { icon: '🎲', title: '30 scommesse per partita', text: 'Ogni giornata 30 scommesse, almeno una per ogni giocatore e per l\'allenatore; le quote si correggono da sole sugli esiti delle giornate precedenti.' },
    ],
  },
  {
    version: '1.3',
    date: '2026-11-08',
    title: 'Scout completo e allenatore',
    items: [
      { icon: '📋', title: 'Scout punto per punto', text: 'Ogni punto nostro o loro con chi e come, formazione a inizio set, cambi, timeout, cartellini (giallo, rosso, espulsione, squalifica). I set si chiudono da soli e i compagni vedono tutto in diretta.' },
      { icon: '🧑‍🏫', title: 'Allenatore', text: 'Nella rosa c\'è anche l\'allenatore, con scommesse su cambi, timeout e cartellini.' },
      { icon: '✍️', title: 'Rosa più semplice', text: 'Per ogni giocatore basta indicare ruolo e titolare presunto: il resto l\'app lo impara dalle partite. La rosa si può incollare tutta insieme.' },
    ],
  },
  {
    version: '1.0',
    date: '2026-11-08',
    title: 'Prima versione',
    items: [
      { icon: '🏐', title: 'Il fanta delle Gazze Bulls', text: 'Account con email e password, 1.000 punti gratuiti a testa, scommesse generate per ogni partita con le loro quote, classifica e pannello admin per partite, referto e chiusura della giornata.' },
      { icon: '📱', title: 'App sul telefono', text: 'Si installa dalla schermata Home su iPhone e Android, senza passare dagli store.' },
    ],
  },
]

export const LATEST = RELEASES[0].version

// ---- per tutti gli utenti: popup alla prima apertura dopo un aggiornamento ----
// le voci con admin: true le vede solo l'admin (nel popup); nella sezione Novità dell'admin ci sono tutte
const USER_KEY = 'fv_whatsnew_seen'
const num = (v) => v.split('.').map(Number).reduce((acc, n) => acc * 1000 + n, 0)
export function unseenForUsers(isAdmin) {
  let seen
  try {
    seen = localStorage.getItem(USER_KEY)
  } catch {
    return []
  }
  // mai visto il popup su questo telefono: solo l'ultima versione, non tutta la storia
  const list = seen ? RELEASES.filter((r) => num(r.version) > num(seen)) : RELEASES.slice(0, 1)
  return list
    .map((r) => ({ ...r, items: r.items.filter((it) => isAdmin || !it.admin) }))
    .filter((r) => r.items.length)
}
export function markSeenForUsers() {
  try {
    localStorage.setItem(USER_KEY, LATEST)
  } catch {
    /* ignora */
  }
}
const KEY = 'fv_changelog_seen'

export function hasUnread() {
  try {
    return localStorage.getItem(KEY) !== LATEST
  } catch {
    return false
  }
}

export function markRead() {
  try {
    localStorage.setItem(KEY, LATEST)
  } catch {
    /* ignora */
  }
}
