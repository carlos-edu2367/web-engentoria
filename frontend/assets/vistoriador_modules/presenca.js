// Check-in / check-out do vistoriador na vistoria (regras em backend/presenca.py).
// A comissão só é paga com check-in (até o horário + tolerância) e check-out.
// Na vistoria de entrada (e antes da data de exigência) é opcional e não afeta a comissão.
// Check-in atrasado precisa de justificativa e de liberação da administração.

import { api } from './api.js';
import { showNotification, sanitizeHTML } from './utils.js';

const TZ = 'America/Sao_Paulo';
const fmtDia = (iso) => iso ? new Date(`${iso}T00:00:00`).toLocaleDateString('pt-BR', { day: '2-digit', month: '2-digit' }) : '';
const fmtHora = (iso) => iso ? new Date(iso).toLocaleTimeString('pt-BR', { hour: '2-digit', minute: '2-digit', timeZone: TZ }) : '--:--';

const BADGES = {
    AGUARDANDO_CHECKIN: { label: 'Check-in pendente', cls: 'text-slate-300 bg-slate-700/60' },
    SEM_CHECKIN: { label: 'Sem check-in', cls: 'text-red-300 bg-red-500/15' },
    LIBERACAO_PENDENTE: { label: 'Aguardando liberação', cls: 'text-amber-300 bg-amber-500/15' },
    RECUSADA: { label: 'Atraso recusado', cls: 'text-red-300 bg-red-500/15' },
    EM_ANDAMENTO: { label: 'Falta check-out', cls: 'text-sky-300 bg-sky-500/15' },
    CONCLUIDA: { label: 'Check-out feito', cls: 'text-emerald-300 bg-emerald-500/15' },
    ABONADA: { label: 'Presença validada', cls: 'text-violet-300 bg-violet-500/15' },
};

/** Etiqueta curta para o card da agenda (vazia quando não se aplica). */
export function badgePresenca(ev, isToday) {
    const info = ev.presenca_info;
    if (!info || info.situacao === 'NAO_EXIGIDA') return '';
    // Opcional: não marca a vistoria enquanto ele não usar o check-in
    if (info.situacao === 'AGUARDANDO_CHECKIN' && (!isToday || !info.exige_presenca)) return '';
    const b = BADGES[info.situacao];
    if (!b) return '';
    return `<span class="text-[10px] font-bold px-2 py-0.5 rounded-md ${b.cls}">${b.label}</span>`;
}

function obterLocalizacao() {
    return new Promise((resolve) => {
        if (!navigator.geolocation) return resolve(null);
        navigator.geolocation.getCurrentPosition(
            (pos) => resolve({ lat: pos.coords.latitude, lng: pos.coords.longitude, precisao: pos.coords.accuracy }),
            () => resolve(null),
            { enableHighAccuracy: true, timeout: 15000, maximumAge: 60000 }
        );
    });
}

async function localizacaoOuConfirmacao() {
    const loc = await obterLocalizacao();
    if (loc) return loc;
    const seguir = confirm(
        'Não foi possível pegar sua localização.\n\n' +
        'Ative o GPS e permita a localização para este site no navegador.\n\n' +
        'Registrar mesmo assim, sem localização? A administração verá que veio sem localização.'
    );
    return seguir ? {} : undefined;
}

const caixa = (cor, conteudo) => `<div class="p-4 rounded-xl border ${cor} space-y-3">${conteudo}</div>`;

const botao = (id, texto, cor) => `
    <button id="${id}" class="w-full py-3.5 ${cor} text-white font-bold rounded-xl shadow-lg flex items-center justify-center gap-2 transition-transform active:scale-[0.98] disabled:opacity-60">
        <svg class="w-5 h-5" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M17.657 16.657L13.414 20.9a1.998 1.998 0 01-2.827 0l-4.244-4.243a8 8 0 1111.314 0z"/><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M15 11a3 3 0 11-6 0 3 3 0 016 0z"/></svg>
        <span>${texto}</span>
    </button>`;

const titulo = `
    <h4 class="text-xs font-bold uppercase flex items-center gap-2 text-slate-300">
        <svg class="w-4 h-4" fill="none" viewBox="0 0 24 24" stroke="currentColor"><path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M12 8v4l3 3m6-3a9 9 0 11-18 0 9 9 0 0118 0z"/></svg>
        Check-in / Check-out
    </h4>`;

/**
 * Desenha o bloco de presença dentro do modal da vistoria.
 * onChange(info) é chamado quando a situação muda (para atualizar a lista).
 */
export function renderPresenca(container, vistoria, onChange) {
    const info = vistoria.presenca_info;
    if (!container) return;
    if (!info || info.situacao === 'NAO_EXIGIDA') {
        container.innerHTML = '';
        return;
    }
    const opcional = !info.exige_presenca;
    const avisoOpcional = opcional
        ? `<p class="text-xs font-bold text-teal-300 bg-teal-500/10 border border-teal-500/20 rounded-lg px-3 py-2">Opcional nesta vistoria: não muda o seu pagamento.${info.obrigatoria_desde ? ` Obrigatório a partir de ${fmtDia(info.obrigatoria_desde)}.` : ''}</p>`
        : '';
    const naoPaga = opcional ? '' : ' Esta vistoria não será paga.';

    const atualizar = (novaInfo) => {
        vistoria.presenca_info = novaInfo;
        renderPresenca(container, vistoria, onChange);
        if (onChange) onChange(novaInfo);
    };
    const prazo = `<p class="text-xs text-slate-400">Prazo do check-in: até <b class="text-slate-200">${fmtHora(info.checkin_limite)}</b> (tolerância de ${info.tolerancia_minutos} min).${opcional ? '' : ' Sem check-in e check-out a vistoria não é paga.'}</p>`;

    switch (info.situacao) {
        case 'AGUARDANDO_CHECKIN':
        case 'SEM_CHECKIN': {
            const atrasado = info.situacao === 'SEM_CHECKIN';
            container.innerHTML = caixa(atrasado ? 'bg-red-900/10 border-red-500/30' : 'bg-slate-800/60 border-teal-500/30', `
                ${titulo}
                ${avisoOpcional}
                ${atrasado
                    ? `<p class="text-sm text-red-300 font-medium">O prazo do check-in passou (${fmtHora(info.checkin_limite)}). Você ainda pode fazer, mas vai precisar informar o motivo e aguardar a liberação da administração.</p>`
                    : prazo}
                <div id="presenca-justificativa" class="hidden space-y-2">
                    <p id="presenca-justificativa-msg" class="text-sm text-amber-300"></p>
                    <textarea id="presenca-justificativa-txt" rows="3" maxlength="1000" class="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-2 text-sm text-white focus:border-amber-500 outline-none" placeholder="Motivo do atraso"></textarea>
                </div>
                ${botao('btn-checkin', 'Fazer check-in (cheguei)', 'bg-gradient-to-r from-teal-500 to-emerald-600')}
            `);
            const btn = container.querySelector('#btn-checkin');
            let localizacao = null;
            btn.onclick = async () => {
                const boxJust = container.querySelector('#presenca-justificativa');
                const justificativa = container.querySelector('#presenca-justificativa-txt').value.trim();
                if (!boxJust.classList.contains('hidden') && !justificativa) {
                    showNotification('Escreva o motivo do atraso.', 'error');
                    return;
                }
                btn.disabled = true;
                btn.querySelector('span').textContent = 'Pegando localização...';
                try {
                    if (!localizacao) {
                        localizacao = await localizacaoOuConfirmacao();
                        if (localizacao === undefined) { localizacao = null; return; }
                    }
                    btn.querySelector('span').textContent = 'Registrando...';
                    const novaInfo = await api.checkin(vistoria.id, { ...localizacao, justificativa: justificativa || null });
                    showNotification(novaInfo.situacao === 'LIBERACAO_PENDENTE'
                        ? 'Check-in registrado. Aguarde a liberação da administração.'
                        : 'Check-in registrado!');
                    atualizar(novaInfo);
                } catch (e) {
                    if (e.code === 'justificativa_necessaria') {
                        boxJust.classList.remove('hidden');
                        container.querySelector('#presenca-justificativa-msg').textContent = e.message;
                        container.querySelector('#presenca-justificativa-txt').focus();
                    } else {
                        showNotification(e.message || 'Erro ao fazer check-in', 'error');
                    }
                } finally {
                    // Depois do sucesso o bloco é redesenhado e este botão some
                    if (btn.isConnected) {
                        btn.disabled = false;
                        btn.querySelector('span').textContent = boxJust.classList.contains('hidden')
                            ? 'Fazer check-in (cheguei)' : 'Enviar check-in com o motivo';
                    }
                }
            };
            break;
        }
        case 'LIBERACAO_PENDENTE':
            container.innerHTML = caixa('bg-amber-900/10 border-amber-500/30', `
                ${titulo}
                <p class="text-sm text-amber-200">Check-in às <b>${fmtHora(info.checkin_em)}</b>, com ${info.checkin_minutos_atraso} min de atraso.</p>
                <p class="text-sm text-slate-300">Aguardando a liberação da administração. Depois de liberado, volte aqui para fazer o check-out.</p>
                ${info.liberacao_justificativa ? `<p class="text-xs text-slate-400 italic">Seu motivo: “${sanitizeHTML(info.liberacao_justificativa)}”</p>` : ''}
                <button id="btn-presenca-atualizar" class="w-full py-2.5 bg-slate-700 hover:bg-slate-600 text-slate-200 text-sm font-bold rounded-xl">Verificar liberação</button>
            `);
            container.querySelector('#btn-presenca-atualizar').onclick = async () => {
                try {
                    const lista = await api.getMinhaAgenda('30dias');
                    const atual = lista.find(a => a.id === vistoria.id);
                    if (atual?.presenca_info) {
                        if (atual.presenca_info.situacao === 'LIBERACAO_PENDENTE') showNotification('Ainda aguardando liberação.', 'info');
                        atualizar(atual.presenca_info);
                    }
                } catch (e) { showNotification(e.message || 'Erro ao atualizar', 'error'); }
            };
            break;
        case 'RECUSADA':
            container.innerHTML = caixa('bg-red-900/10 border-red-500/30', `
                ${titulo}
                <p class="text-sm text-red-300">A administração recusou o check-in atrasado (${fmtHora(info.checkin_em)}, ${info.checkin_minutos_atraso} min de atraso).${naoPaga}</p>
                ${info.liberacao_obs_adm ? `<p class="text-xs text-slate-400 italic">Motivo: “${sanitizeHTML(info.liberacao_obs_adm)}”</p>` : ''}
            `);
            break;
        case 'EM_ANDAMENTO': {
            container.innerHTML = caixa('bg-sky-900/10 border-sky-500/30', `
                ${titulo}
                <p class="text-sm text-sky-200">Check-in feito às <b>${fmtHora(info.checkin_em)}</b>${info.checkin_atrasado ? ' (atraso liberado)' : ''}. Faça o check-out quando terminar a vistoria.</p>
                ${botao('btn-checkout', 'Fazer check-out (terminei)', 'bg-gradient-to-r from-sky-500 to-blue-600')}
            `);
            const btn = container.querySelector('#btn-checkout');
            btn.onclick = async () => {
                if (!confirm('Confirmar o check-out? Faça só depois de terminar a vistoria no imóvel.')) return;
                btn.disabled = true;
                btn.querySelector('span').textContent = 'Pegando localização...';
                try {
                    const localizacao = await localizacaoOuConfirmacao();
                    if (localizacao === undefined) return;
                    btn.querySelector('span').textContent = 'Registrando...';
                    const novaInfo = await api.checkout(vistoria.id, localizacao);
                    showNotification(opcional ? 'Check-out registrado!' : 'Check-out registrado. Vistoria contabilizada!');
                    atualizar(novaInfo);
                } catch (e) {
                    showNotification(e.message || 'Erro ao fazer check-out', 'error');
                } finally {
                    if (btn.isConnected) {
                        btn.disabled = false;
                        btn.querySelector('span').textContent = 'Fazer check-out (terminei)';
                    }
                }
            };
            break;
        }
        case 'CONCLUIDA':
            container.innerHTML = caixa('bg-emerald-900/10 border-emerald-500/30', `
                ${titulo}
                <p class="text-sm text-emerald-200">Check-in às <b>${fmtHora(info.checkin_em)}</b> · Check-out às <b>${fmtHora(info.checkout_em)}</b>. ${opcional ? 'Presença registrada.' : 'Vistoria contabilizada.'}</p>
            `);
            break;
        case 'ABONADA':
            container.innerHTML = caixa('bg-violet-900/10 border-violet-500/30', `
                ${titulo}
                <p class="text-sm text-violet-200">Presença validada pela administração. ${opcional ? 'Presença registrada.' : 'Vistoria contabilizada.'}</p>
            `);
            break;
        default:
            container.innerHTML = '';
    }
}
