"""
Regressão: inquilino já cadastrado fora do grupo (ou cadastrado sem imóvel) não
aparecia na busca da imobiliária e o cadastro era recusado com 409, sem saída.
Agora o 409 identifica o cliente para a tela oferecer o reaproveitamento.
"""

import uuid

import pytest

from backend import models

PREFIX = "/api/v1/agendamento-externo"


@pytest.fixture
def cliente_de_outro_grupo(db):
    suffix = uuid.uuid4().hex[:8]
    grupo = models.GrupoImobiliaria(
        nome=f"Outro Grupo {suffix}", email=f"outro_{suffix}@test-engentoria.com", senha="x")
    cliente = models.Cliente(
        nome="Inquilino Existente", email=f"inq_{suffix}@test-engentoria.com",
        telefone1="11999990000", cpf="000.000.000-00", saldo_devedor_total=50)
    db.add_all([grupo, cliente])
    db.flush()
    imob = models.Imobiliaria(grupo_id=grupo.id, nome=f"Outra Imobiliaria {suffix}")
    db.add(imob)
    db.flush()
    imovel = models.Imovel(
        cod_imovel=f"OUTRO-{suffix}", cliente_id=cliente.id, imobiliaria_id=imob.id,
        endereco="Rua Outra, 1", tamanho=50, mobiliado="sem_mobilia", valor=100)
    db.add(imovel)
    db.commit()
    yield cliente
    for obj in (imovel, imob, cliente, grupo):
        db.delete(obj)
        db.flush()
    db.commit()


def _emails_listados(api_client, headers):
    resp = api_client.get(f"{PREFIX}/clientes", headers=headers)
    assert resp.status_code == 200, resp.text
    return [c["email"] for c in resp.json()]


def test_conflito_devolve_so_id_e_nome(api_client, grupo_token, cliente_de_outro_grupo):
    headers = {"Authorization": f"Bearer {grupo_token}"}
    cliente = cliente_de_outro_grupo
    assert cliente.email not in _emails_listados(api_client, headers)

    resp = api_client.post(
        f"{PREFIX}/clientes", json={"nome": "Digitado", "email": cliente.email}, headers=headers)

    assert resp.status_code == 409, resp.text
    # Igualdade exata: telefone, CPF e saldo do outro grupo não podem vazar
    assert resp.json() == {
        "detail": f"Cliente com e-mail {cliente.email} já existe.",
        "cliente_existente": {"id": str(cliente.id), "nome": "Inquilino Existente"},
    }


def test_reaproveitar_cliente_ate_a_solicitacao(api_client, grupo_token, db, infra, cliente_de_outro_grupo):
    headers = {"Authorization": f"Bearer {grupo_token}"}
    cliente = cliente_de_outro_grupo
    cliente_id = api_client.post(
        f"{PREFIX}/clientes", json={"nome": "Digitado", "email": cliente.email}, headers=headers,
    ).json()["cliente_existente"]["id"]

    imovel_id = solicitacao_id = None
    try:
        resp = api_client.post(f"{PREFIX}/imoveis", headers=headers, json={
            "cod_imovel": f"NOVO-{uuid.uuid4().hex[:8]}", "endereco": "Rua Nova, 2", "tamanho": 60,
            "mobiliado": "sem_mobilia", "cliente_id": cliente_id,
            "imobiliaria_id": str(infra["imobiliaria"].id)})
        assert resp.status_code == 200, resp.text
        imovel_id = resp.json()["id"]
        assert cliente.email in _emails_listados(api_client, headers)

        resp = api_client.post(f"{PREFIX}/solicitacao", headers=headers, data={
            "cliente_id": cliente_id, "imovel_id": imovel_id, "tipo_vistoria": "ENTRADA",
            "origem": "DIRETO_IMOBILIARIA"})
        assert resp.status_code == 200, resp.text
        solicitacao_id = resp.json()["solicitacao_id"]
        assert resp.json()["status"] == "PENDENTE_ADMIN"

        db.refresh(cliente)
        assert cliente.nome == "Inquilino Existente"
    finally:
        if solicitacao_id:
            db.query(models.SolicitacaoAgendamento).filter_by(id=uuid.UUID(solicitacao_id)).delete()
        if imovel_id:
            db.query(models.Imovel).filter_by(id=uuid.UUID(imovel_id)).delete()
        db.commit()
