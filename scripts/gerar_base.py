"""Gera os arquivos JSON da pasta conhecimento/ a partir de docs/Base de conhecimento.xlsx.

Uso (na raiz do projeto):  python scripts/gerar_base.py
Precisa de openpyxl (pip install openpyxl). O sistema em si NÃO precisa do Excel nem do openpyxl:
ele lê apenas os JSON gerados aqui.
"""
import json
import re
import sys
from pathlib import Path

from openpyxl import load_workbook

RAIZ = Path(__file__).resolve().parent.parent
XLSX = RAIZ / "docs" / "Base de conhecimento.xlsx"
SAIDA = RAIZ / "conhecimento"
ROTULOS = {tuple(k.split("|")): v for k, v in json.loads((Path(__file__).parent / "rotulos.json").read_text(encoding="utf-8")).items()}

# Perguntas que só fazem sentido depois de outra resposta (lista = "ou").
CONDICOES = {
    "luz_placa_apagada": [("pc_liga", "nao")],
    "video_aparece": [("pc_liga", "sim")],
    "usb_outra_porta_funciona": [("usb_nao_reconhece", "sim")],
    "teclado_externo_funciona": [("teclas_nao_respondem", "sim")],
    "luz_placa_acesa_sem_ligar": [("pc_liga", "nao")],
    "outro_monitor_funciona": [("video_aparece", "nao")],
    "outros_aparelhos_conectam": [("sem_internet", "sim")],
    "mouse_falha_em_outro_pc": [("cursor_nao_move", "sim"), ("cliques_falham", "sim")],
    "uso_pretendido": [("objetivo_atendimento", "compra")],
    "orcamento_maximo": [("objetivo_atendimento", "compra")],
    "prefere_notebook": [("objetivo_atendimento", "compra")],
}
for f in ("bateria_descarrega_rapido", "desliga_ao_tirar_carregador", "bateria_inchada", "notebook_nao_carrega",
          "carregador_aquece_ou_cheiro", "carga_intermitente", "luz_carregador_apagada", "conector_carga_danificado"):
    CONDICOES[f] = [("e_notebook", "sim")]

PALAVRAS_CHAVE = {  # fato -> valor -> palavras (sem acento, minúsculas)
    "pc_liga": {"nao": ["nao liga", "nao da sinal", "nao acende", "nao da nenhum sinal", "morto", "nao responde ao botao"]},
    "video_aparece": {"nao": ["sem imagem", "tela preta", "sem video", "nao da video", "monitor sem sinal"]},
    "cheiro_queimado": {"sim": ["cheiro de queimado", "cheiro queimado", "cheirando a queimado", "cheiro de plastico queimado"]},
    "bipes_repetidos": {"sim": ["bipe", "bipes", "apito", "beep"]},
    "desliga_sozinho": {"sim": ["desliga sozinho", "desligando sozinho", "reinicia sozinho", "reiniciando sozinho"]},
    "ventoinha_barulhenta": {"sim": ["ventoinha barulhenta", "cooler barulhento", "barulho de ventoinha", "ventoinha alta", "fan barulhento"]},
    "chassi_quente": {"sim": ["muito quente", "esquentando", "esquenta muito", "superaquecendo", "superaquecimento"]},
    "pc_lento": {"sim": ["lento", "lentidao", "travando", "demora para abrir", "devagar"]},
    "barulho_disco": {"sim": ["barulho no hd", "barulho no disco", "hd fazendo barulho", "clique no hd", "estalo no hd"]},
    "disco_nao_detectado": {"sim": ["disco nao reconhecido", "hd nao reconhecido", "no boot device", "disco nao encontrado"]},
    "erro_boot": {"sim": ["nao inicia o windows", "nao inicia o sistema", "reparo automatico", "erro ao iniciar", "nao carrega o windows"]},
    "tela_azul": {"sim": ["tela azul", "bsod"]},
    "imagem_artefatos": {"sim": ["listras", "imagem distorcida", "artefatos", "quadrados na tela", "tela com riscos"]},
    "popups_anuncios": {"sim": ["pop-up", "popup", "propaganda sozinha", "anuncios sozinhos"]},
    "arquivos_bloqueados_resgate": {"sim": ["resgate", "ransomware", "arquivos bloqueados", "pedindo pagamento"]},
    "antivirus_desativado": {"sim": ["antivirus desativado", "antivirus nao abre", "antivirus desligou"]},
    "usb_nao_reconhece": {"sim": ["usb nao reconhece", "pendrive nao reconhece", "porta usb nao funciona", "usb nao funciona"]},
    "usb_curto": {"sim": ["usb esquenta", "usb queimou", "curto na usb", "usb desliga o pc"]},
    "teclas_nao_respondem": {"sim": ["tecla nao funciona", "teclas nao funcionam", "teclado nao funciona", "teclas repetindo", "teclado falhando"]},
    "teclado_liquido": {"sim": ["derramei", "cafe no teclado", "agua no teclado", "liquido no teclado", "molhou o teclado", "molhou o notebook"]},
    "alerta_gerenciador_dispositivos": {"sim": ["triangulo amarelo", "gerenciador de dispositivos"]},
    "bateria_inchada": {"sim": ["bateria inchada", "bateria estufada", "notebook estufado"]},
    "bateria_descarrega_rapido": {"sim": ["bateria dura pouco", "bateria acaba rapido", "bateria descarrega rapido"]},
    "notebook_nao_carrega": {"sim": ["nao carrega", "nao esta carregando", "nao carrega a bateria"]},
    "tela_rachada": {"sim": ["tela rachada", "tela trincada", "tela quebrada", "tela manchada"]},
    "linhas_fixas_tela": {"sim": ["linha na tela", "linhas na tela", "faixa colorida"]},
    "sem_internet": {"sim": ["sem internet", "nao conecta na internet", "nao conecta no wifi", "wifi nao funciona"]},
    "wifi_nao_lista_redes": {"sim": ["wifi nao aparece", "nao aparece nenhuma rede", "nao lista redes"]},
    "cursor_nao_move": {"sim": ["mouse nao move", "cursor nao anda", "touchpad nao funciona", "mouse nao funciona"]},
    "sem_som": {"sim": ["sem som", "nao tem som", "som nao funciona", "nao sai som"]},
    "som_estourado": {"sim": ["som estourado", "som chiando", "som com chiado"]},
    "data_hora_resetando": {"sim": ["data e hora erradas", "hora resetando", "data volta sozinha", "hora volta sozinha"]},
    "aviso_cmos": {"sim": ["cmos", "checksum"]},
    "disco_quase_cheio": {"sim": ["disco cheio", "hd cheio", "sem espaco", "pouco espaco"]},
    "problema_apos_atualizacao": {"sim": ["depois da atualizacao", "depois de atualizar", "depois de instalar"]},
    "e_notebook": {"sim": ["meu notebook", "o notebook", "um notebook"]},
}

NIVEL = {"alta": 3, "média": 2, "media": 2, "baixa": 1}


def planilha():
    if not XLSX.exists():
        sys.exit(f"Planilha não encontrada: {XLSX}")
    return load_workbook(XLSX, data_only=True)


def linhas(ws, minimo=2):
    return [r for r in ws.iter_rows(min_row=minimo, values_only=True) if r[0] is not None or (len(r) > 1 and r[1] is not None)]


def main():
    wb = planilha()
    SAIDA.mkdir(exist_ok=True)

    # ---------------- fatos (Contrato dos Fatos)
    fatos = {}
    for cat, chave, tipo, valores, pergunta in [r[:5] for r in linhas(wb["Contrato dos Fatos"])]:
        if not chave:
            continue
        pergunta = re.sub(r"\s*\((perguntar só se[^)]*)\)", "", pergunta or "").strip()
        item = {"categoria": cat, "tipo": tipo, "pergunta": pergunta}
        if tipo.startswith("Texto"):
            item["valores"] = [v.strip() for v in valores.split(",")]
        else:
            item["valores"] = valores
        if chave in CONDICOES:
            item["condicao_ou"] = [{"fato": f, "valor": v} for f, v in CONDICOES[chave]]
        rot = {v: ROTULOS[(chave, v)] for v in ("sim", "nao") if (chave, v) in ROTULOS}
        if rot:
            item["rotulos"] = rot
        fatos[chave] = item

    # ---------------- causas
    mapa = {r[0]: r for r in linhas(wb["Mapa das Causas"])}
    lim = {r[0]: r for r in linhas(wb["Limiares e Urgência"]) if r[1] is not None and isinstance(r[1], (int, float)) and r[0]}
    fracao = None
    for row in wb["Limiares e Urgência"].iter_rows(values_only=True):
        if row[0] and str(row[0]).startswith("Fração"):
            fracao = float(row[1])
    pesos = {}
    for causa, fato, valor, peso, *_ in linhas(wb["Pesos dos Sintomas"]):
        pesos.setdefault(causa, []).append({"fato": fato, "valor": valor, "peso": peso})
    causas = []
    for nome, apontam, descartam, servico, urgencia, produto in [r[:6] for r in linhas(wb["Fatos"]) if r[0]]:
        _, chave, serv_k, prod_k = mapa[nome]
        limiar = lim[nome][1]
        positivos = sum(p["peso"] for p in pesos[nome] if p["peso"] > 0)
        causas.append({
            "chave": chave, "nome": nome, "limiar": limiar, "limiar_suspeita": round(limiar * fracao, 2),
            "urgencia": "media" if urgencia == "média" else urgencia, "nivel_urgencia": NIVEL[urgencia],
            "servico": serv_k, "produto": prod_k, "sintomas_apontam": apontam, "sintomas_descartam": descartam,
            "pontuacao_maxima": positivos,
        })
    cmap = {c["nome"]: c for c in causas}

    # ---------------- catálogo
    servicos = {r[0]: {"nome": r[1], "mao_de_obra": r[2], "prazo": r[3]} for r in linhas(wb["Serviços"])}
    pecas, maquinas = {}, []
    for chave, nome, categoria, tipo, perfis, preco, espec, estoque in [r[:8] for r in linhas(wb["Catálogo"]) if r[2] in ("peça", "máquina")]:
        if categoria == "peça":
            pecas[chave] = {"nome": nome, "preco": preco, "estoque": estoque == "sim"}
        else:
            maquinas.append({"id": chave, "nome": nome, "tipo": tipo, "perfis": [p.strip() for p in perfis.split(",")],
                             "preco": preco, "especificacoes": espec, "estoque": estoque == "sim"})
    pecas["nenhum"] = {"nome": "Sem produto (só serviço)", "preco": 0, "estoque": True}

    # ---------------- regras
    regras = []
    n = 0

    def add(ramo, fase, tipo, se, entao, desc):
        nonlocal n
        n += 1
        regras.append({"id": f"R{n:03d}", "ramo": ramo, "fase": fase, "tipo": tipo, "se": se, "entao": entao, "descricao": desc})

    def rot(f, v):
        return ROTULOS.get((f, v)) or f"{f} = {v}"

    # fase 1: evidências (cada linha da aba Pesos dos Sintomas)
    for c in causas:
        for p in pesos[c["nome"]]:
            sinal = "aponta para" if p["peso"] > 0 else "afasta"
            add("problema", 1, "evidencia", [{"fato": p["fato"], "op": "==", "valor": p["valor"]}],
                [{"acao": "somar", "chave": "pontos." + c["chave"], "valor": p["peso"]}],
                f"'{rot(p['fato'], p['valor'])}' {sinal} {c['nome']} ({p['peso']:+d})")
    # fase 2: classificação de cada causa
    for c in causas:
        k = "pontos." + c["chave"]
        add("problema", 2, "classificacao", [{"fato": k, "op": ">=", "valor": c["limiar"]}],
            [{"acao": "definir", "chave": c["chave"], "valor": "confirmada"}, {"acao": "somar", "chave": "n_confirmadas", "valor": 1}],
            f"{c['nome']}: pontuação ≥ {c['limiar']} → confirmada")
        add("problema", 2, "classificacao", [{"fato": k, "op": ">=", "valor": c["limiar_suspeita"]}, {"fato": k, "op": "<", "valor": c["limiar"]}],
            [{"acao": "definir", "chave": c["chave"], "valor": "suspeita"}, {"acao": "somar", "chave": "n_suspeitas", "valor": 1}],
            f"{c['nome']}: pontuação entre {c['limiar_suspeita']:g} e {c['limiar']} → suspeita")
        add("problema", 2, "classificacao", [{"fato": k, "op": "<", "valor": c["limiar_suspeita"]}],
            [{"acao": "definir", "chave": c["chave"], "valor": "fraca"}],
            f"{c['nome']}: pontuação < {c['limiar_suspeita']:g} → fraca")
    # fase 3: serviço e produto de cada causa confirmada
    for c in causas:
        add("problema", 3, "indicacao", [{"fato": c["chave"], "op": "==", "valor": "confirmada"}],
            [{"acao": "definir", "chave": "servico." + c["chave"], "valor": c["servico"]},
             {"acao": "definir", "chave": "produto." + c["chave"], "valor": c["produto"]}],
            f"{c['nome']} confirmada → serviço '{servicos[c['servico']]['nome']}' e produto '{pecas[c['produto']]['nome']}'")
    # fase 4: decisão final
    add("problema", 4, "decisao", [{"fato": "n_confirmadas", "op": ">=", "valor": 1}], [{"acao": "decidir", "valor": "confirmada"}],
        "Há causa confirmada → tratar primeiro a de maior urgência (desempate: maior pontuação)")
    add("problema", 4, "decisao", [{"fato": "n_confirmadas", "op": "==", "valor": 0}, {"fato": "n_suspeitas", "op": ">=", "valor": 1}],
        [{"acao": "decidir", "valor": "suspeita"}],
        "Nenhuma causa confirmada, mas há suspeitas → encaminhar para teste em bancada das suspeitas")
    add("problema", 4, "decisao", [{"fato": "n_confirmadas", "op": "==", "valor": 0}, {"fato": "n_suspeitas", "op": "==", "valor": 0}],
        [{"acao": "decidir", "valor": "inconclusivo"}],
        "Nenhuma causa confirmada nem suspeita → encaminhar para avaliação de um técnico")
    # ramo de compra
    for i, uso, mn, mx, perfil in [r[:5] for r in linhas(wb["Regras de Compra"])]:
        se = [{"fato": "uso_pretendido", "op": "==", "valor": uso}, {"fato": "orcamento_maximo", "op": ">=", "valor": mn}]
        txt = f"uso '{uso}' e orçamento ≥ R$ {mn:,.0f}".replace(",", ".")
        if isinstance(mx, (int, float)):
            se.append({"fato": "orcamento_maximo", "op": "<", "valor": mx})
            txt += f" e < R$ {mx:,.0f}".replace(",", ".")
        add("compra", 1, "perfil", se, [{"acao": "definir", "chave": "perfil_maquina", "valor": perfil}], f"{i}: {txt} → perfil '{perfil}'")
    add("compra", 3, "recomendacao", [{"fato": "perfil_maquina", "op": "!=", "valor": "orcamento_insuficiente"}],
        [{"acao": "recomendar_maquinas"}], "Perfil definido → buscar no catálogo máquinas do perfil, dentro do orçamento e do tipo preferido")
    add("compra", 3, "recomendacao", [{"fato": "perfil_maquina", "op": "==", "valor": "orcamento_insuficiente"}],
        [{"acao": "orcamento_insuficiente"}], "Orçamento abaixo do mínimo para o uso → avisar e mostrar a opção mais barata")

    areas = {r[0]: {"rotulo": r[1], "fatos": [x.strip() for x in r[2].split(",")]} for r in linhas(wb["Áreas de Triagem"])}
    saidas = {
        "fatos.json": {"fracao_suspeita": fracao, "areas": areas, "fatos": fatos},
        "causas.json": {"causas": causas},
        "regras.json": {"regras": regras},
        "catalogo.json": {"pecas": pecas, "maquinas": maquinas, "servicos": servicos},
        "palavras_chave.json": PALAVRAS_CHAVE,
    }
    for nome, dado in saidas.items():
        (SAIDA / nome).write_text(json.dumps(dado, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"OK: {len(fatos)} fatos, {len(causas)} causas, {len(regras)} regras, {len(pecas)-1} peças, {len(maquinas)} máquinas")


if __name__ == "__main__":
    main()
