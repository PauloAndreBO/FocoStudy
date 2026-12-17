# FocoStudy: organizador de estudos com repetição espaçada

[![Testes](https://github.com/PauloAndreBO/FocoStudy/actions/workflows/tests.yml/badge.svg)](https://github.com/PauloAndreBO/FocoStudy/actions/workflows/tests.yml)
![Python 3.13+](https://img.shields.io/badge/python-3.13%2B-blue)
[![Licença MIT](https://img.shields.io/badge/licen%C3%A7a-MIT-green)](LICENSE)

CLI em Python que diz **o que você precisa revisar hoje**, calculando a próxima revisão de cada tópico com uma implementação do algoritmo **SM-2** (SuperMemo).

![Demonstração do comando estudos no terminal](docs/demo.gif)

## Motivação

Criei essa ferramenta porque sentia dificuldade em reter o conteúdo da faculdade: estudava, esquecia e precisava reestudar do zero. A repetição espaçada ataca exatamente a curva do esquecimento: revisar pouco antes de esquecer, com intervalos cada vez maiores. Variações do SM-2 são usadas em aplicativos como o Anki. Aqui implementei uma versão do algoritmo, o que me ensinou a separar a lógica de negócio da infraestrutura e a validar os cálculos com testes unitários.

## Funcionalidades

- Cadastro de tópicos de estudo, com matéria opcional.
- Registro de revisão com nota de 0 a 5 ("quão bem lembrei").
- Cálculo automático da próxima data de revisão (SM-2).
- Lista do que precisa ser revisado hoje, incluindo tópicos atrasados.
- Histórico de cada revisão guardado no banco (base para estatísticas futuras).

## Instalação

Testado no Windows (PowerShell) com Python 3.15. O projeto exige Python 3.13 ou superior.

```powershell
git clone https://github.com/PauloAndreBO/FocoStudy.git
cd FocoStudy
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
estudos --help
```

Para rodar os testes, instale também as dependências de desenvolvimento: `python -m pip install -e ".[dev]"`.

## Uso

| Comando | O que faz |
|---|---|
| `estudos adicionar "Título" [-m "Matéria"]` | Cadastra um tópico (já aparece para revisar hoje) |
| `estudos hoje` | Lista os tópicos que vencem hoje ou estão atrasados |
| `estudos revisar ID NOTA` | Registra a revisão e calcula a próxima data |
| `estudos listar [-m "Matéria"]` | Lista todos os tópicos, com filtro opcional por matéria |

**Escala de notas:**

| Nota | Significado |
|---|---|
| 5 | Lembrei perfeitamente |
| 4 | Acertei, depois de hesitar |
| 3 | Acertei com muita dificuldade |
| 2 | Errei, mas a resposta pareceu fácil ao ver |
| 1 | Errei, mas a resposta me pareceu familiar |
| 0 | Esqueci completamente |

**Exemplo:**

```text
$ estudos adicionar "Derivadas" -m "Cálculo"
Tópico 1 cadastrado: Derivadas
Use 'estudos hoje' para ver o que revisar.

$ estudos hoje
Para revisar hoje (10/01/2026): 1

ID  Matéria  Tópico     Prevista
--  -------  ---------  ----------
1   Cálculo  Derivadas  10/01/2026

$ estudos revisar 1 4
Revisão registrada: Derivadas (nota 4)
Próxima revisão: 11/01/2026 (em 1 dia)
```

Notas abaixo de 3 reiniciam a sequência do tópico. Códigos de saída: `0` sucesso, `1` erro de negócio (por exemplo, tópico inexistente), `2` uso incorreto (por exemplo, nota fora de 0 a 5).

### Onde ficam os dados

Por padrão, o banco SQLite fica em `~/.estudos/estudos.db`. Para usar outro arquivo, defina a variável de ambiente `ESTUDOS_DB_PATH`:

```powershell
$env:ESTUDOS_DB_PATH = "C:\caminho\para\meus-estudos.db"
```

## Como funciona o algoritmo

Implementei o **SM-2**, descrito por Piotr Wozniak em 1990. Fonte: P. A. Wozniak, *Application of a computer to improve the results obtained in working with the SuperMemo method* ([texto original](https://www-v1.supermemo.com/archives1990-2015/english/ol/sm2)).

Cada tópico guarda três valores: o número de revisões bem-sucedidas seguidas (`n`), o **fator de facilidade** (`EF`, começa em 2,5) e o intervalo atual em dias.

- **Intervalos:** I(1) = 1 dia, I(2) = 6 dias e, depois, I(n) = I(n-1) × EF, **arredondado para cima**.
- **Fator de facilidade:** após cada revisão com nota `q` ≥ 3, `EF' = EF + (0,1 − (5 − q) × (0,08 + (5 − q) × 0,02))`, nunca abaixo de 1,3. Na prática: nota 5 soma 0,10, nota 4 mantém e nota 3 subtrai 0,14.
- **Nota abaixo de 3:** a sequência recomeça (revisar no dia seguinte) e o EF não muda.

Exemplos de sequência de intervalos, se a nota for sempre a mesma:

| Nota constante | Intervalos (dias) |
|---|---|
| 5 | 1, 6, 17, 48 |
| 4 | 1, 6, 15, 38, 95 |
| 3 | 1, 6, 14, 30 |

### O que é fiel ao original e o que é simplificação

| Item | Situação |
|---|---|
| Notas de 0 a 5, EF inicial 2,5, piso 1,3 | Fiel |
| Fórmula do EF e intervalos 1, 6, I × EF (arredondando para cima) | Fiel |
| Nota < 3 recomeça a sequência sem alterar o EF | Fiel |
| Passo 7: repetir no mesmo dia os itens com nota < 4 até chegar a 4 | **Não implementado** (simplificação) |
| O intervalo usa o EF de *antes* da revisão atual | Interpretação minha: o texto original é ambíguo |
| Após uma falha, o tópico volta no dia seguinte (I(1) = 1) | Interpretação minha |
| O intervalo conta a partir do dia da revisão, não do dia agendado | Simplificação: o original não trata atraso |

## Arquitetura

```text
src/estudos/
├── core/        # algoritmo SM-2: funções puras, sem banco, sem CLI e sem relógio
├── database/    # modelos SQLAlchemy, conexão, configuração e repositório
└── cli/         # comandos Typer
tests/           # testes unitários, de integração (banco temporário) e da CLI
scripts/         # utilitários (gera o banco de demonstração do GIF)
```

A dependência vai em uma direção só: `cli` → `database` → `core`. O `core` não conhece nada do resto, por isso o algoritmo é testável sozinho.

## Decisões técnicas

| Decisão | Motivo |
|---|---|
| `core/` com funções puras e a data de "hoje" como parâmetro | Testes determinísticos, sem `date.today()` escondido. Só a CLI lê o relógio |
| `date` em vez de `datetime` | O SM-2 trabalha em dias inteiros, então não há problema de fuso horário |
| Tópico guarda o estado atual; tabela de revisões guarda o histórico | A consulta "o que vence hoje" é um `WHERE` com índice, e o histórico serve para estatísticas futuras |
| SQLAlchemy 2.0 com SQLite | Já dominado, evolui fácil para FastAPI e PostgreSQL. Versão fixada em `<2.1` para não misturar com a migração |
| Validação em camadas: Typer, `core`, repositório e restrições `CHECK` no banco | Um erro em uma camada é pego pela seguinte |
| `PRAGMA foreign_keys=ON` em toda conexão | O SQLite ignora chaves estrangeiras por padrão |
| O repositório não faz `commit`, quem controla a transação é a CLI | Estado e histórico de uma revisão são salvos juntos ou descartados juntos |
| Caminho do banco por variável de ambiente | Sem caminhos fixos, e os testes usam bancos temporários |
| Sem Docker | Uma CLI local com SQLite não ganha nada com contêiner |

## Testes

```powershell
python -m pip install -e ".[dev]"
python -m pytest
python -m pytest --cov
```

- Testes do algoritmo em tabelas de casos (`pytest.mark.parametrize`): notas baixas e altas, piso do EF, sequências longas, fronteiras de mês e ano bissexto.
- Testes de integração com SQLite em memória (nenhum teste toca nos dados reais).
- Testes da CLI com `CliRunner`, incluindo códigos de saída e mensagens de erro.
- Testes de situações inesperadas: banco corrompido, ID gigante, texto com caracteres especiais e tentativa de injeção de SQL.

## Limitações conhecidas

- Revisar o mesmo tópico duas vezes no mesmo dia conta duas repetições (há um teste que documenta esse comportamento).
- Revisões atrasadas não são penalizadas.
- Não há comando para editar ou remover tópicos.
- A matéria é um texto livre: "Cálculo" e "Calculo" são matérias diferentes.
- O passo 7 do SM-2 não está implementado.

## Próximos passos

- Comandos `remover` e `editar`.
- Estatísticas: sequência de dias (streak) e taxa de acerto, usando o histórico.
- Notificação diária por e-mail ou Telegram.
- API com FastAPI e interface web.

## Licença

MIT. Veja o arquivo [LICENSE](LICENSE).
