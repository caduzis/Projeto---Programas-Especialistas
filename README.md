# Assistente de Triagem e Recomendação para Loja de Informática

Trabalho da disciplina **Programação de Sistemas Especialistas** (UVA). Sistema especialista em Python com interface em Streamlit que atende um cliente de uma loja de informática de duas formas:

1. **Triagem (ramo "problema")**: o cliente descreve o defeito do equipamento; o sistema pergunta, deduz a causa mais provável, indica o serviço, a urgência e o produto necessário.
2. **Recomendação (ramo "compra")**: o cliente informa uso, orçamento e preferência; o sistema deduz o perfil de máquina e recomenda equipamentos do catálogo.

Em ambos os ramos o sistema **explica o raciocínio**: *por que* faz cada pergunta e *como* chegou à conclusão.

---

## 1. Como executar

**Requisitos:** Python 3.9 ou superior. Só o Streamlit precisa ser instalado.

**Windows:** dê dois cliques em `rodar.bat`. Na primeira vez ele cria o ambiente virtual e instala o Streamlit; depois abre o sistema no navegador.

**Manual (qualquer sistema):**

```
pip install -r requirements.txt
streamlit run app.py
```

O navegador abre em `http://localhost:8501`. Para rodar os testes: `pip install pytest` e `python -m pytest`.

O projeto usa só caminhos relativos e lê apenas arquivos JSON; não precisa de banco de dados, internet, Excel nem do `openpyxl`.

---

## 2. Por que isto é um sistema especialista (e não um chatbot de árvore fixa)

| Chatbot de árvore fixa | Este sistema |
|---|---|
| O caminho das perguntas está escrito no código | O conhecimento está em **regras de dados** (JSON), separadas do código |
| Cada resposta leva a um único ramo | Cada resposta **soma ou subtrai pontos** de várias causas ao mesmo tempo |
| Não sabe dizer por que concluiu | Mostra **quais regras dispararam** e quanto cada evidência pesou |
| Trocar o conhecimento exige reprogramar | Basta editar a planilha e rodar `scripts/gerar_base.py` |

O motor não conhece nenhum sintoma. Se a base de conhecimento mudar, o motor continua igual.

---

## 3. Estrutura do projeto

```
sistema-especialista-loja/
├── app.py                      ponto de entrada (streamlit run app.py)
├── rodar.bat / rodar.sh        executam o sistema com um clique
├── requirements.txt
├── conhecimento/               BASE DE CONHECIMENTO (JSON, é o que o sistema lê)
│   ├── fatos.json              contrato dos fatos: perguntas, valores permitidos, condições, áreas
│   ├── causas.json             21 causas: limiar, urgência, serviço, produto
│   ├── regras.json             250 regras (evidência, classificação, indicação, decisão, compra)
│   ├── catalogo.json           peças, máquinas e serviços (preços de exemplo)
│   └── palavras_chave.json     dicionário da entrada livre
├── docs/Base de conhecimento.xlsx   planilha-fonte, onde o grupo edita o conhecimento
├── scripts/gerar_base.py       converte a planilha nos JSON da pasta conhecimento/
├── src/sistema_especialista/
│   ├── conhecimento/           carregar e VALIDAR a base
│   ├── nucleo/                 motor de inferência, memória de trabalho, explicação
│   ├── aplicacao/              controlador do atendimento, escolha de perguntas, entrada livre
│   ├── apresentacao/           interface Streamlit
│   └── excecoes.py             exceções do sistema
└── tests/                      67 testes automatizados (pytest)
```

### Arquitetura em camadas

```
 Apresentação (Streamlit)  →  Aplicação (Atendimento)  →  Núcleo (Motor + Explicação)  →  Conhecimento (JSON)
```

Cada camada só conhece a de baixo. A interface não decide nada: ela chama o `Atendimento`, que usa o `MotorInferencia`, que lê as regras carregadas pela camada de conhecimento. Essa separação permite dividir o trabalho entre os integrantes do grupo sem conflito.

---

## 4. Base de conhecimento

### 4.1 Planilha-fonte (`docs/Base de conhecimento.xlsx`)

| Aba | Conteúdo |
|---|---|
| Fatos | As 21 causas, com os sintomas que apontam e que descartam, serviço, urgência e produto |
| Contrato dos Fatos | 103 fatos: sintomas, perfil do cliente, causas e resultados; valores permitidos e pergunta feita ao cliente |
| Pesos dos Sintomas | 151 linhas: quanto cada resposta pontua para cada causa (azul = ajustável) |
| Limiares e Urgência | Limiar de confirmação de cada causa e a fração para "suspeita" (50%) |
| Mapa das Causas | Liga cada causa às chaves de serviço e de produto |
| Serviços | 10 serviços com mão de obra e prazo |
| Catálogo | 20 peças e 11 máquinas (notebooks e desktops) |
| Regras de Compra | Faixas de orçamento e uso que definem o perfil de máquina |
| Áreas de Triagem | Agrupamento dos sintomas em áreas, usado para priorizar perguntas |

Para alterar o conhecimento: edite a planilha, salve e rode `python scripts/gerar_base.py` (precisa de `pip install openpyxl`). Os JSON são regravados e a base é validada ao carregar.

### 4.2 Regras: 250 no total

| Tipo | Qtde | O que faz | Exemplo |
|---|---|---|---|
| Evidência | 151 | Uma resposta soma ou subtrai pontos de uma causa | SE `cheiro_queimado = sim` ENTÃO pontos de Fonte **+10** |
| Classificação | 63 | Transforma a pontuação em estado (3 por causa) | SE pontos de Fonte ≥ 10 ENTÃO Fonte = **confirmada** |
| Indicação | 21 | Causa confirmada → serviço e produto | SE Fonte = confirmada ENTÃO serviço = troca de peça, produto = fonte |
| Decisão | 3 | Escolhe a conclusão final | SE há causa confirmada ENTÃO tratar a de maior urgência |
| Perfil de compra | 10 | Uso + orçamento → perfil de máquina | SE uso = jogos E orçamento ≥ 4.200 E < 8.500 ENTÃO perfil = jogos_entrada |
| Recomendação | 2 | Perfil → busca no catálogo, ou aviso de orçamento insuficiente | |

Trecho real de `conhecimento/regras.json`:

```json
{"id": "R001", "ramo": "problema", "fase": 1, "tipo": "evidencia",
 "se": [{"fato": "cheiro_queimado", "op": "==", "valor": "sim"}],
 "entao": [{"acao": "somar", "chave": "pontos.causa_fonte", "valor": 10}],
 "descricao": "'cheiro de queimado' aponta para Fonte defeituosa (+10)"}
```

### 4.3 Modelo de pontuação

- Cada causa tem um **limiar** (10 para a maioria; 12 para RAM, CPU e placa-mãe, que se confundem com outras causas).
- **Confirmada**: pontos ≥ limiar. **Suspeita**: pontos ≥ 50% do limiar. **Fraca**: abaixo disso.
- Peso **maior ou igual ao limiar** = evidência forte, que confirma sozinha (ex.: cheiro de queimado na fonte).
- Peso **negativo** = descarte (ex.: "PC nem liga" afasta quase tudo que depende do sistema funcionando).
- "Não" e "não sei" valem 0, exceto nas regras cujo valor é `nao` (ex.: `pc_liga = nao` pontua para a Fonte).
- Se mais de uma causa for confirmada: trata-se **primeiro a de maior urgência** (alta > média > baixa); empate, maior pontuação.

### 4.4 As 21 causas

| Urgência | Causas |
|---|---|
| Alta | Fonte defeituosa, Disco/SSD com defeito, Infeção por malware, Bateria do notebook |
| Média | Memória RAM, Superaquecimento, Sistema operativo corrompido, Placa gráfica (GPU), Processador (CPU), Placa-mãe, Carregador/conector de carga, Tela do notebook |
| Baixa | Porta USB, Driver, Teclado, Cabo de vídeo/monitor, Placa de rede/Wi-Fi, Mouse/touchpad, Placa de som/alto-falantes, Bateria da BIOS (CMOS), Disco cheio |

---

## 5. Motor de inferência (`nucleo/motor.py`)

**Encadeamento para frente (forward chaining).** O motor parte dos fatos informados e aplica regras até não haver mais nada a concluir:

1. **Conjunto de conflito:** regras ainda não disparadas cujas condições são verdadeiras na memória de trabalho.
2. **Resolução de conflito:** dispara primeiro a **menor fase** (1 evidência → 2 classificação → 3 indicação → 4 decisão); dentro da fase, por ordem de id.
3. Cada regra dispara **no máximo uma vez**; o ciclo repete até o conjunto de conflito ficar vazio.

As fases garantem, por exemplo, que a classificação "confirmada" só seja avaliada depois de **todas** as evidências somarem. Há um limite de ciclos que lança `ErroMotor` se as regras entrarem em laço.

Cada disparo é registrado (regra, condições com os valores reais, efeito). Esse **rastro** alimenta a explicação.

**Memória de trabalho** (`nucleo/memoria.py`): os fatos da sessão, mais os fatos deduzidos (`pontos.causa_fonte`, `causa_fonte = confirmada`, `servico.causa_fonte`...).

---

## 6. Módulo de explicação (`nucleo/explicacao.py`)

- **"Por que estou perguntando isso?"** (botão em cada pergunta): mostra quais causas a resposta pode pontuar e com quanto, de qual resposta anterior a pergunta depende, e as hipóteses mais fortes até o momento.
- **"Como cheguei a essa conclusão?"** (tela de resultado): lista cada evidência com seu peso e o id da regra, a soma versus o limiar, o serviço e produto indicados, por que uma causa vem antes da outra e quais causas foram afastadas.
- **Rastro completo:** tabela com todas as regras disparadas, em ordem, com condições verificadas e efeitos.

---

## 7. Como o sistema escolhe as perguntas (`aplicacao/atendimento.py`)

**Ramo problema**

1. Perguntas fixas: *é notebook?* e *o PC liga?*. Se não liga, a área "energia" é deduzida; se liga, pergunta se há imagem.
2. Se liga e há imagem, o cliente escolhe a **área do problema** (energia, imagem, desempenho, disco/vírus, USB/teclado/mouse, rede/som, bateria do notebook).
3. As próximas perguntas são as de maior valor: as que mais podem pontuar causas ainda viáveis, com peso quatro vezes maior para as da área escolhida.
4. Perguntas condicionadas só aparecem depois da condição (ex.: "o mesmo dispositivo funciona em outra porta USB?" só se a USB não reconhece).
5. O atendimento **encerra** quando há causa confirmada e nenhuma outra de urgência igual ou maior está sequer suspeita, quando as perguntas acabam ou ao chegar a **15 perguntas**. O cliente também pode pedir "Ver diagnóstico agora".
6. É possível **desfazer** a última resposta.

**Ramo compra:** uso → orçamento → notebook ou desktop. As regras de perfil definem `perfil_maquina`; o catálogo é filtrado por perfil, estoque, orçamento e tipo, e ordenado da máquina mais cara para a mais barata dentro do orçamento. Se o tipo preferido não cabe, mostra a outra opção avisando; se nada cabe, informa a opção mais barata.

---

## 8. Entrada livre (opcional)

Na tela inicial o cliente pode digitar o problema com as próprias palavras. O texto é normalizado (sem acentos, minúsculas) e comparado com `palavras_chave.json`. **Nada é aplicado sozinho**: os sintomas encontrados aparecem com caixas de marcação para o cliente confirmar. Há tratamento de negação ("sem cheiro de queimado" não vira cheiro de queimado). Sem palavra reconhecida, o fluxo por botões segue normalmente.

---

## 9. Tratamento de exceções

| Situação | Exceção | Comportamento |
|---|---|---|
| Arquivo da base ausente ou JSON quebrado | `ErroBaseConhecimento` | A tela mostra a mensagem e o sistema para sem travar |
| Regra que cita fato, valor, serviço ou produto inexistente, limiar inalcançável, menos de 20 regras | `ErroBaseConhecimento` | A validação ao carregar lista as inconsistências |
| Resposta fora dos valores permitidos, fato desconhecido, responder antes de escolher o objetivo | `ErroEntradaInvalida` | Mensagem em português; a resposta não é gravada |
| Orçamento vazio, texto, zero, negativo, `nan` ou acima de R$ 1.000.000 | `ErroOrcamentoInvalido` | Mensagem pedindo um valor válido; aceita `3500`, `3.500`, `R$ 3.500,00`, `3500,50` |
| Regras em laço | `ErroMotor` | Interrompe com mensagem |

Todas herdam de `ErroSistema`, capturada pela interface, que nunca mostra a pilha de erro ao usuário.

---

## 10. Testes (`tests/`, 67 testes)

- `test_base.py`: requisitos mínimos, consistência, arquivo ausente, JSON inválido, regra inconsistente.
- `test_motor.py`: confirmada, suspeita, inconclusivo, descarte, "não sei", desempate por urgência, ordem das fases, disparo único, explicação.
- `test_atendimento.py`: 11 cenários de triagem completos, ordem das perguntas, condições, encerramento antecipado, limite, desfazer, erros de entrada.
- `test_compra.py`: leitura de orçamento (válidos e inválidos), perfis, filtros, alternativa de tipo, orçamento insuficiente.
- `test_entrada_livre.py`: palavras-chave, acentos, negação, texto vazio.
- `test_ui.py`: fluxos completos da interface (triagem, compra, orçamento inválido, novo atendimento).

---

## 11. Limitações e próximos passos

- Pesos, limiares, preços e especificações do catálogo são **valores de exemplo**; calibrar com um técnico e com o estoque real da loja.
- O sistema orienta a triagem; o diagnóstico final é de um técnico.
- A escolha de perguntas é heurística; pode ser refinada com casos reais.
- Encadeamento para trás (a partir de uma hipótese) não está implementado; seria um extra.
- Ideias: salvar atendimentos, relatório em PDF para o técnico, mais causas e máquinas.
