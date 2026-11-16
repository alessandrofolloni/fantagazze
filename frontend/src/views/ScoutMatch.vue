<template>
  <div class="page scout" :class="{ mirror }">
    <div class="row between top">
      <router-link to="/scout" class="muted small">← Scout</router-link>
      <div class="row top-right">
        <a v-if="s?.report_url" :href="s.report_url" target="_blank" rel="noopener" class="btn btn-yellow btn-small">📄 PDF</a>
        <button type="button" class="btn-light btn-small" title="Inverti il lato dei comandi" @click="toggleMirror">↔ Lato</button>
        <span class="sync small" :class="{ busy: outbox.length || offline }">{{ offline ? (outbox.length ? `Offline · ${outbox.length} da inviare` : 'Offline') : outbox.length ? 'Invio…' : 'Salvato' }}</span>
      </div>
    </div>
    <div v-if="offline || outbox.length" class="offline-bar">
      <b>📴 {{ offline ? 'Senza internet' : 'Invio in corso…' }}</b>
      <span class="small">{{ outbox.length ? `${outbox.length} ${outbox.length === 1 ? 'azione' : 'azioni'} da inviare: restano sul telefono e partono da sole appena torna la rete.` : 'Quando torna la rete tutto si aggiorna da solo.' }}</span>
      <span v-if="offline" class="small">Puoi continuare a scoutare tutto: formazioni, cambi, punti, timeout e cartellini restano sul telefono.</span>
      <button v-if="online && outbox.length && !flushing" type="button" class="btn-light btn-small" @click="flushOutbox">Invia ora</button>
    </div>
    <div v-if="outboxError" class="error">
      Un'azione non è stata accettata dal server: {{ outboxError }}
      <div class="row wrap" style="margin-top: 6px"><button type="button" class="btn-light btn-small" @click="dropFirst">Scarta e continua</button>
        <button type="button" class="btn-light btn-small" @click="flushOutbox">Riprova</button></div>
    </div>
    <div v-if="error" class="error">{{ error }}</div>
    <div v-if="!s" class="empty">{{ error ? '' : 'Caricamento…' }}</div>

    <template v-else>
      <div v-if="s.other_scorer" class="warn small">
        Anche <b>{{ s.other_scorer }}</b> sta scoutando questa partita. Potete passarvi lo scout quando volete (si riparte da dove era arrivato l'altro), ma non segnate lo stesso punto in due.
      </div>

      <!-- opzioni dello scout: chiuse di base, per non riempire lo schermo -->
      <details class="opts">
        <summary>⚙️ Opzioni: frecce {{ s.court_enabled ? (arrowsOn ? 'accese' : 'spente') : 'non attive' }} · punto loro {{ oppDetail ? 'con dettaglio' : 'veloce' }}</summary>
      <button v-if="s.court_enabled" type="button" class="court-chip" :class="{ off: !arrowsOn }" @click="toggleArrows">
        🏹 Frecce {{ arrowsOn ? 'accese: dopo attacchi e battute trascini la freccia' : 'spente: i punti si segnano senza freccia (tocca per riaccenderle)' }}
      </button>
      <router-link v-else-if="store.user?.is_admin" to="/admin/funzioni" class="court-chip off">🏐 Campetto spento · accendilo in Admin → Funzioni</router-link>

      <button v-if="!s.finished && s.has_lineup" type="button" class="court-chip" :class="{ off: !oppDetail }" @click="toggleOppDetail">
        👤 Punto loro {{ oppDetail ? 'con dettaglio (chi ha attaccato)' : 'veloce: un tocco, merito loro' }} · tocca per cambiare
      </button>

      </details>

      <div class="layout">
        <div class="main">
          <!-- Tabellone -->
          <section class="board card">
            <div class="row between small muted">
              <span>{{ s.finished ? 'Finale' : `Set ${s.current_set}` }}</span>
              <span>Set {{ s.sets_won }}-{{ s.sets_lost }}</span>
              <button v-if="logView.length" type="button" class="undo-mini" @click="undo">↶ Annulla</button>
            </div>
            <div class="score">
              <div class="side">
                <div class="team">{{ teamName }}</div>
                <div :key="`a${current[0]}`" class="big-num pop">{{ current[0] }}</div>
              </div>
              <div class="colon">:</div>
              <div class="side">
                <div class="team">{{ s.match.opponent.name }}</div>
                <div :key="`b${current[1]}`" class="big-num pop">{{ current[1] }}</div>
              </div>
            </div>
            <div v-if="!s.finished && s.has_lineup" class="counters small muted">
              <span>Timeout noi {{ s.set_timeouts }}/2 · loro {{ s.set_opp_timeouts }}/2</span><span>Cambi {{ s.set_subs }}/6</span>
              <span v-if="s.positions" class="serve-now">🏐 {{ s.serving === 'us' ? `batte ${nameOf(s.server)}` : s.opp_server != null ? `batte loro n. ${s.opp_server}` : 'battono loro' }}</span>
            </div>
            <div class="chips">
              <span v-for="(set, i) in s.sets" :key="i" class="chip"
                :class="{ live: !s.finished && i === s.sets.length - 1, w: isDone(i) && set[0] > set[1], l: isDone(i) && set[0] < set[1] }">
                {{ set[0] }}-{{ set[1] }}
              </span>
            </div>
          </section>

          <div v-if="s.finished" class="card done">
            <b>Partita finita {{ s.sets_won }}-{{ s.sets_lost }}.</b>
            <p class="small muted">Lo scout è completo. Se hai sbagliato qualcosa usa Annulla; poi l'admin controlla e chiude la giornata.</p>
            <a v-if="s.report_url" :href="s.report_url" target="_blank" rel="noopener" class="btn btn-light btn-block" style="margin-bottom: 8px">📄 Scarica il PDF con le statistiche</a>
            <router-link v-if="store.user?.is_admin" :to="`/admin/partite/${id}`" class="btn btn-yellow btn-block">Vai al referto e chiudi la giornata</router-link>
          </div>

          <!-- Formazione a inizio set -->
          <section v-else-if="!s.has_lineup" class="card">
            <h2 class="tight">Chi parte in campo nel set {{ s.current_set }}?</h2>
            <p class="small muted">Tocca i 6 giocatori in campo e il libero. Ho già proposto la formazione {{ s.current_set > 1 ? 'del set prima' : 'dei titolari' }}.</p>
            <div class="tiles">
              <button v-for="p in fieldPlayers" :key="p.id" type="button" class="tile"
                :class="{ on: lineup.court.includes(p.id) }" @click="toggleCourt(p.id)">
                <span class="n">{{ p.number ?? '–' }}</span><span class="nm">{{ p.name }}</span><span class="rl">{{ ROLES[p.role] }}</span>
              </button>
            </div>
            <template v-if="liberos.length">
              <div class="small muted label">Libero</div>
              <div class="tiles">
                <button v-for="p in liberos" :key="p.id" type="button" class="tile lib"
                  :class="{ on: lineup.libero.includes(p.id) }" @click="toggleLibero(p.id)">
                  <span class="n">{{ p.number ?? '–' }}</span><span class="nm">{{ p.name }}</span><span class="rl">Libero</span>
                </button>
              </div>
            </template>
            <!-- posizioni: con il palleggiatore e chi gli sta vicino l'app mette tutti al loro posto e segue il giro -->
            <div v-if="opt.scout_positions !== false && lineupReady && lineup.court.length === 6" class="positions">
              <label class="row check"><input v-model="lineup.positions" type="checkbox" />
                <span>Segna le posizioni: l'app segue rotazioni e battuta</span></label>
              <template v-if="lineup.positions">
                <template v-if="quick">
                  <div class="small muted label">{{ nameOf(quick.setter) }} (palleggiatore) parte in</div>
                  <div class="seg">
                    <button v-for="n in 6" :key="n" type="button" :class="{ on: lineup.setterPos === n }" @click="lineup.setterPos = n; syncOrder(true)">P{{ n }}</button>
                  </div>
                  <div class="small muted label">Banda vicino al palleggiatore</div>
                  <div class="seg">
                    <button v-for="id in quick.oh" :key="id" type="button" :class="{ on: lineup.nearOH === id }" @click="lineup.nearOH = id; syncOrder(true)">{{ nameOf(id) }}</button>
                  </div>
                  <div class="small muted label">Centrale vicino al palleggiatore</div>
                  <div class="seg">
                    <button v-for="id in quick.mb" :key="id" type="button" :class="{ on: lineup.nearMB === id }" @click="lineup.nearMB = id; syncOrder(true)">{{ nameOf(id) }}</button>
                  </div>
                </template>
                <div class="small muted label">In campo, rete in alto. Se qualcuno non è al suo posto, tocca due giocatori per scambiarli.</div>
                <div class="rot-grid">
                  <button v-for="c in rotCells" :key="c.i" type="button" class="rot-cell" :class="{ sel: swapSel === c.i }" @click="swapTap(c.i)">
                    <span class="pos">P{{ c.i + 1 }}</span><span class="n">{{ byId[lineup.order[c.i]]?.number ?? '–' }}</span>
                    <span class="nm">{{ nameOf(lineup.order[c.i]) }}</span>
                  </button>
                </div>
                <div class="small muted label">Chi batte per primo nel set?</div>
                <div class="seg">
                  <button type="button" :class="{ on: lineup.serve === 'us' }" @click="lineup.serve = 'us'">🏐 Noi</button>
                  <button type="button" :class="{ on: lineup.serve === 'them' }" @click="lineup.serve = 'them'">Loro</button>
                </div>
              </template>
            </div>
            <button class="btn-block big-btn" :disabled="!lineupReady || (positionsOn && !lineup.serve)" @click="startSet">
              {{ !lineupReady ? `Scegli ancora ${needed - lineup.court.length}` : positionsOn && !lineup.serve ? 'Chi batte per primo?' : `Inizia il set ${s.current_set}` }}
            </button>
          </section>

          <!-- Punto per punto -->
          <template v-else>
            <div class="point-btns">
              <button class="pt us" @click="open('us')">+1 {{ teamShort }}</button>
              <button class="pt them" @click="theirPoint">+1 Loro<small>merito loro</small></button>
            </div>
            <!-- i due casi più frequenti a un tocco: il loro errore (punto nostro) e il nostro errore (punto loro) -->
            <div class="quick-btns">
              <button class="qk us" @click="point('point_us', 'opp_error')">Errore loro<small>+1 {{ teamShort }}</small></button>
              <button class="qk them" @click="open('them')">Errore nostro<small>+1 Loro · chi?</small></button>
            </div>
            <!-- inizio scambio: battuta nostra (chi batte lo sa l'app) -->
            <div v-if="s.server && !s.serve_marked" class="card start-bar">
              <div class="row between"><b>🏐 Battuta di {{ nameOf(s.server) }}</b>
                <span v-if="!opt.scout_quality" class="small muted">in campo: si conta da sola</span></div>
              <div class="q-btns" :class="{ wide: opt.scout_quality }">
                <button class="q ok" @click="serveOutcome('ace')">Ace</button>
                <template v-if="opt.scout_quality">
                  <button class="q" title="Ricezione loro sbagliata, la palla torna" @click="serveOutcome('++')">++ torna</button>
                  <button class="q" @click="serveOutcome('+')">+</button>
                  <button class="q" @click="serveOutcome('-')">−</button>
                </template>
                <button class="q ko" @click="serveOutcome('err')">Errore</button>
              </div>
            </div>
            <!-- inizio scambio: ricezione nostra (battono loro) -->
            <div v-else-if="opt.scout_rec && receiving && !recDone" class="card start-bar">
              <div class="row between"><b>📥 Ricezione</b>
                <span class="small muted">{{ s.opp_server != null ? `batte n. ${s.opp_server}` : 'chi riceve?' }}</span></div>
              <div v-for="p in receivers" :key="p.id" class="rec-row">
                <span class="nm"><b>{{ p.number ?? '–' }}</b> {{ p.name }}</span>
                <button class="q" @click="touch('reception', p.id, '++')">++</button>
                <button class="q" @click="touch('reception', p.id, '+')">+</button>
                <button class="q" @click="touch('reception', p.id, '-')">−</button>
                <button class="q ko" title="Ace loro" @click="point('point_them', 'rec_error', p.id)">Err</button>
              </div>
            </div>

            <!-- durante lo scambio: azioni senza punto (attacco in campo, difesa, battuta se non la segue l'app) -->
            <div v-if="rallyButtons.length" class="rally-btns" :style="{ gridTemplateColumns: `repeat(${rallyButtons.length}, minmax(0, 1fr))` }">
              <button v-for="b in rallyButtons" :key="b.key" class="btn-light" @click="b.go()">{{ b.label }}</button>
            </div>

            <section class="card">
              <div class="actions-row">
                  <button class="btn-light btn-small" :disabled="s.set_timeouts >= 2 && s.set_opp_timeouts >= 2" @click="open('timeout')">⏱ Timeout</button>
                  <button class="btn-light btn-small" :disabled="s.set_subs >= 6" @click="open('sub')">⇄ Cambio</button>
                  <button class="btn-light btn-small" @click="open('card')">🟨🟥 Cartellino</button>
              </div>
              <b>In campo</b>
              <div class="court">
                <div v-for="c in courtCells" :key="c.p.id" class="court-p" :class="{ serving: c.p.id === s.server }">
                  <span v-if="c.pos" class="pos">P{{ c.pos }}{{ c.p.id === s.server ? ' 🏐' : '' }}</span>
                  <span class="n">{{ c.p.number ?? '–' }}</span>
                  <span class="nm">{{ c.p.name }}</span>
                  <span class="pts">{{ c.p.stat.points }} pt</span>
                </div>
              </div>
              <div v-if="liberoOnCourt.length" class="small muted">Libero: {{ liberoOnCourt.map((p) => p.name).join(', ') }}</div>
            </section>
            <section v-if="opt.scout_opp" class="card row between">
              <div class="grow">
                <b>Formazione loro</b>
                <div class="small muted">
                  <template v-if="s.opp_positions">{{ s.opp_court.map((n, i) => `P${i + 1} ${n}`).join(' · ') }}</template>
                  <template v-else>{{ s.opp_court.length ? `In campo: ${s.opp_court.join(' · ')}` : 'Facoltativa: i numeri in campo, per segnare chi attacca' }}</template>
                </div>
              </div>
              <button class="btn-light btn-small" @click="openOppLineup">{{ s.opp_court.length ? 'Cambia' : 'Inserisci' }}</button>
            </section>
          </template>

          <button class="btn-light btn-block undo" :disabled="!logView.length" @click="undo">
            ↶ Annulla{{ logView.length ? `: ${logView[0].text}` : '' }}
          </button>
        </div>

        <aside class="side-col">
          <section class="card">
            <b>Ultime azioni</b>
            <ol class="log small">
              <li v-for="e in logView" :key="e.id">{{ e.text }}</li>
              <li v-if="!logView.length" class="muted">Ancora niente</li>
            </ol>
          </section>
          <section class="card">
            <b>Tabellino</b> <span class="small muted">· scorri di lato per tutte le colonne</span>
            <div class="table-wrap">
            <table class="small">
              <thead>
                <tr class="groups">
                  <th /><th />
                  <th v-for="g in STAT_GROUPS" :key="g.label" :colspan="g.cols.length" class="grp">{{ g.label }}</th>
                </tr>
                <tr>
                  <th>Giocatore</th><th class="num calc">Punti</th>
                  <template v-for="g in STAT_GROUPS" :key="g.label">
                    <th v-for="(c, i) in g.cols" :key="c.key" class="num" :class="{ calc: c.sum, first: i === 0 }" :title="c.label">{{ c.short }}</th>
                  </template>
                </tr>
              </thead>
              <tbody>
                <tr v-for="p in statRows" :key="p.id">
                  <td>{{ p.name }}<span v-if="p.stat.yellow_card"> 🟨</span><span v-if="p.stat.red_card"> 🟥</span></td>
                  <td class="num calc">{{ p.stat.points }}</td>
                  <template v-for="g in STAT_GROUPS" :key="g.label">
                    <td v-for="(c, i) in g.cols" :key="c.key" class="num" :class="{ calc: c.sum, first: i === 0, bad: c.bad && p.row[c.key] }">{{ cellValue(p.row, c) }}</td>
                  </template>
                </tr>
              </tbody>
            </table>
            </div>
            <div class="small team-line">
              <span>Squadra: fatti <b>{{ s.totals.us }}</b> · subiti <b>{{ s.totals.them }}</b></span>
              <span>{{ s.coach ? `Coach ${s.coach}` : 'Allenatore' }}: timeout <b>{{ s.timeouts }}</b> · cambi <b>{{ s.subs }}</b></span>
            </div>
          </section>
        </aside>
      </div>
    </template>

    <!-- Scelta rapida dopo un tocco -->
    <div v-if="sheet" class="overlay" @click.self="sheet = null">
      <div class="sheet">
        <template v-if="sheet === 'us'">
          <h2 class="tight">Punto {{ teamShort }}: come?</h2>
          <div class="seg">
            <button v-for="(l, k) in usActions" :key="k" :class="{ on: action === k }" @click="pickUsAction(k)">{{ l }}</button>
          </div>
          <p class="small muted">Tocca chi ha fatto {{ (usActions[action] || 'il punto').toLowerCase() }}:</p>
          <div class="tiles">
            <button v-for="p in serverFirst(onCourtNoLibero, action === 'ace')" :key="p.id" class="tile" :class="{ serving: p.id === s.server }" @click="point('point_us', action, p.id)">
              <span class="n">{{ p.id === s.server ? '🏐 ' : '' }}{{ p.number ?? '–' }}</span><span class="nm">{{ p.name }}</span>
            </button>
          </div>
          <div class="row wrap end">
            <button class="btn-light" @click="point('point_us', 'opp_error')">Errore loro</button>
            <button class="btn-light" @click="point('point_us', 'unknown')">Non so</button>
          </div>
        </template>

        <template v-else-if="sheet === 'them'">
          <h2 class="tight">Errore nostro: che errore?</h2>
          <button v-if="oppDetail" class="btn-block big-btn them-bg" @click="s.court_enabled ? (sheet = 'opp') : point('point_them', 'opp_point')">Punto loro (attacco, ace…)</button>
          <p class="small muted">Se ci hanno murato scegli <b>Murata presa</b> e chi ha attaccato.</p>
          <div class="seg">
            <button v-for="(l, k) in themErrors" :key="k" :class="{ on: action === k }" @click="action = k">{{ l }}</button>
          </div>
          <button v-if="action === 'serve_error' && s.server" class="btn-block big-btn" @click="point('point_them', 'serve_error', s.server)">
            🏐 Battuta sbagliata di {{ nameOf(s.server) }} (in P1)
          </button>
          <p class="small muted">Nostro errore: chi l'ha fatto?</p>
          <div class="tiles">
            <button v-for="p in serverFirst(onCourt, action === 'serve_error')" :key="p.id" class="tile" :class="{ serving: p.id === s.server }" @click="point('point_them', action, p.id)">
              <span class="n">{{ p.id === s.server ? '🏐 ' : '' }}{{ p.number ?? '–' }}</span><span class="nm">{{ p.name }}</span>
            </button>
          </div>
          <div class="row wrap end">
            <button v-if="!['serve_error', 'blocked'].includes(action)" class="btn-light" @click="point('point_them', action)">Non so chi</button>
            <button class="btn-light" @click="point('point_them', 'unknown')">Non so</button>
          </div>
        </template>

        <template v-else-if="sheet === 'confirm-end'">
          <h2 class="tight">🏁 Questo punto chiude la partita</h2>
          <p>
            Il {{ s.current_set }}° set finisce <b>{{ endPreview.score }}</b> e
            <b>{{ endPreview.won ? 'vinciamo' : 'perdiamo' }} la partita {{ endPreview.sets }}</b>.
          </p>
          <p class="small muted">Dopo la conferma lo scout è chiuso: si corregge solo con Annulla.</p>
          <button class="btn-block big-btn" :class="endPreview.won ? '' : 'them-bg'" @click="confirmEnd">Sì, chiudi la partita</button>
        </template>

        <template v-else-if="sheet === 'opp'">
          <h2 class="tight">Punto loro: chi l'ha fatto?</h2>
          <p class="small muted">Il numero di maglia di chi ha attaccato. Poi, se vuoi, la direzione sul campetto.</p>
          <div class="tiles">
            <button v-for="n in s.opp_court" :key="n" class="tile" @click="point('point_them', 'opp_point', null, { opp_number: n })">
              <span class="n">{{ n }}</span>
            </button>
          </div>
          <form class="row" @submit.prevent="oppOther !== '' && point('point_them', 'opp_point', null, { opp_number: Number(oppOther) })">
            <input v-model="oppOther" type="number" min="0" max="99" placeholder="Altro numero" class="grow" />
            <button class="btn-light" :disabled="oppOther === ''">OK</button>
          </form>
          <div class="row wrap end">
            <button class="btn-light" @click="point('point_them', 'opp_point', null, { opp_number: null })">Non so il numero</button>
            <button class="btn-light" @click="finalize({ kind: 'point_them', detail: 'opp_point', player_id: null })">Non era un attacco</button>
          </div>
        </template>

        <template v-else-if="sheet === 'court'">
          <h2 class="tight">{{ courtIsServe ? 'Battuta' : 'Attacco' }}: da dove a dove?</h2>
          <p class="small muted">
            Trascina col dito dal punto {{ courtIsServe ? 'da cui ha battuto (dietro la linea di fondo, sotto)' : 'da cui parte l\'attacco (sotto)' }}
            a dove arriva la palla (sopra, anche fuori se era fuori). La lunghezza della freccia conta. Se non l'hai visto, salta.
          </p>
          <CourtMap picking :top-label="courtBody?.detail === 'opp_point' ? teamShort : 'Loro'"
            :bottom-label="courtBody?.detail === 'opp_point' ? 'Loro' : teamShort" @pick="courtPick" />
          <button class="btn-light btn-block" style="margin-top: 10px" @click="finalize({ ...courtBody, with_court: true })">Salta la freccia</button>
        </template>

        <template v-else-if="sheet === 'opp-lineup'">
          <h2 class="tight">Formazione loro</h2>
          <template v-if="oppByPos">
            <p class="small muted">I numeri di maglia per posizione, come la loro formazione a inizio set: l'app segue la loro rotazione e sa chi batte.</p>
            <div class="opp-grid">
              <label v-for="i in OPP_LAYOUT" :key="i" class="opp-cell"><span>P{{ i + 1 }}</span>
                <input v-model="oppNumbers[i]" type="number" min="0" max="99" inputmode="numeric" /></label>
            </div>
            <p class="small muted">Rete in alto: P4 P3 P2 davanti, P5 P6 P1 dietro (P1 batte).</p>
          </template>
          <template v-else>
            <p class="small muted">Solo i numeri di maglia dei 6 in campo, in qualsiasi ordine. Lascia vuoto chi non sai.</p>
            <div class="opp-inputs">
              <input v-for="(_, i) in oppNumbers" :key="i" v-model="oppNumbers[i]" type="number" min="0" max="99" inputmode="numeric" />
            </div>
          </template>
          <button class="btn-block big-btn" @click="saveOppLineup">Salva</button>
        </template>

        <template v-else-if="sheet === 'defense'">
          <h2 class="tight">🛡 Difesa: chi e come?</h2>
          <p class="small muted">Un tocco: qualità della difesa del giocatore. Se il pallone cade, usa «+1 Loro → Difesa mancata».</p>
          <div v-for="p in [...onCourt, ...liberoOnCourt].sort(byNumber)" :key="p.id" class="rec-row">
            <span class="nm"><b>{{ p.number ?? '–' }}</b> {{ p.name }}</span>
            <button class="q" @click="touch('defense', p.id, '++')">++</button>
            <button class="q" @click="touch('defense', p.id, '+')">+</button>
            <button class="q" @click="touch('defense', p.id, '-')">−</button>
          </div>
        </template>

        <template v-else-if="sheet === 'reception'">
          <h2 class="tight">📥 Ricezione: chi e come?</h2>
          <p class="small muted">Un tocco. «Err» è l'ace loro: segna il punto agli avversari.</p>
          <div v-for="p in receivers" :key="p.id" class="rec-row">
            <span class="nm"><b>{{ p.number ?? '–' }}</b> {{ p.name }}</span>
            <button class="q" @click="touch('reception', p.id, '++')">++</button>
            <button class="q" @click="touch('reception', p.id, '+')">+</button>
            <button class="q" @click="touch('reception', p.id, '-')">−</button>
            <button class="q ko" @click="point('point_them', 'rec_error', p.id)">Err</button>
          </div>
        </template>

        <template v-else-if="sheet === 'rally'">
          <h2 class="tight">{{ action === 'attack' ? 'Attacco rimasto in campo' : 'Battuta rimasta in campo' }}: di chi?</h2>
          <div v-if="opt.scout_quality" class="seg">
            <button v-for="(l, k) in (action === 'attack' ? ATTACK_Q : SERVE_Q)" :key="k" :class="{ on: rallyQ === k }" @click="rallyQ = k">{{ l }}</button>
          </div>
          <p class="small muted">
            Non cambia il punteggio: serve a sapere quanti {{ action === 'attack' ? 'attacchi' : 'servizi' }} ha fatto ognuno, per l'efficienza nel riepilogo.
            Punti, errori {{ action === 'attack' ? 'e murate prese' : '' }} si segnano già con +1.
          </p>
          <div class="tiles">
            <button v-for="p in serverFirst(onCourtNoLibero, action === 'serve')" :key="p.id" class="tile" :class="{ serving: p.id === s.server }" @click="rally(p.id)">
              <span class="n">{{ p.id === s.server ? '🏐 ' : '' }}{{ p.number ?? '–' }}</span><span class="nm">{{ p.name }}</span>
            </button>
          </div>
        </template>

        <template v-else-if="sheet === 'sub'">
          <h2 class="tight">{{ subOut ? `Esce ${nameOf(subOut)}: chi entra?` : 'Cambio: chi esce?' }}</h2>
          <div class="tiles">
            <template v-if="!subOut">
              <button v-for="p in onCourtNoLibero" :key="p.id" class="tile" @click="subOut = p.id">
                <span class="n">{{ p.number ?? '–' }}</span><span class="nm">{{ p.name }}</span>
              </button>
            </template>
            <template v-else>
              <button v-for="p in serverFirst(bench)" :key="p.id" class="tile" @click="doSub(p.id)">
                <span class="n">{{ p.number ?? '–' }}</span><span class="nm">{{ p.name }}</span><span class="rl">{{ ROLES[p.role] }}</span>
              </button>
              <p v-if="!bench.length" class="small muted">Nessuno in panchina</p>
            </template>
          </div>
        </template>

        <template v-else-if="sheet === 'card'">
          <h2 class="tight">Cartellino: quale?</h2>
          <div class="seg cards">
            <button v-for="(c, k) in CARD_TYPES" :key="k" :class="{ on: card === k }" @click="card = k">
              <span>{{ c.icon }}</span>{{ c.label }}
            </button>
          </div>
          <p class="small muted">{{ CARD_TYPES[card].hint }} Tocca a chi:</p>
          <div class="tiles">
            <button v-for="p in s.players" :key="p.id" class="tile" @click="giveCard(p.id)">
              <span class="n">{{ p.role === 'A' ? 'All.' : p.number ?? '–' }}</span><span class="nm">{{ p.name }}</span>
            </button>
          </div>
        </template>

        <template v-else-if="sheet === 'timeout'">
          <h2 class="tight">Timeout: chi l'ha chiamato?</h2>
          <template v-if="!timeoutByPlayer">
            <div class="stack">
              <button class="btn-block big-btn" :disabled="s.set_timeouts >= 2" @click="callTimeout('coach')">
                Il nostro allenatore{{ s.coach ? ` (${s.coach})` : '' }}
              </button>
              <button class="btn-block btn-light" :disabled="s.set_timeouts >= 2" @click="timeoutByPlayer = true">
                Un nostro giocatore (capitano)
              </button>
              <button class="btn-block them-bg" :disabled="s.set_opp_timeouts >= 2" @click="callTimeout('them')">
                Gli avversari
              </button>
            </div>
            <p class="small muted">In questo set: noi {{ s.set_timeouts }}/2, loro {{ s.set_opp_timeouts }}/2. Le scommesse sul coach contano solo i timeout chiamati dall'allenatore.</p>
          </template>
          <div v-else class="tiles">
            <button v-for="p in serverFirst(onCourt)" :key="p.id" class="tile" @click="callTimeout('player', p.id)">
              <span class="n">{{ p.number ?? '–' }}</span><span class="nm">{{ p.name }}</span>
            </button>
          </div>
        </template>

        <button class="btn-light btn-block" style="margin-top: 12px" @click="sheet = null">{{ sheet === 'confirm-end' ? 'No, torna indietro' : sheet === 'court' ? 'Annulla, non segnare il punto' : 'Chiudi' }}</button>
      </div>
    </div>
    <Transition name="toast">
      <div v-if="toast" class="toast" role="status" @click="toast = ''">{{ toast }}</div>
    </Transition>
  </div>
</template>

<script setup>
import { computed, onMounted, onUnmounted, reactive, ref, watch } from 'vue'
import { api, ROLES, store } from '../api'
import { attackOf, cellValue, STAT_GROUPS } from '../statColumns'
import CourtMap from '../components/CourtMap.vue'
import { buildView, describe, makeEvent, ScoutError } from '../scoutEngine'


const props = defineProps({ id: String })
const s = ref(null)
const error = ref('')
const sheet = ref(null)
const action = ref('attack')
const subOut = ref(null)
// posizioni: order = giocatori da P1 a P6; setterPos/nearOH/nearMB servono a metterli in ordine in un tocco
const lineup = reactive({ court: [], libero: [], positions: false, order: [], serve: null, setterPos: 1, nearOH: null, nearMB: null })
const swapSel = ref(null)
const courtBody = ref(null)
const oppOther = ref('')
const oppNumbers = reactive(['', '', '', '', '', ''])

const CARD_TYPES = {
  yellow: { icon: '🟨', label: 'Giallo', hint: 'Avvertimento, nessuna penalità.' },
  red: { icon: '🟥', label: 'Rosso', hint: 'Penalità: segno io il punto agli avversari.' },
  expulsion: { icon: '🟨🟥', label: 'Espulsione', hint: 'Giallo e rosso insieme: fuori per il resto del set (poi segna il cambio).' },
  disqualification: { icon: '🟨|🟥', label: 'Squalifica', hint: 'Giallo e rosso separati: fuori per tutta la partita (poi segna il cambio).' },
}
const card = ref('yellow')
// preferenze che restano sul telefono dello scout: lato dei comandi e dettaglio dei punti loro
const readFlag = (key, fallback) => {
  try {
    const v = localStorage.getItem(key)
    return v === null ? fallback : v === '1'
  } catch {
    return fallback
  }
}
const saveFlag = (key, value) => {
  try {
    localStorage.setItem(key, value ? '1' : '0')
  } catch {
    /* il telefono non salva: vale per questa partita */
  }
}
const mirror = ref(readFlag('fv_scout_side', false))
const oppDetail = ref(readFlag('fv_scout_oppdetail', false))
const toggleMirror = () => saveFlag('fv_scout_side', (mirror.value = !mirror.value))
const toggleOppDetail = () => saveFlag('fv_scout_oppdetail', (oppDetail.value = !oppDetail.value))
// +1 Loro: un tocco e basta (merito loro), senza chiedere chi ha attaccato né la freccia
function theirPoint() {
  if (oppDetail.value) return open('them')
  finalize({ kind: 'point_them', detail: 'opp_point', player_id: null })
}
const timeoutByPlayer = ref(false)
const US_ACTIONS = { attack: 'Attacco', ace: 'Ace', block: 'Muro' }
const THEM_ERRORS = { serve_error: 'Battuta sbagliata', attack_error: 'Attacco sbagliato', blocked: 'Murata presa', other_error: 'Altro errore' }
const ATTACK_Q = { '+': 'Attacco +', '-': 'Attacco −', cov: 'Murato, coperto' }
const SERVE_Q = { '++': '++ torna', '+': '+', '-': '−' }
const OPP_LAYOUT = [3, 2, 1, 4, 5, 0] // a schermo come in campo: P4 P3 P2 / P5 P6 P1
const opt = computed(() => s.value?.options || {})
// chi batte: se si seguono le posizioni lo sa l'app, e si nascondono le azioni impossibili
const receiving = computed(() => s.value?.positions && s.value.serving === 'them')
const usActions = computed(() => {
  const out = { ...US_ACTIONS }
  if (receiving.value) delete out.ace // battono loro: niente ace nostro
  return out
})
const themErrors = computed(() => {
  const out = { ...THEM_ERRORS }
  if (receiving.value) delete out.serve_error // battono loro: niente battuta sbagliata nostra
  if (opt.value.scout_rec && receiving.value) out.rec_error = 'Ace loro (ricezione)'
  if (opt.value.scout_def) out.def_error = 'Difesa mancata'
  return out
})
// ricezione: chi può ricevere (in campo più il libero, senza il palleggiatore se si seguono le posizioni)
const receivers = computed(() => [...onCourt.value.filter((p) => p.role !== 'P'), ...liberoOnCourt.value].sort(byNumber))
// ricezione già segnata in questo scambio: la barra sparisce fino al punto dopo
const recDone = ref(false)
const scoreKey = computed(() => (s.value ? `${s.value.current_set}:${(s.value.sets.at(-1) || []).join('-')}` : ''))
watch(scoreKey, () => (recDone.value = false))
const rallyQ = ref('+')
const oppByPos = computed(() => opt.value.scout_opp && s.value?.positions)
const rallyButtons = computed(() => {
  const list = []
  if (opt.value.scout_rally || opt.value.scout_quality) list.push({ key: 'att', label: '🏐 Attacco in campo', go: () => openRally('attack') })
  if (opt.value.scout_def) list.push({ key: 'def', label: '🛡 Difesa', go: () => (sheet.value = 'defense') })
  // battuta in campo: solo se l'app non sa chi batte (senza posizioni)
  if ((opt.value.scout_rally || opt.value.scout_quality) && !s.value?.positions) list.push({ key: 'srv', label: '🎯 Battuta in campo', go: () => openRally('serve') })
  if (opt.value.scout_rec && !s.value?.positions) list.push({ key: 'rec', label: '📥 Ricezione', go: () => (sheet.value = 'reception') })
  return list
})

const teamName = computed(() => store.rules?.team_name || 'Noi')
const teamShort = computed(() => (teamName.value.length > 10 ? 'Noi' : teamName.value))
const byId = computed(() => Object.fromEntries((s.value?.players || []).map((p) => [p.id, p])))
const nameOf = (id) => byId.value[id]?.name || ''
const current = computed(() => {
  const sets = s.value?.sets || []
  if (s.value?.finished) return [s.value.sets_won, s.value.sets_lost]
  return sets[sets.length - 1] || [0, 0]
})
const isDone = (i) => s.value.finished || i < s.value.sets.length - 1

const fieldPlayers = computed(() => s.value.players.filter((p) => !['L', 'A'].includes(p.role)))
const liberos = computed(() => s.value.players.filter((p) => p.role === 'L'))
const needed = computed(() => Math.min(6, fieldPlayers.value.length))
const lineupReady = computed(() => lineup.court.length === needed.value)
const onCourt = computed(() => (s.value?.court || []).map((id) => byId.value[id]).filter(Boolean))
const onCourtNoLibero = computed(() => onCourt.value)
// in campo come sul campo: rete in alto, prima linea P4 P3 P2, seconda P5 P6 P1
const LAYOUT = [3, 2, 1, 4, 5, 0]
const courtCells = computed(() =>
  s.value.positions && onCourt.value.length === 6
    ? LAYOUT.map((i) => ({ p: onCourt.value[i], pos: i + 1 }))
    : onCourt.value.map((p) => ({ p })),
)
const rotCells = computed(() => LAYOUT.map((i) => ({ i })))
const positionsOn = computed(() => opt.value.scout_positions !== false && lineup.positions && lineup.court.length === 6)
// chi batte per primo nella lista quando conta (ace, battuta sbagliata o in campo)
// i nomi stanno sempre nello stesso posto (per numero di maglia), anche quando i giocatori ruotano: chi batte si riconosce dal 🏐
const byNumber = (a, b) => (a.number ?? 999) - (b.number ?? 999) || (a.name || '').localeCompare(b.name || '')
const serverFirst = (list) => [...list].sort(byNumber)

// sistema 5-1 (1 palleggiatore, 1 opposto, 2 bande, 2 centrali): basta dire dove parte il palleggiatore
// e quale banda e quale centrale gli stanno vicino; nel giro: P, banda vicina, centrale lontano, opposto,
// banda lontana, centrale vicino
const quick = computed(() => {
  const ps = lineup.court.map((id) => byId.value[id]).filter(Boolean)
  const of = (r) => ps.filter((p) => p.role === r).map((p) => p.id)
  const [setter, opp, oh, mb] = [of('P'), of('O'), of('S'), of('C')]
  if (setter.length !== 1 || opp.length !== 1 || oh.length !== 2 || mb.length !== 2) return null
  return { setter: setter[0], opp: opp[0], oh, mb }
})
function syncOrder(force = false) {
  const q = quick.value
  if (q) {
    if (!q.oh.includes(lineup.nearOH)) lineup.nearOH = q.oh[0]
    if (!q.mb.includes(lineup.nearMB)) lineup.nearMB = q.mb[0]
    const same = lineup.order.length === 6 && lineup.order.every((id) => lineup.court.includes(id))
    if (same && !force) return
    const farOH = q.oh.find((id) => id !== lineup.nearOH)
    const farMB = q.mb.find((id) => id !== lineup.nearMB)
    const ring = [q.setter, lineup.nearOH, farMB, q.opp, farOH, lineup.nearMB]
    const order = Array(6)
    ring.forEach((id, k) => (order[(lineup.setterPos - 1 + k) % 6] = id))
    lineup.order = order
  } else {
    // altri sistemi: tengo l'ordine che c'era e aggiungo i nuovi; poi si sistema scambiando
    const kept = lineup.order.filter((id) => lineup.court.includes(id))
    lineup.order = [...kept, ...lineup.court.filter((id) => !kept.includes(id))]
  }
}
function swapTap(i) {
  if (swapSel.value === null) swapSel.value = i
  else {
    const o = [...lineup.order]
    ;[o[swapSel.value], o[i]] = [o[i], o[swapSel.value]]
    lineup.order = o
    swapSel.value = null
  }
}
const liberoOnCourt = computed(() => (s.value?.libero || []).map((id) => byId.value[id]).filter(Boolean))
const bench = computed(() =>
  s.value.players.filter((p) => !['L', 'A'].includes(p.role) && !s.value.court.includes(p.id) && !s.value.libero.includes(p.id)),
)
const statRows = computed(() =>
  [...(s.value?.players || [])]
    .filter((p) => p.role !== 'A' && (p.sets_played || p.stat.points))
    .sort((a, b) => b.stat.points - a.stat.points)
    .map((p) => ({ ...p, row: { ...p.stat, attack: attackOf(p.stat) } })),
)

let lastSuggested = null
// ---- tutto sul telefono: la partita si ricalcola qui, la copia ufficiale è sul server e si aggiorna quando c'è rete ----
const online = ref(typeof navigator === 'undefined' ? true : navigator.onLine)
const netDown = ref(false) // l'ultima richiesta non è arrivata
const offline = computed(() => !online.value || netDown.value)
const PACK_KEY = `fv_scout_pack_${props.id}`
const OUTBOX_KEY = `fv_scout_outbox_${props.id}`
const readJson = (key, fallback) => {
  try {
    return JSON.parse(localStorage.getItem(key)) ?? fallback
  } catch {
    return fallback
  }
}
const writeJson = (key, value) => {
  try {
    localStorage.setItem(key, JSON.stringify(value))
  } catch {
    /* memoria piena: pazienza */
  }
}
const pack = ref(readJson(PACK_KEY, null)) // ultima copia del server: partita, rosa, impostazioni ed eventi già registrati
const outbox = ref(readJson(OUTBOX_KEY, [])) // azioni fatte sul telefono e non ancora arrivate: {cid, op: 'event'|'undo', body, ev, text}
watch(outbox, (v) => writeJson(OUTBOX_KEY, v), { deep: true })
const outboxError = ref('')
const flushing = ref(false)
const newId = () => (globalThis.crypto?.randomUUID ? crypto.randomUUID() : `${Date.now()}-${Math.random().toString(16).slice(2)}`)
const flagsOf = () => ({ court: !!pack.value?.court_enabled, positions: pack.value?.options?.scout_positions !== false })
const rosterMap = () => Object.fromEntries((pack.value?.players || []).map((p) => [p.id, { role: p.role }]))
const namesMap = () => Object.fromEntries((pack.value?.players || []).map((p) => [p.id, p.name]))
// eventi del server + azioni ancora sul telefono, nell'ordine dei tocchi
function localEvents() {
  const list = [...(pack.value?.events || [])]
  for (const item of outbox.value) {
    if (item.op === 'undo') list.pop()
    else if (item.ev) list.push({ ...item.ev, local: true })
  }
  return list
}
// azioni salvate dalla versione precedente (senza evento calcolato): le ricostruisco una a una
function upgradeOutbox() {
  const old = outbox.value
  outbox.value = []
  for (const item of old) {
    if (item.op) {
      outbox.value.push(item)
      continue
    }
    try {
      const ev = makeEvent(localEvents(), item.body, rosterMap(), item.cid, flagsOf())
      outbox.value.push({ cid: item.cid, op: 'event', body: item.body, ev, text: item.text })
    } catch {
      /* non si può più applicare: la scarto */
    }
  }
}
function showView() {
  if (!pack.value) return
  const data = buildView(pack.value, localEvents())
  s.value = data
  if (!data.has_lineup) {
    const sug = data.suggested_lineup
    const key = `${data.current_set}:${JSON.stringify(sug)}`
    if (key === lastSuggested) return // non tocco quello che lo scout sta scegliendo
    lastSuggested = key
    lineup.court = [...(sug.court || [])].filter((id) => byId.value[id]?.role !== 'L').slice(0, 6)
    lineup.libero = [...(sug.libero || [])]
    lineup.positions = !!sug.positions
    lineup.serve = sug.serve || null
    lineup.order = sug.positions ? [...lineup.court] : []
    const q = quick.value
    if (q && sug.positions) {
      // ritrovo palleggiatore e vicini dalla formazione del set prima
      const si = lineup.order.indexOf(q.setter)
      lineup.setterPos = si + 1
      lineup.nearOH = lineup.order[(si + 1) % 6]
      lineup.nearMB = lineup.order[(si + 5) % 6]
    }
    syncOrder()
  } else {
    lastSuggested = null
  }
}
// copia nuova dal server: resta sul telefono, così la partita si riapre anche senza rete
function adopt(data) {
  pack.value = {
    match: data.match,
    players: data.players.map(({ stat, sets_played, ...p }) => p), // eslint-disable-line no-unused-vars
    options: data.options, court_enabled: data.court_enabled, coach: data.coach, report_url: data.report_url,
    other_scorer: data.other_scorer, events: data.events || [],
  }
  writeJson(PACK_KEY, pack.value)
  showView()
}
const inflight = ref(null)
function event(body) {
  if (!pack.value) return Promise.resolve(false)
  const prev = { positions: s.value?.positions, server: s.value?.server, serving: s.value?.serving, serveMarked: s.value?.serve_marked }
  const note = autoNotes(body, prev)
  const cid = newId()
  let ev
  try {
    ev = makeEvent(localEvents(), body, rosterMap(), cid, flagsOf())
  } catch (e) {
    if (!(e instanceof ScoutError)) throw e
    error.value = e.message
    return Promise.resolve(false)
  }
  error.value = ''
  try {
    navigator.vibrate?.(12) // piccola vibrazione: senti che il tocco è arrivato
  } catch {
    /* non supportata */
  }
  outbox.value.push({ cid, op: 'event', body, ev, text: describe(ev, namesMap()) })
  showView()
  // dopo un cambio palla vinto da noi: chi va a battere
  const extra = prev.serving === 'them' && body.kind === 'point_us' && s.value?.server ? `, batte ${nameOf(s.value.server)}` : ''
  notify(note ? note + extra : '')
  flushOutbox()
  return Promise.resolve(true)
}
const logView = computed(() => s.value?.log || [])
async function flushOutbox() {
  if (flushing.value || !outbox.value.length || !online.value) return
  flushing.value = true
  outboxError.value = ''
  let sent = 0
  try {
    while (outbox.value.length) {
      const item = outbox.value[0]
      inflight.value = item.cid
      try {
        const data =
          item.op === 'undo'
            ? await api(`/scout/matches/${props.id}/events/last`, { method: 'DELETE' })
            : await api(`/scout/matches/${props.id}/events`, { method: 'POST', body: { ...item.body, client_id: item.cid } })
        netDown.value = false
        outbox.value.shift()
        inflight.value = null
        sent++
        adopt(data)
      } catch (e) {
        inflight.value = null
        if (e.offline) netDown.value = true
        else outboxError.value = `«${item.text || 'Annulla'}»: ${e.message}`
        break
      }
    }
    if (!outbox.value.length && sent) {
      error.value = ''
      notify('✅ Tutto inviato')
    }
  } finally {
    flushing.value = false
  }
}
const dropFirst = () => {
  outbox.value.shift()
  outboxError.value = ''
  showView()
  flushOutbox()
}

const toast = ref('')
let toastTimer
function notify(text) {
  if (!text) return
  toast.value = text
  clearTimeout(toastTimer)
  toastTimer = setTimeout(() => (toast.value = ''), 3200)
}
// prima di mandare un punto: cosa farà l'app da sola, per avvisare dopo
function autoNotes(body, prev) {
  if (!['point_us', 'point_them'].includes(body.kind) || !prev.positions) return ''
  const notes = []
  if (prev.server && !['ace', 'serve_error'].includes(body.detail) && !prev.serveMarked)
    notes.push(`🎯 Battuta in campo di ${nameOf(prev.server)} contata da sola`)
  if (prev.server && ['ace', 'serve_error'].includes(body.detail) && (!body.player_id || body.player_id === prev.server))
    notes.push(`🏐 ${body.detail === 'ace' ? 'Ace' : 'Battuta sbagliata'} di ${nameOf(prev.server)}`)
  if (prev.serving === 'them' && body.kind === 'point_us') notes.push('🔄 Cambio palla: si ruota')
  return notes.join(' · ')
}
function pickUsAction(k) {
  action.value = k
  // ace con le posizioni: è per forza di chi batte, si segna subito
  if (k === 'ace' && s.value.server) point('point_us', 'ace', s.value.server)
}

function open(kind) {
  sheet.value = kind
  action.value = kind === 'them' ? (s.value.server ? 'serve_error' : 'attack_error') : 'attack'
  subOut.value = null
  card.value = 'yellow'
  timeoutByPlayer.value = false
}
function openRally(kind) {
  open('rally')
  action.value = kind
  rallyQ.value = kind === 'attack' ? '+' : '+'
  // battuta con le posizioni: è di chi è in P1, niente da scegliere
  if (kind === 'serve' && s.value.server) rally(s.value.server)
}
// barra di inizio scambio della nostra battuta: un tocco
function serveOutcome(q) {
  const server = s.value.server
  if (q === 'ace') return point('point_us', 'ace', server)
  if (q === 'err') return point('point_them', 'serve_error', server)
  action.value = 'serve'
  rallyQ.value = q
  rally(server)
}
// ricezione e difesa: non cambiano il punteggio
function touch(kind, playerId, quality) {
  if (kind === 'reception') recDone.value = true
  sheet.value = null
  event({ kind, player_id: playerId, quality })
}
function rally(playerId) {
  const body = { kind: 'rally', detail: action.value, player_id: playerId }
  if (opt.value.scout_quality && rallyQ.value) body.quality = rallyQ.value
  if (courtOn.value) {
    courtBody.value = body
    sheet.value = 'court'
    return
  }
  sheet.value = null
  event(body)
}
// regole del set come sul server: 25 punti (15 al quinto set) con 2 di scarto
function setOver(setNo, us, them) {
  const target = setNo === 5 ? 15 : 25
  return Math.max(us, them) >= target && Math.abs(us - them) >= 2
}
// il punto (side 0 = noi, 1 = loro) chiuderebbe la partita? Allora prima si chiede conferma
function endingPoint(side) {
  const [us, them] = current.value
  const next = side === 0 ? [us + 1, them] : [us, them + 1]
  if (!setOver(s.value.current_set, ...next)) return null
  const won = s.value.sets_won + (side === 0 ? 1 : 0)
  const lost = s.value.sets_lost + (side === 1 ? 1 : 0)
  if (won < 3 && lost < 3) return null
  return { score: `${next[0]}-${next[1]}`, sets: `${won}-${lost}`, won: won === 3 }
}
const endPreview = ref(null)
let pendingEnd = null
function askEnd(side, body) {
  const preview = endingPoint(side)
  if (!preview) return false
  endPreview.value = preview
  pendingEnd = body
  sheet.value = 'confirm-end'
  return true
}
function confirmEnd() {
  sheet.value = null
  if (pendingEnd) event(pendingEnd)
  pendingEnd = null
}
// attacchi su cui, con il campetto acceso, si chiede la freccia: nostri (punto, errore, murata) e loro
// la freccia si chiede se il campetto è acceso dall'admin e lo scout non l'ha spenta con il suo interruttore (utile
// quando il gioco è veloce): la scelta resta sul telefono
const ARROWS_KEY = 'fv_scout_arrows'
const arrowsOn = ref((() => {
  try {
    return localStorage.getItem(ARROWS_KEY) !== '0'
  } catch {
    return true
  }
})())
const courtOn = computed(() => !!s.value?.court_enabled && arrowsOn.value)
function toggleArrows() {
  arrowsOn.value = !arrowsOn.value
  try {
    localStorage.setItem(ARROWS_KEY, arrowsOn.value ? '1' : '0')
  } catch {
    /* il telefono non salva: vale per questa partita */
  }
}
function wantsCourt(b) {
  if (!courtOn.value) return false
  if (b.kind === 'point_us') return ['attack', 'ace'].includes(b.detail)
  if (b.kind === 'point_them') return b.detail === 'opp_point' || (['attack_error', 'blocked', 'serve_error'].includes(b.detail) && b.player_id)
  return false
}
const courtIsServe = computed(() => ['ace', 'serve_error', 'serve'].includes(courtBody.value?.detail))
function point(kind, detail, playerId, extra = {}) {
  const body = { kind, detail, player_id: playerId ?? null, ...extra }
  if (wantsCourt(body)) {
    if ('opp_number' in extra) body.with_court = true
    courtBody.value = body
    oppOther.value = ''
    sheet.value = 'court'
    return
  }
  finalize(body)
}
// ultimo passo di un'azione: se il punto chiude la partita si chiede conferma
function finalize(body) {
  const side = body.kind === 'point_us' ? 0 : body.kind === 'point_them' ? 1 : null
  if (side !== null && askEnd(side, body)) return
  sheet.value = null
  courtBody.value = null
  event(body)
}
const courtPick = (arrow) => finalize({ ...courtBody.value, with_court: true, arrow })
function openOppLineup() {
  oppNumbers.splice(0, 6, ...[...s.value.opp_court.map(String), '', '', '', '', '', ''].slice(0, 6))
  sheet.value = 'opp-lineup'
}
function saveOppLineup() {
  const numbers = oppNumbers.filter((n) => n !== '' && n !== null).map(Number)
  sheet.value = null
  // per posizione (P1..P6) solo se ci sono tutti e 6: così l'app segue la loro rotazione
  const positions = oppByPos.value && numbers.length === 6 && oppNumbers.every((n) => n !== '' && n !== null)
  event({ kind: 'opp_lineup', numbers, positions })
}
function doSub(inId) {
  const out = subOut.value
  sheet.value = null
  event({ kind: 'sub', player_id: inId, player_out_id: out })
}
function giveCard(pid) {
  const body = { kind: 'card', detail: card.value, player_id: pid }
  if (card.value === 'red' && askEnd(1, body)) return  // il rosso dà il punto agli avversari
  sheet.value = null
  event(body)
}
function toggleCourt(id) {
  const i = lineup.court.indexOf(id)
  if (i >= 0) lineup.court.splice(i, 1)
  else if (lineup.court.length < 6) lineup.court.push(id)
  syncOrder(true)
}
function toggleLibero(id) {
  const i = lineup.libero.indexOf(id)
  if (i >= 0) lineup.libero.splice(i, 1)
  else if (lineup.libero.length < 2) lineup.libero.push(id)
}
function callTimeout(caller, playerId) {
  sheet.value = null
  event({ kind: 'timeout', detail: caller, player_id: playerId ?? null })
}
const startSet = () =>
  event(positionsOn.value
    ? { kind: 'lineup', court: lineup.order, libero: lineup.libero, positions: true, serve: lineup.serve }
    : { kind: 'lineup', court: lineup.court, libero: lineup.libero })
function undo() {
  const last = outbox.value[outbox.value.length - 1]
  if (last && last.op === 'event' && last.cid !== inflight.value) outbox.value.pop() // non è ancora partita: basta toglierla
  else if (localEvents().length) outbox.value.push({ cid: newId(), op: 'undo', text: 'Annulla' })
  else return
  showView()
  flushOutbox()
}

async function load() {
  if (outbox.value.length) return // prima partono le azioni del telefono
  try {
    adopt(await api(`/scout/matches/${props.id}`))
    netDown.value = false
    error.value = ''
  } catch (e) {
    if (e.offline) {
      netDown.value = true
      if (!pack.value) error.value = 'Senza internet e nessuna copia della partita sul telefono: aprila una volta con la rete.'
      return
    }
    error.value = e.message
  }
}

// ogni tanto ricarico, per vedere anche i tocchi di un altro scout
let timer
function refresh() {
  if (outbox.value.length && online.value) flushOutbox()
  else if (!flushing.value && !sheet.value && document.visibilityState === 'visible' && !outbox.value.length) load()
}
const goOnline = () => {
  online.value = true
  flushOutbox()
}
const goOffline = () => (online.value = false)
watch(sheet, (v) => document.body.classList.toggle('no-scroll', !!v))
onMounted(() => {
  if (pack.value) {
    upgradeOutbox()
    showView() // la partita si apre subito dalla copia sul telefono, anche senza rete
  }
  load().then(() => outbox.value.length && online.value && flushOutbox())
  timer = setInterval(refresh, 5000)  // più scout sulla stessa partita: si vedono i tocchi dell'altro
  document.addEventListener('visibilitychange', refresh)
  window.addEventListener('online', goOnline)
  window.addEventListener('offline', goOffline)
})
onUnmounted(() => {
  clearInterval(timer)
  document.removeEventListener('visibilitychange', refresh)
  window.removeEventListener('online', goOnline)
  window.removeEventListener('offline', goOffline)
  document.body.classList.remove('no-scroll')
})
</script>

<style scoped>
.scout { max-width: 1100px; }
.top { margin-bottom: 8px; }
.top-right { gap: 10px; align-items: center; }
.sync { color: var(--green); font-weight: 600; }
.sync.busy { color: var(--muted); }
.warn { background: var(--amber-bg); padding: 10px 12px; border-radius: 10px; margin-bottom: 12px; }
.tight { margin: 0 0 6px; }
.label { margin: 12px 0 6px; }

.board { position: sticky; top: calc(56px + env(safe-area-inset-top)); z-index: 5; }
.score { display: flex; align-items: center; justify-content: center; gap: 12px; margin: 4px 0 8px; }
.side { flex: 1; min-width: 0; text-align: center; }
.team { font-size: 0.8rem; color: var(--muted); font-weight: 600; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.big-num { font-size: 3.2rem; font-weight: 800; line-height: 1; font-variant-numeric: tabular-nums; }
.colon { font-size: 2rem; font-weight: 800; color: var(--muted); }
.counters { display: flex; justify-content: center; gap: 14px; margin-bottom: 6px; font-weight: 600; }
.actions-row { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; margin-bottom: 12px; }
.actions-row button { padding: 16px 6px; font-size: 1rem; }
.chips { display: flex; flex-wrap: wrap; justify-content: center; gap: 6px; }
.chip { padding: 3px 9px; border-radius: 999px; background: var(--line); font-weight: 700; font-size: 0.8rem; font-variant-numeric: tabular-nums; }
.chip.w { background: var(--green-bg); color: var(--green); }
.chip.l { background: var(--red-bg); color: var(--red); }
.chip.live { background: var(--amber-bg); }

.point-btns { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; margin-bottom: 10px; }
.rally-btns { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; margin-bottom: 12px; }
.rally-btns button { padding: 18px 6px; font-size: 1.02rem; font-weight: 700; }
.auto-note { margin: -4px 2px 12px; }
.start-bar { border: 2px solid var(--yellow); padding: 10px 12px; }
.q-btns { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 8px; margin-top: 8px; }
.q-btns.wide { grid-template-columns: repeat(5, minmax(0, 1fr)); }
.q { padding: 16px 4px; min-height: 56px; font-size: 1.05rem; font-weight: 800; background: var(--bg); color: var(--text); border: 2px solid var(--line); min-width: 0; }
.q.ok { background: var(--green); color: #fff; border-color: var(--green); }
.q.ko { background: var(--red); color: #fff; border-color: var(--red); }
.rec-row { display: grid; grid-template-columns: minmax(0, 1fr) repeat(4, 56px); gap: 6px; align-items: center; margin-top: 8px; }
.sheet .rec-row { grid-template-columns: minmax(0, 1fr) repeat(4, 60px); }
.rec-row .nm { white-space: nowrap; overflow: hidden; text-overflow: ellipsis; }
.rec-row .q { padding: 14px 0; min-height: 52px; }
.opp-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; margin: 10px 0; }
.opp-cell { display: flex; flex-direction: column; align-items: center; gap: 4px; font-weight: 800; font-size: 0.85rem; }
.opp-cell input { text-align: center; font-size: 1.2rem; }
.toast {
  position: fixed; left: 50%; bottom: calc(76px + env(safe-area-inset-bottom)); transform: translateX(-50%);
  z-index: 60; max-width: min(92vw, 520px); padding: 10px 14px; border-radius: 12px;
  background: #1f2937; color: #fff; font-weight: 600; font-size: 0.9rem; box-shadow: 0 6px 20px rgb(0 0 0 / 0.3);
}
.toast-enter-active, .toast-leave-active { transition: opacity 0.2s, transform 0.2s; }
.toast-enter-from, .toast-leave-to { opacity: 0; transform: translate(-50%, 10px); }
.court-chip { border: 0; cursor: pointer; text-align: left; display: inline-block; margin: 0 0 10px; padding: 4px 10px; border-radius: 999px; font-size: 0.8rem; font-weight: 700; background: var(--green-bg); color: var(--green); }
.court-chip.off { background: var(--line); color: var(--muted); }
.pt { height: 112px; font-size: 1.9rem; font-weight: 800; border-radius: var(--radius); display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px; }
.pt small, .qk small { font-size: 0.72rem; font-weight: 600; opacity: 0.85; letter-spacing: 0.02em; }
.quick-btns { display: grid; grid-template-columns: repeat(2, minmax(0, 1fr)); gap: 10px; margin-bottom: 12px; }
.qk { min-height: 72px; font-size: 1.15rem; font-weight: 800; border-radius: var(--radius); display: flex; flex-direction: column; align-items: center; justify-content: center; gap: 2px; }
.qk.us { background: var(--green); }
.qk.them { background: var(--red); }
/* risposta al tocco: niente attesa del doppio tocco, nessun evidenziato, niente selezione di testo */
.offline-bar { display: flex; flex-direction: column; gap: 4px; background: #1f2937; color: #fff; padding: 10px 12px; border-radius: 12px; margin-bottom: 10px; }
.offline-bar .btn-small { align-self: flex-start; }
.scout button { touch-action: manipulation; -webkit-tap-highlight-color: transparent; user-select: none; -webkit-user-select: none; }
/* lato invertito: i comandi a coppie si scambiano di posto (per chi tiene il telefono con l'altra mano) */
.mirror .point-btns, .mirror .quick-btns, .mirror .rally-btns, .mirror .actions-row, .mirror .q-btns, .mirror .rec-row, .mirror .seg { direction: rtl; }
.mirror .point-btns > *, .mirror .quick-btns > *, .mirror .rally-btns > *, .mirror .actions-row > *, .mirror .q-btns > *, .mirror .rec-row > *, .mirror .seg > * { direction: ltr; }
.pt.us { background: var(--green); }
.pt.them, .them-bg { background: var(--red); }
.big-btn { padding: 20px; font-size: 1.15rem; margin-top: 12px; }

.court { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; margin: 10px 0 8px; }
.court-p { min-width: 0; background: var(--bg); border-radius: 10px; padding: 8px; display: flex; flex-direction: column; align-items: center; }
.court-p .n, .tile .n { font-weight: 800; font-size: 1.4rem; }
.court-p .nm, .tile .nm { font-size: 0.95rem; font-weight: 600; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.court-p .pts { font-size: 0.75rem; color: var(--muted); }
.court-p .pos, .rot-cell .pos { font-size: 0.7rem; font-weight: 700; color: var(--muted); }
.court-p.serving, .tile.serving { box-shadow: 0 0 0 2px var(--yellow) inset; }
.serve-now { color: var(--text); }
.positions { margin-top: 14px; border-top: 1px solid var(--line); padding-top: 10px; }
.check { gap: 8px; font-weight: 600; }
.check input { width: auto; }
.rot-grid { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 6px; border-top: 3px solid var(--text); padding-top: 8px; }
.rot-cell { flex-direction: column; gap: 1px; min-width: 0; padding: 6px 4px; background: var(--bg); color: var(--text); border: 2px solid var(--line); }
.rot-cell.sel { border-color: var(--yellow); }
.rot-cell .n { font-weight: 800; }
.rot-cell .nm { font-size: 0.8rem; max-width: 100%; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.opp-inputs { display: grid; grid-template-columns: repeat(3, minmax(0, 1fr)); gap: 8px; margin: 10px 0; }
.opp-inputs input { text-align: center; font-size: 1.2rem; font-weight: 700; }

.tiles { display: grid; grid-template-columns: repeat(auto-fill, minmax(104px, 1fr)); gap: 10px; margin: 8px 0; }
.tile {
  min-width: 0;
  flex-direction: column;
  gap: 2px;
  min-height: 88px;
  padding: 10px 6px;
  background: var(--bg);
  color: var(--text);
  border: 2px solid var(--line);
}
.tile .rl { font-size: 0.7rem; color: var(--muted); font-weight: 500; }
.tile.on { border-color: var(--navy-2); background: var(--navy); color: #fff; }
.tile.on .rl { color: #cfd8ef; }
.tile.lib.on { background: var(--yellow); color: var(--navy); border-color: var(--yellow); }

.seg { display: flex; gap: 6px; margin: 10px 0; flex-wrap: wrap; }
.seg button { flex: 1; background: var(--bg); color: var(--text); border: 2px solid var(--line); padding: 15px 8px; font-size: 1rem; }
.seg button.on { background: var(--navy); color: #fff; border-color: var(--navy); }
.end { justify-content: flex-end; gap: 8px; }
.seg.cards button { display: flex; flex-direction: column; align-items: center; gap: 2px; min-width: 70px; }
.stack .big-btn { margin-top: 0; }
.undo { margin-top: 4px; white-space: nowrap; overflow: hidden; text-overflow: ellipsis; display: block; }
.done p { margin: 6px 0 10px; }

.log { margin: 8px 0 0; padding-left: 18px; }
.log li { padding: 3px 0; }
.tot td { font-weight: 700; }
.calc { font-weight: 800; background: color-mix(in srgb, var(--line) 45%, transparent); }
.team-line { display: flex; flex-direction: column; gap: 4px; margin-top: 10px; }
.first { border-left: 2px solid var(--line); }
.bad { color: var(--red); font-weight: 700; }
tr.groups th { text-align: left; padding-left: 8px; color: var(--navy-2); font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.04em; }
tr.groups th.grp { border-left: 2px solid var(--line); }

.overlay { position: fixed; inset: 0; z-index: 40; background: rgb(0 0 0 / 0.45); display: flex; align-items: flex-end; justify-content: center; }
.sheet {
  width: 100%;
  max-width: 640px;
  max-height: 88vh;
  overflow-y: auto;
  background: var(--card);
  border-radius: 20px 20px 0 0;
  padding: 18px 16px calc(16px + env(safe-area-inset-bottom));
}

/* Tablet e desktop: tabellone e tasti a sinistra, azioni e tabellino a destra */
@media (min-width: 760px) {
  /* iPad: a sinistra il riepilogo (ultime azioni, tabellino), a destra tabellone e bottoni dei punti, sotto il pollice */
  .layout { display: grid; grid-template-columns: minmax(0, 2fr) minmax(0, 3fr); gap: 16px; align-items: start; }
  .main { order: 2; }
  .side-col { order: 1; position: sticky; top: calc(70px + env(safe-area-inset-top)); }
  .pt { height: 150px; font-size: 2.2rem; }
  .qk { min-height: 84px; }
  .big-num { font-size: 4rem; }
  .overlay { align-items: center; }
  .sheet { border-radius: 20px; }
  .tiles { grid-template-columns: repeat(auto-fill, minmax(140px, 1fr)); }
}
/* sottomenu (chi, come, che errore): bottoni grandi e facili da centrare */
.sheet .seg { gap: 8px; }
.sheet .seg button { flex: 1 1 42%; min-height: 66px; padding: 14px 10px; font-size: 1.15rem; font-weight: 700; border-radius: var(--radius); }
.sheet .tile { min-height: 84px; font-size: 1.05rem; }
.sheet .tile .n { font-size: 1.7rem; }
.sheet .row.end { gap: 10px; }
.sheet .row.end .btn-light { flex: 1; min-height: 58px; font-size: 1.05rem; font-weight: 700; }
.sheet .big-btn { min-height: 72px; font-size: 1.2rem; }
.sheet .q { min-height: 60px; font-size: 1.1rem; }
.actions-row button { min-height: 68px; font-size: 1.05rem; }
.rally-btns button { min-height: 64px; font-size: 1.05rem; }
@media (orientation: landscape) and (max-height: 900px) { .pt { height: 100px; font-size: 1.8rem; } .qk { min-height: 64px; } }
.opts { margin-bottom: 10px; border-radius: 12px; background: var(--card); border: 1px solid var(--line); padding: 0 12px; }
.opts summary { padding: 10px 0; font-size: 0.85rem; font-weight: 700; color: var(--muted); cursor: pointer; list-style: none; }
.opts summary::-webkit-details-marker { display: none; }
.opts[open] summary { margin-bottom: 4px; }
.opts .court-chip { margin-bottom: 8px; width: 100%; }
.undo-mini { padding: 4px 10px; font-size: 0.8rem; background: var(--line); color: var(--text); box-shadow: none; }
.big-num.pop { animation: pop 0.35s var(--spring); }
</style>
