# Check-in / check-out do vistoriador

Pedido do cliente: o vistoriador faz check-in ao chegar na vistoria e check-out ao terminar, para a Ludmila (gestão) acompanhar se ele está no local e cobrar prazo. Só ganha a vistoria com check-in e check-out; tolerância de 15 min no check-in; atrasado precisa de validação administrativa para poder fazer o check-out. Localização quando possível.

## Regras (`backend/presenca.py`)
- Tabela `presencas_vistoria` (1 por agenda, criada pelo `create_all`). Colunas novas em `configuracoes`: `tolerancia_checkin_minutos` (15) e `presenca_obrigatoria_desde` (migration `0003`, preenche com o dia seguinte ao deploy no horário de Brasília).
- Check-in: de 60 min antes (`ANTECEDENCIA_MAXIMA`) até horário + tolerância. Depois disso exige justificativa (409 com `detail.code = "justificativa_necessaria"`) e fica `liberacao_status = PENDENTE`.
- Check-out: só com check-in feito e, se atrasado, liberação `APROVADA`.
- Admin: aprova/recusa o atraso (recusa exige motivo) ou abona a presença (`ABONADA`, ex.: celular sem bateria). Abono serve para qualquer situação sem comissão liberada.
- Antes de `presenca_obrigatoria_desde` o check-in é **opcional**: aparece para vistorias de hoje em diante (aviso "não muda o seu pagamento"), segue o mesmo fluxo e não mexe na comissão. `situacao()` diz o estado do check-in; quem diz se paga é `comissao_liberada()` (não exigida = sempre paga). Passado sem check-in = `NAO_EXIGIDA` (bloco escondido).
- Vistoria de **ENTRADA**: check-in/check-out sempre **opcional**, em qualquer data (`TIPOS_PRESENCA_OPCIONAL`, pedido do cliente em 2026-12-24). Mesmo comportamento do opcional acima; `obrigatoria_desde` vem `null`. A regra é calculada, então vale também para entradas passadas: comissão que estava retida é liberada.
- Situação é calculada, não gravada: `NAO_EXIGIDA`, `AGUARDANDO_CHECKIN`, `SEM_CHECKIN`, `LIBERACAO_PENDENTE`, `RECUSADA`, `EM_ANDAMENTO`, `CONCLUIDA`, `ABONADA`. Com presença obrigatória, comissão liberada em `CONCLUIDA` e `ABONADA`.
- Só vale para os tipos de vistoria (ENTRADA, SAIDA, CONFERENCIA, AVERIGUACAO, COMPLEMENTO_VISITA). O segundo horário de vistoria dupla (FECHADO, valor 0) não exige.
- Fuso: `TZ_APP` (padrão `America/Sao_Paulo`); `tzdata` está no requirements.
- Localização é opcional (GPS pode falhar): a gestão vê "sem localização". Não há geocodificação do endereço do imóvel; a gestão abre o ponto no Google Maps.

## Onde a comissão é filtrada
- Relatórios por item (`/agenda/meu-relatorio` e `_get_relatorio_vistoriador_data`, que alimenta tela, PDF e Excel da gestão): `comissao_vistoriador = 0` quando retida, com `comissao_retida` e `presenca_situacao`; total retido em `total_comissao_retida`.
- Somas SQL: `presenca.condicao_comissao_liberada(desde)` no dashboard financeiro, no histórico do vistoriador e no e-mail mensal.
- Faturamento da imobiliária não muda.
- Cancelar, reagendar e marcar improdutiva chamam `presenca.descartar` (o horário volta a ficar livre e não pode herdar a presença).

## Rotas
- Vistoriador: `POST /agenda/presenca/{agenda_id}/checkin` e `/checkout` (`lat`, `lng`, `precisao`, `justificativa`). `GET /agenda/` traz `presenca_info` em cada vistoria.
- Gestão (`backend/routes/presenca_admin_routes.py`): `GET /admin-panel/presencas/` (data_inicio, data_fim, vistoriador_id, situacao; `situacao=LIBERACAO_PENDENTE` sem datas lista todas as pendentes), `GET /presencas/pendentes/total`, `PUT /presencas/{id}/liberacao`, `PUT /presencas/{id}/abonar`.

## Frontend
- Vistoriador: `vistoriador_modules/presenca.js` (bloco no modal da vistoria + etiqueta no card), relatório mostra o retido.
- Gestão: `modules/presenca.js`, rota `#presenca` (menu Operações → "Check-in Vistoriadores", com badge de pendentes). Tolerância e data de início em Configurações.
- Testes: `tests/test_presenca_vistoria.py` (o "agora" é controlado por monkeypatch em `presenca.agora`).

## Visão da imobiliária (portal)
- `GET /imobiliaria/agenda` responde `AgendaImobiliariaDisplay` (schema próprio, **não** herda de `AgendaDisplay`) + `presenca: PresencaImobiliariaDisplay`, com `joinedload(Agenda.presenca)`.
- A imobiliária vê **só** horário e localização do check-in/check-out (lat/lng/precisão). Justificativa de atraso, decisão da gestão (liberação/abono) e comissão **não** vão para ela.
- Modal do calendário (`frontend/assets/imobiliaria_modules/dashboard.js`, `blocoPresenca`): horário em America/Sao_Paulo + link "ver no mapa" (Google Maps). Sem check-in: aviso só se a vistoria é hoje; checkout vazio → "Vistoria em andamento".
- Teste: `test_imobiliaria_ve_horarios_e_locais`.
- Corrigido em 2026-12-10: antes a imobiliária recebia `observacao_privada` (nota interna da gestão) e `valor_vistoriador` porque a rota usava `AgendaDisplay`. Agora o schema próprio não tem esses campos; o teste confere. Só `/imobiliaria/agenda` usava `AgendaDisplay` para a imobiliária (as demais rotas que usam esse schema são admin).
